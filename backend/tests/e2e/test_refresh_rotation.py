"""F-02-06b — refresh-token rotation + reuse detection.

End-to-end tests: rotation rotates, reuse kills the family, logout
revokes one, logout-all revokes everything, post-cutover cookies fail
cleanly, expired rows are lazily cleaned up.

Cookie domain note: httpx stores cookies received from ASGITransport with
base_url="https://test" under domain "test.local" (not "test").  Therefore:
  - Read cookies from the jar via ac.cookies.get("name") with no domain arg.
  - When manually injecting cookies into a fresh client, use domain="test.local"
    and the correct path so httpx includes them in request headers.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.tables import refresh_tokens, users
from src.api.auth import create_refresh_token, hash_password
from src.config import settings
from tests.e2e.conftest import login_as

pytestmark = pytest.mark.asyncio

# Domain that httpx uses when storing cookies received from the ASGI transport.
_COOKIE_DOMAIN = "test.local"


async def _create_user(email: str = "rotuser@example.com") -> UUID:
    uid = uuid4()
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=uid,
                email=email,
                name="Rotation User",
                hashed_password=hash_password("password123"),
                role="lab_member",
                is_active=True,
            )
        )
    await engine.dispose()
    return uid


async def _row_exists(jti: UUID) -> bool:
    engine = create_async_engine(settings.database_url, echo=False)
    try:
        async with engine.connect() as conn:
            result = await conn.execute(
                sa.select(refresh_tokens.c.jti).where(refresh_tokens.c.jti == jti)
            )
            return result.first() is not None
    finally:
        await engine.dispose()


def _make_replay_client(app, refresh_token: str, csrf_token: str) -> AsyncClient:
    """Return a fresh AsyncClient with a manually-injected refresh + CSRF cookie pair.

    Uses domain="test.local" so httpx actually sends the cookies to the
    ASGITransport (which resolves "https://test" → domain "test.local").
    """
    transport = ASGITransport(app=app)
    ac = AsyncClient(transport=transport, base_url="https://test")
    ac.cookies.set("bb_refresh", refresh_token, domain=_COOKIE_DOMAIN, path="/api/v1/auth")
    ac.cookies.set("bb_csrf", csrf_token, domain=_COOKIE_DOMAIN, path="/")
    return ac


# ---------------------------------------------------------------------------
# Happy rotation
# ---------------------------------------------------------------------------


async def test_refresh_rotates_the_refresh_cookie(app, db_setup):
    await _create_user()
    ac, hdrs = await login_as(app, "rotuser@example.com", "password123")
    try:
        first_refresh = ac.cookies.get("bb_refresh")

        resp = await ac.post("/api/v1/auth/refresh", headers=hdrs)
        assert resp.status_code == 200, resp.text

        second_refresh = ac.cookies.get("bb_refresh")
        assert second_refresh is not None
        assert second_refresh != first_refresh
    finally:
        await ac.aclose()


# ---------------------------------------------------------------------------
# Reuse detection: replay an already-rotated refresh JWT
# ---------------------------------------------------------------------------


async def test_replaying_rotated_token_triggers_family_revoke(app, db_setup):
    await _create_user()
    ac, hdrs = await login_as(app, "rotuser@example.com", "password123")
    try:
        original_refresh = ac.cookies.get("bb_refresh")

        # First refresh succeeds.
        ok = await ac.post("/api/v1/auth/refresh", headers=hdrs)
        assert ok.status_code == 200, ok.text

        # After rotation bb_csrf is also rotated; update the CSRF header.
        new_csrf = ac.cookies.get("bb_csrf")
        hdrs = {"X-CSRF-Token": new_csrf, "X-API-Key": ""}

        # The new (post-rotation) refresh cookie is now in the jar.
        new_refresh = ac.cookies.get("bb_refresh")
        assert new_refresh != original_refresh

        # Replay the ORIGINAL refresh token via a fresh client.  The replay
        # should detect reuse and revoke the whole family.
        stale_csrf = "stale-csrf-value-for-test"
        async with _make_replay_client(app, original_refresh, stale_csrf) as replay_ac:
            replay_resp = await replay_ac.post(
                "/api/v1/auth/refresh",
                headers={"X-CSRF-Token": stale_csrf, "X-API-Key": ""},
            )
            assert replay_resp.status_code == 401, replay_resp.text

        # The previously-valid new_refresh cookie is now also rejected — the
        # whole family was revoked.
        followup = await ac.post("/api/v1/auth/refresh", headers=hdrs)
        assert followup.status_code == 401, followup.text
    finally:
        await ac.aclose()


# ---------------------------------------------------------------------------
# Other-family isolation
# ---------------------------------------------------------------------------


async def test_reuse_on_one_family_does_not_kill_other_family(app, db_setup):
    await _create_user()

    device_a, hdrs_a = await login_as(app, "rotuser@example.com", "password123")
    device_b, hdrs_b = await login_as(app, "rotuser@example.com", "password123")
    try:
        # Trigger reuse on device A: refresh once, then replay the original.
        original_a = device_a.cookies.get("bb_refresh")
        first_ok = await device_a.post("/api/v1/auth/refresh", headers=hdrs_a)
        assert first_ok.status_code == 200

        stale_csrf = "stale-csrf-value-for-test"
        async with _make_replay_client(app, original_a, stale_csrf) as replay_ac:
            replay_resp = await replay_ac.post(
                "/api/v1/auth/refresh",
                headers={"X-CSRF-Token": stale_csrf, "X-API-Key": ""},
            )
            assert replay_resp.status_code == 401

        # Device B is a different family — must still refresh fine.
        b_resp = await device_b.post("/api/v1/auth/refresh", headers=hdrs_b)
        assert b_resp.status_code == 200, b_resp.text
    finally:
        await device_a.aclose()
        await device_b.aclose()


# ---------------------------------------------------------------------------
# Logout revokes the current row only
# ---------------------------------------------------------------------------


async def test_logout_revokes_current_refresh_row(app, db_setup):
    await _create_user()

    device_a, hdrs_a = await login_as(app, "rotuser@example.com", "password123")
    device_b, hdrs_b = await login_as(app, "rotuser@example.com", "password123")
    try:
        # Capture A's refresh BEFORE logout, then log A out.
        a_refresh = device_a.cookies.get("bb_refresh")
        logout_resp = await device_a.post("/api/v1/auth/logout", headers=hdrs_a)
        assert logout_resp.status_code == 204

        # Replay A's old refresh token via a new client — must be 401.
        stale_csrf = "stale-csrf-value-for-test"
        async with _make_replay_client(app, a_refresh, stale_csrf) as replay_ac:
            resp = await replay_ac.post(
                "/api/v1/auth/refresh",
                headers={"X-CSRF-Token": stale_csrf, "X-API-Key": ""},
            )
            assert resp.status_code == 401

        # Device B is unaffected.
        b_resp = await device_b.post("/api/v1/auth/refresh", headers=hdrs_b)
        assert b_resp.status_code == 200
    finally:
        await device_a.aclose()
        await device_b.aclose()


# ---------------------------------------------------------------------------
# /auth/logout-all
# ---------------------------------------------------------------------------


async def test_logout_all_revokes_every_family_for_user(app, db_setup):
    await _create_user()

    device_a, hdrs_a = await login_as(app, "rotuser@example.com", "password123")
    device_b, hdrs_b = await login_as(app, "rotuser@example.com", "password123")
    try:
        # Capture refresh tokens before logout-all clears device A's cookies.
        a_refresh = device_a.cookies.get("bb_refresh")
        b_refresh = device_b.cookies.get("bb_refresh")

        resp = await device_a.post("/api/v1/auth/logout-all", headers=hdrs_a)
        assert resp.status_code == 204, resp.text

        # Both devices' refresh tokens should now be revoked.
        stale_csrf = "stale-csrf-value-for-test"

        async with _make_replay_client(app, a_refresh, stale_csrf) as replay_a:
            a_after = await replay_a.post(
                "/api/v1/auth/refresh",
                headers={"X-CSRF-Token": stale_csrf, "X-API-Key": ""},
            )
            assert a_after.status_code == 401

        async with _make_replay_client(app, b_refresh, stale_csrf) as replay_b:
            b_after = await replay_b.post(
                "/api/v1/auth/refresh",
                headers={"X-CSRF-Token": stale_csrf, "X-API-Key": ""},
            )
            assert b_after.status_code == 401
    finally:
        await device_a.aclose()
        await device_b.aclose()


async def test_logout_all_requires_csrf(app, db_setup):
    await _create_user()
    device_a, _hdrs = await login_as(app, "rotuser@example.com", "password123")
    try:
        # Omit the X-CSRF-Token header — should be 403.
        resp = await device_a.post("/api/v1/auth/logout-all")
        assert resp.status_code == 403, resp.text
    finally:
        await device_a.aclose()


async def test_logout_all_requires_authentication(app, db_setup):
    # Provide a self-consistent CSRF pair (header + cookie with matching values
    # so the middleware passes) but no bb_access cookie, so the auth dependency
    # rejects with 401.
    fake_csrf = "fake-csrf-no-auth"
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://test") as ac:
        # Use domain="test.local" so httpx sends the cookie in the request.
        ac.cookies.set("bb_csrf", fake_csrf, domain=_COOKIE_DOMAIN, path="/")
        resp = await ac.post(
            "/api/v1/auth/logout-all",
            headers={"X-CSRF-Token": fake_csrf, "X-API-Key": ""},
        )
        # No bb_access cookie → 401 from require_writer / get_current_user.
        assert resp.status_code == 401, resp.text


# ---------------------------------------------------------------------------
# Post-cutover stale cookie — JWT valid, jti unknown
# ---------------------------------------------------------------------------


async def test_unknown_jti_returns_401_without_family_action(app, db_setup):
    user_id = await _create_user()

    forged_jti = uuid4()
    forged_fam = uuid4()
    token = create_refresh_token(
        {
            "sub": str(user_id),
            "email": "rotuser@example.com",
            "name": "Rotation User",
            "role": "lab_member",
        },
        jti=forged_jti,
        fam=forged_fam,
    )

    fake_csrf = "fake-csrf-for-unknown-jti-test"
    async with _make_replay_client(app, token, fake_csrf) as ac:
        resp = await ac.post(
            "/api/v1/auth/refresh",
            headers={"X-CSRF-Token": fake_csrf, "X-API-Key": ""},
        )
        assert resp.status_code == 401, resp.text


# ---------------------------------------------------------------------------
# Lazy cleanup on refresh
# ---------------------------------------------------------------------------


async def test_refresh_deletes_expired_rows_for_user(app, db_setup):
    user_id = await _create_user()
    device_a, hdrs_a = await login_as(app, "rotuser@example.com", "password123")
    try:
        # Seed an expired row (past the 30-day grace) for this user.
        stale_jti = uuid4()
        engine = create_async_engine(settings.database_url, echo=False)
        async with engine.begin() as conn:
            await conn.execute(
                sa.insert(refresh_tokens).values(
                    jti=stale_jti,
                    family_id=uuid4(),
                    user_id=user_id,
                    parent_jti=None,
                    issued_at=datetime.now(timezone.utc) - timedelta(days=60),
                    expires_at=datetime.now(timezone.utc) - timedelta(days=31),
                    rotated_at=None,
                    revoked_at=None,
                    revoked_reason=None,
                )
            )
        await engine.dispose()

        assert await _row_exists(stale_jti) is True

        resp = await device_a.post("/api/v1/auth/refresh", headers=hdrs_a)
        assert resp.status_code == 200

        assert await _row_exists(stale_jti) is False
    finally:
        await device_a.aclose()
