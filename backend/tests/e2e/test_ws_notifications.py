"""E2E tests for the WebSocket notification endpoint — single-use ticket flow.

Tests:
  1. POST /auth/ws-ticket → 200 with ticket.
  2. WS connect with valid ticket → success.
  3. WS connect with ?token=<jwt>  → 4001 (old path removed).
  4. WS connect with unknown ticket → 4001.
  5. WS connect with same ticket twice → second attempt gets 4001.
"""
from __future__ import annotations

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect


# ---------------------------------------------------------------------------
# HTTP-level: POST /auth/ws-ticket  (async — uses the async `client` fixture)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ws_ticket_returns_ticket_for_authenticated_user(client, auth_headers_ada):
    """Authenticated user receives a ticket and expires_in=60."""
    resp = await client.post("/api/v1/auth/ws-ticket", headers=auth_headers_ada)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "data" in body
    assert "ticket" in body["data"]
    assert isinstance(body["data"]["ticket"], str)
    assert len(body["data"]["ticket"]) > 10
    assert body["data"]["expires_in"] == 60


@pytest.mark.asyncio
async def test_ws_ticket_requires_authentication(client):
    """Anonymous request to /auth/ws-ticket is rejected.

    After F-02-06 (CSRF middleware), an unauthenticated POST without a CSRF
    token is blocked by CsrfMiddleware with 403 before auth can run.  We
    assert 4xx (any client error) — the important thing is the ticket is NOT
    issued.
    """
    # Override the default API key header with empty so we're truly anonymous
    resp = await client.post("/api/v1/auth/ws-ticket", headers={"X-API-Key": ""})
    assert resp.status_code in (401, 403), resp.text


# ---------------------------------------------------------------------------
# WebSocket connect with ticket
# ---------------------------------------------------------------------------


def test_ws_connect_with_valid_ticket_succeeds(db_setup, auth_headers_ada):
    """Connect to WS endpoint with a valid ticket — connection should be accepted."""
    from src.main import create_app
    from src.api.ws_tickets import ticket_store
    from src.api.auth import create_access_token
    import sqlalchemy as sa
    from sqlalchemy import create_engine
    from src.adapters.postgres.tables import metadata, users
    from src.api.auth import hash_password
    from uuid import uuid4
    from src.config import settings

    # We need a synchronous path to issue a ticket without going through the HTTP POST.
    # Use the module-level ticket_store directly, as the WS endpoint does.
    from uuid import UUID
    user_id = uuid4()
    ticket = ticket_store.issue(user_id)

    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        with client.websocket_connect(
            f"/api/v1/ws/notifications?ticket={ticket}"
        ) as ws:
            # Send a ping and expect pong — proves connection is open
            ws.send_text("ping")
            data = ws.receive_text()
            assert data == "pong"


def test_ws_connect_with_unknown_ticket_is_rejected(db_setup):
    """Connecting with an unknown ticket closes with code 4001."""
    from src.main import create_app

    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        with pytest.raises(WebSocketDisconnect) as exc_info:
            with client.websocket_connect(
                "/api/v1/ws/notifications?ticket=this-ticket-does-not-exist"
            ):
                pass
        assert exc_info.value.code == 4001


def test_ws_connect_with_old_token_param_is_rejected(db_setup):
    """Connecting with ?token=<jwt> is rejected — the old path is gone."""
    from src.main import create_app
    from src.api.auth import create_access_token
    from uuid import uuid4

    # Mint a valid JWT (same algorithm used by the app)
    jwt_token = create_access_token({"sub": str(uuid4()), "type": "access"})

    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        # WS endpoint now requires ?ticket=, not ?token=.
        # Missing required 'ticket' query param → 403 (FastAPI Query validation)
        # or 4001 from the ticket check — either way NOT accepted.
        try:
            with client.websocket_connect(
                f"/api/v1/ws/notifications?token={jwt_token}"
            ) as ws:
                # If we somehow got in (shouldn't happen), try to read
                ws.receive_text()
            # If no exception was raised the connection was accepted with the JWT,
            # which means the old path is still working — FAIL.
            pytest.fail("Expected connection to be rejected when using ?token= parameter")
        except (WebSocketDisconnect, Exception):
            # Any disconnect/error is the correct outcome
            pass


def test_ws_ticket_is_single_use(db_setup):
    """Using the same ticket twice — second connection attempt is rejected with 4001."""
    from src.main import create_app
    from src.api.ws_tickets import ticket_store
    from uuid import uuid4

    user_id = uuid4()
    ticket = ticket_store.issue(user_id)

    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        # First use: should succeed
        with client.websocket_connect(
            f"/api/v1/ws/notifications?ticket={ticket}"
        ) as ws:
            ws.send_text("ping")
            assert ws.receive_text() == "pong"
        # ws is now closed — ticket was consumed

        # Second use: must be rejected
        with pytest.raises(WebSocketDisconnect) as exc_info:
            with client.websocket_connect(
                f"/api/v1/ws/notifications?ticket={ticket}"
            ):
                pass
        assert exc_info.value.code == 4001
