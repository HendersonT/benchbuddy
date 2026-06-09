from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.tables import system_samples, users
from src.api.auth import hash_password
from src.config import settings


@pytest.fixture
async def admin_headers(client, db_setup):
    """Create an admin user, log in via /auth/login, return cookie+CSRF headers.

    After F-02-06, auth cookies are persisted automatically in the httpx
    ``AsyncClient`` cookie jar.  This fixture returns:
      - X-CSRF-Token (required for mutating requests)
      - X-API-Key cleared (so the cookie path takes effect instead of agent key)
    """
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(sa.insert(users).values(
            id=uuid4(),
            email="admin@test.local",
            name="Test Admin",
            hashed_password=hash_password("password123"),
            role="admin",
            is_active=True,
        ))
    await engine.dispose()

    resp = await client.post("/api/v1/auth/login", json={
        "email": "admin@test.local", "password": "password123",
    })
    assert resp.status_code == 200, resp.text

    csrf = client.cookies.get("bb_csrf")
    assert csrf is not None, "Login did not set bb_csrf cookie"
    return {"X-CSRF-Token": csrf, "X-API-Key": ""}


async def test_admin_live_requires_admin(client):
    # No Authorization header set. The base `client` fixture sets X-API-Key
    # to the agent key (per conftest); the agent role is NOT admin, so this
    # must be rejected.
    resp = await client.get("/api/v1/admin/system/live")
    assert resp.status_code in (401, 403)


async def test_admin_live_returns_snapshot(client, admin_headers):
    resp = await client.get("/api/v1/admin/system/live", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "data" in body
    data = body["data"]
    assert "host" in data and "containers" in data and "storage" in data and "top_tables" in data


async def test_admin_history_rejects_bad_window(client, admin_headers):
    resp = await client.get(
        "/api/v1/admin/system/history?window=2d&metric=cpu",
        headers=admin_headers,
    )
    assert resp.status_code == 400


async def test_admin_history_returns_series(client, admin_headers):
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(sa.insert(system_samples).values(
            id=uuid4(),
            sampled_at=datetime.now(timezone.utc),
            cpu_percent=25.0,
            storage_breakdown={"uploads": 1},
        ))
    await engine.dispose()

    resp = await client.get(
        "/api/v1/admin/system/history?window=1h&metric=cpu",
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["window"] == "1h"
    assert data["interval_seconds"] == 60
    assert any(s["points"] for s in data["series"])


async def test_admin_storage_endpoint_works(client, admin_headers):
    resp = await client.get("/api/v1/admin/system/storage", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert "disk_total_bytes" in data and "breakdown" in data and "top_tables" in data


async def test_admin_status_reports_retention(client, admin_headers):
    resp = await client.get("/api/v1/admin/system/status", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["retention_days"] == settings.monitoring_retention_days
