from __future__ import annotations

import contextlib

import pytest
from httpx import ASGITransport, AsyncClient

from src.config import settings

pytestmark = pytest.mark.asyncio


# All agent-key admin mutations require an admin session + CSRF header.
# The ``auth_headers_ada`` fixture creates Ada (admin), logs in, and
# returns {X-CSRF-Token, X-API-Key: ""}. The ``client`` cookie jar carries
# the auth cookies — so agent-as-key requests MUST use a fresh cookie-less
# client; otherwise a failed key auth falls through to Ada's admin cookie.


@contextlib.asynccontextmanager
async def _agent_client(app, api_key: str):
    """A fresh, cookie-less client that authenticates only via X-API-Key."""
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="https://test",
        headers={"X-API-Key": api_key},
    ) as ac:
        yield ac


async def _mint_key(client, auth_headers_ada, name="Claude prod") -> dict:
    resp = await client.post(
        "/api/v1/agent-keys", json={"name": name}, headers=auth_headers_ada
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


async def test_admin_can_mint_key_and_key_authenticates(app, client, auth_headers_ada):
    data = await _mint_key(client, auth_headers_ada, name="Claude prod")
    assert data["key"].startswith("bb_agent_")
    assert data["is_active"] is True

    # Use the new key as X-API-Key on a fresh, cookie-less client.
    async with _agent_client(app, data["key"]) as agent:
        me = await agent.get("/api/v1/auth/me")
    assert me.status_code == 200, me.text
    body = me.json()["data"]
    assert body["role"] == "agent"
    assert body["name"] == "Claude prod"
    # Synthetic identity == credential id, NOT the all-zeros legacy UUID.
    assert body["id"] == data["id"]
    assert body["id"] != "00000000-0000-0000-0000-000000000000"


async def test_minted_key_only_returned_once(client, auth_headers_ada):
    await _mint_key(client, auth_headers_ada)
    resp = await client.get("/api/v1/agent-keys", headers=auth_headers_ada)
    assert resp.status_code == 200, resp.text
    rows = resp.json()["data"]
    assert len(rows) == 1
    assert "key" not in rows[0]
    assert "prefix" in rows[0]


async def test_revoked_key_is_rejected(app, client, auth_headers_ada):
    data = await _mint_key(client, auth_headers_ada)

    # The key works before revocation (cookie-less client).
    async with _agent_client(app, data["key"]) as agent:
        before = await agent.get("/api/v1/auth/me")
    assert before.status_code == 200, before.text

    revoke = await client.post(
        f"/api/v1/agent-keys/{data['id']}/revoke", headers=auth_headers_ada
    )
    assert revoke.status_code == 200, revoke.text
    assert revoke.json()["data"]["is_active"] is False

    # The key no longer authenticates.
    async with _agent_client(app, data["key"]) as agent:
        me = await agent.get("/api/v1/auth/me")
    assert me.status_code == 401


async def test_non_admin_cannot_mint(app, sample_user_grace):
    from tests.e2e.conftest import login_as

    ac, headers = await login_as(app, "grace@example.com", "password123")
    try:
        resp = await ac.post(
            "/api/v1/agent-keys", json={"name": "nope"}, headers=headers
        )
        assert resp.status_code == 403
    finally:
        await ac.aclose()


async def test_unknown_key_is_401_and_rate_limited(app):
    # First few bogus attempts: 401. After the limiter's max (5), a 429.
    statuses = []
    async with _agent_client(app, "bb_agent_BADBAD00_nope") as agent:
        for _ in range(7):
            resp = await agent.get("/api/v1/auth/me")
            statuses.append(resp.status_code)
    assert 401 in statuses
    assert 429 in statuses


async def test_shared_key_still_works_when_enabled(app):
    # The legacy shared key (settings.agent_api_key) maps to the all-zeros
    # legacy identity while AGENT_SHARED_KEY_ENABLED is true (default).
    assert settings.agent_shared_key_enabled is True
    async with _agent_client(app, settings.agent_api_key) as agent:
        me = await agent.get("/api/v1/auth/me")
    assert me.status_code == 200, me.text
    body = me.json()["data"]
    assert body["id"] == "00000000-0000-0000-0000-000000000000"
    assert body["role"] == "agent"


async def test_list_shows_revoked_with_status(client, auth_headers_ada):
    a = await _mint_key(client, auth_headers_ada, name="a")
    await _mint_key(client, auth_headers_ada, name="b")

    revoke = await client.post(
        f"/api/v1/agent-keys/{a['id']}/revoke", headers=auth_headers_ada
    )
    assert revoke.status_code == 200

    resp = await client.get("/api/v1/agent-keys", headers=auth_headers_ada)
    rows = resp.json()["data"]
    assert len(rows) == 2
    by_id = {r["id"]: r for r in rows}
    assert by_id[a["id"]]["is_active"] is False
    assert all(r["is_active"] for r in rows if r["id"] != a["id"])
