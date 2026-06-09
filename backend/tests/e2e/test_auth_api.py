"""E2E tests for auth-related rate-limit behaviour.

F-02-03: ensure the X-API-Key path is rate-limited the same way the login
endpoint is — 5 wrong attempts in a 60-second window → 429 on the 6th.
"""
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from src.api.rate_limit import api_key_limiter
from src.main import create_app

pytestmark = pytest.mark.asyncio


async def test_api_key_path_rate_limits_after_5_wrong_keys(db_setup):
    """F-02-03: brute-force protection on X-API-Key. 5 wrong keys → 429 on 6th."""
    # Clear any state from prior tests (limiter is a process-wide singleton).
    api_key_limiter._buckets.clear()  # noqa: SLF001 — test-only

    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-API-Key": "wrong-key"},
    ) as bad_client:
        # First 5 wrong keys → 401 (no other auth)
        for i in range(5):
            r = await bad_client.get("/api/v1/parts")
            assert r.status_code == 401, (
                f"Attempt {i+1}: expected 401, got {r.status_code} ({r.text!r})"
            )
        # 6th attempt → 429 (limiter trips before the 401 path)
        r = await bad_client.get("/api/v1/parts")
        assert r.status_code == 429, (
            f"Expected 429 on 6th attempt, got {r.status_code} ({r.text!r})"
        )
        # Clients need this to back off. 60s matches RateLimiter window default.
        assert r.headers.get("Retry-After") == "60"

    # Clean up so other tests aren't affected.
    api_key_limiter._buckets.clear()  # noqa: SLF001 — test-only
