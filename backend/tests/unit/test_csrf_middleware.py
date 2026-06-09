from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from httpx import ASGITransport, AsyncClient

from src.api.cookies import BB_CSRF
from src.api.csrf import CsrfMiddleware

pytestmark = pytest.mark.asyncio


def _build_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(CsrfMiddleware)

    @app.get("/api/v1/things")
    async def list_things():
        return {"ok": True}

    @app.post("/api/v1/things")
    async def create_thing():
        return JSONResponse({"ok": True}, status_code=201)

    @app.post("/api/v1/auth/login")
    async def login():
        return {"ok": True}

    @app.post("/api/v1/auth/logout")
    async def logout():
        return {"ok": True}

    @app.post("/api/v1/auth/change-password")
    async def change_password():
        return {"ok": True}

    @app.websocket("/api/v1/ws/notifications")
    async def ws_endpoint(websocket):  # pragma: no cover — handshake only
        await websocket.accept()
        await websocket.close()

    return app


async def _client():
    return AsyncClient(transport=ASGITransport(app=_build_app()), base_url="http://test")


async def test_get_request_skips_csrf_check():
    async with await _client() as c:
        r = await c.get("/api/v1/things")
        assert r.status_code == 200


async def test_post_without_csrf_header_is_rejected():
    async with await _client() as c:
        r = await c.post("/api/v1/things", cookies={BB_CSRF: "abc"})
        assert r.status_code == 403
        assert "csrf" in r.text.lower()


async def test_post_without_csrf_cookie_is_rejected():
    async with await _client() as c:
        r = await c.post("/api/v1/things", headers={"X-CSRF-Token": "abc"})
        assert r.status_code == 403


async def test_post_with_mismatched_csrf_is_rejected():
    async with await _client() as c:
        r = await c.post(
            "/api/v1/things",
            cookies={BB_CSRF: "abc"},
            headers={"X-CSRF-Token": "xyz"},
        )
        assert r.status_code == 403


async def test_post_with_matching_csrf_is_accepted():
    async with await _client() as c:
        r = await c.post(
            "/api/v1/things",
            cookies={BB_CSRF: "samevalue"},
            headers={"X-CSRF-Token": "samevalue"},
        )
        assert r.status_code == 201


async def test_x_api_key_skips_csrf_check():
    async with await _client() as c:
        r = await c.post("/api/v1/things", headers={"X-API-Key": "any-value"})
        assert r.status_code == 201


async def test_x_api_key_empty_does_not_skip_csrf():
    """An empty X-API-Key string is treated as 'no key' (matches existing auth)."""
    async with await _client() as c:
        r = await c.post("/api/v1/things", headers={"X-API-Key": ""})
        assert r.status_code == 403


async def test_login_endpoint_skips_csrf_check():
    async with await _client() as c:
        r = await c.post("/api/v1/auth/login")
        assert r.status_code == 200


async def test_logout_endpoint_skips_csrf_check():
    async with await _client() as c:
        r = await c.post("/api/v1/auth/logout")
        assert r.status_code == 200


async def test_change_password_requires_csrf():
    async with await _client() as c:
        r = await c.post("/api/v1/auth/change-password")
        assert r.status_code == 403


async def test_refresh_endpoint_requires_csrf():
    """Refresh is a mutating route — CSRF still required even though cookies live at /api/v1/auth."""
    app = FastAPI()
    app.add_middleware(CsrfMiddleware)

    @app.post("/api/v1/auth/refresh")
    async def refresh():
        return {"ok": True}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/api/v1/auth/refresh")
        assert r.status_code == 403


async def test_constant_time_compare_used():
    """Sanity check: mismatched tokens of equal length still 403 (not a length-leak proxy)."""
    async with await _client() as c:
        r = await c.post(
            "/api/v1/things",
            cookies={BB_CSRF: "aaaaaaaaaaaaaaaa"},
            headers={"X-CSRF-Token": "bbbbbbbbbbbbbbbb"},
        )
        assert r.status_code == 403
