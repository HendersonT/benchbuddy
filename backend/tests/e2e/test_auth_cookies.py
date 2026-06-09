"""F-02-06 — security properties for httpOnly-cookie auth.

Pins down: cookie attributes, CSRF enforcement, Bearer header removal,
logout cookie-clear, refresh cookie path-scoping.
"""

from __future__ import annotations

from uuid import uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.tables import users
from src.api.auth import hash_password
from src.config import settings

pytestmark = pytest.mark.asyncio


async def _create_ada(db_setup):
    ada_id = uuid4()
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=ada_id,
                email="ada-coo@example.com",
                name="Ada Lovelace",
                hashed_password=hash_password("password123"),
                role="admin",
                is_active=True,
            )
        )
    await engine.dispose()
    return ada_id


def _parse_set_cookie(header: str) -> dict[str, str | bool]:
    parts = [p.strip() for p in header.split(";")]
    name, value = parts[0].split("=", 1)
    attrs: dict[str, str | bool] = {"_name": name, "_value": value}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            attrs[k.strip().lower()] = v.strip()
        else:
            attrs[p.strip().lower()] = True
    return attrs


def _cookies_from_response(resp) -> dict[str, dict[str, str | bool]]:
    return {
        c["_name"]: c
        for c in (_parse_set_cookie(h) for h in resp.headers.get_list("set-cookie"))
    }


async def test_login_sets_three_cookies_with_correct_attributes(client, db_setup):
    await _create_ada(db_setup)
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "ada-coo@example.com", "password": "password123"},
    )
    assert resp.status_code == 200
    cookies = _cookies_from_response(resp)
    assert set(cookies.keys()) == {"bb_access", "bb_refresh", "bb_csrf"}

    # bb_access: HttpOnly, Path=/, SameSite=Strict
    assert cookies["bb_access"].get("httponly") is True
    assert cookies["bb_access"].get("path") == "/"
    assert str(cookies["bb_access"].get("samesite")).lower() == "strict"

    # bb_refresh: HttpOnly, Path=/api/v1/auth, SameSite=Strict
    assert cookies["bb_refresh"].get("httponly") is True
    assert cookies["bb_refresh"].get("path") == "/api/v1/auth"
    assert str(cookies["bb_refresh"].get("samesite")).lower() == "strict"

    # bb_csrf: NOT HttpOnly (JS must read it)
    assert cookies["bb_csrf"].get("httponly") is not True
    assert str(cookies["bb_csrf"].get("samesite")).lower() == "strict"


async def test_login_response_body_returns_user_no_tokens(client, db_setup):
    await _create_ada(db_setup)
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "ada-coo@example.com", "password": "password123"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"]["user"]["email"] == "ada-coo@example.com"
    assert body["data"]["user"]["role"] == "admin"
    assert "expires_in" in body["data"]
    # Tokens MUST NOT appear in the response body — they live in cookies.
    assert "access_token" not in body["data"]
    assert "refresh_token" not in body["data"]


async def test_authenticated_request_with_cookie_succeeds(client, db_setup, auth_headers_ada):
    """auth_headers_ada logs in; cookies are in jar; GET /auth/me proves the request was auth'd."""
    resp = await client.get("/api/v1/auth/me", headers=auth_headers_ada)
    assert resp.status_code == 200
    assert resp.json()["data"]["email"] == "ada@example.com"


async def test_mutating_request_without_csrf_header_is_403(client, db_setup, auth_headers_ada):
    """Drop the X-CSRF-Token header; mutating request must 403."""
    headers = {k: v for k, v in auth_headers_ada.items() if k != "X-CSRF-Token"}
    resp = await client.post("/api/v1/parts", json={"ipn": "X-1", "name": "T"}, headers=headers)
    assert resp.status_code == 403
    assert "csrf" in resp.text.lower()


async def test_mutating_request_with_mismatched_csrf_is_403(client, db_setup, auth_headers_ada):
    headers = {**auth_headers_ada, "X-CSRF-Token": "this-does-not-match-the-cookie"}
    resp = await client.post("/api/v1/parts", json={"ipn": "X-2", "name": "T"}, headers=headers)
    assert resp.status_code == 403


async def test_safe_method_without_csrf_succeeds(client, db_setup, auth_headers_ada):
    """GET requests don't require CSRF — only mutating verbs do."""
    headers = {k: v for k, v in auth_headers_ada.items() if k != "X-CSRF-Token"}
    resp = await client.get("/api/v1/parts", headers=headers)
    assert resp.status_code == 200


async def test_x_api_key_bypasses_csrf(client, db_setup):
    """Agents posting with X-API-Key don't need CSRF (and can't have a cookie jar anyway)."""
    resp = await client.post(
        "/api/v1/parts",
        json={"ipn": "X-3", "name": "Agent-created"},
        headers={"X-API-Key": settings.agent_api_key},
    )
    assert resp.status_code == 201


async def test_bearer_header_no_longer_authenticates_humans(client, db_setup):
    """F-02-06 hard cutover: Authorization: Bearer is gone for human users."""
    from src.api.auth import create_access_token

    ada_id = await _create_ada(db_setup)
    token = create_access_token(
        {
            "sub": str(ada_id),
            "email": "ada-coo@example.com",
            "name": "Ada Lovelace",
            "role": "admin",
        }
    )
    # Note: we clear X-API-Key so the request doesn't accidentally fall through to agent auth.
    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}", "X-API-Key": ""},
    )
    assert resp.status_code == 401


async def test_logout_clears_all_three_cookies(client, db_setup, auth_headers_ada):
    """Logout must emit Set-Cookie with Max-Age=0 for all three cookies."""
    resp = await client.post("/api/v1/auth/logout", headers=auth_headers_ada)
    assert resp.status_code == 204
    cookies = _cookies_from_response(resp)
    assert set(cookies.keys()) == {"bb_access", "bb_refresh", "bb_csrf"}
    for name, c in cookies.items():
        assert c.get("max-age") == "0", f"{name} should be cleared"


async def test_refresh_without_cookie_is_401(client, db_setup):
    """A bare /auth/refresh with no bb_refresh cookie is 401, not 500."""
    resp = await client.post("/api/v1/auth/refresh")
    # 401 (no cookie) or 403 (no CSRF); refresh is NOT exempt from CSRF.
    assert resp.status_code in (401, 403)


async def test_refresh_with_cookie_rotates_all_three(client, db_setup, auth_headers_ada):
    """Successful refresh rotates bb_access, bb_refresh, bb_csrf."""
    # auth_headers_ada already logged in; cookies are in jar.
    resp = await client.post("/api/v1/auth/refresh", headers=auth_headers_ada)
    assert resp.status_code == 200
    cookies = _cookies_from_response(resp)
    assert set(cookies.keys()) == {"bb_access", "bb_refresh", "bb_csrf"}
    assert "expires_in" in resp.json()["data"]
