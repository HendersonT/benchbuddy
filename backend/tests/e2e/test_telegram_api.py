from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


async def test_status_unbound_by_default(client):
    resp = await client.get("/api/v1/notifications/telegram/status")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["bound"] is False
    # Bot username may be empty when TELEGRAM_BOT_USERNAME isn't configured
    assert "bot_username" in data
    assert "bot_link" in data


async def test_create_bind_code_returns_code(client):
    resp = await client.post("/api/v1/notifications/telegram/bind-code")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert isinstance(data["code"], str)
    assert len(data["code"]) >= 16
    assert "expires_at" in data
    # deeplink is null when bot username unset; that's acceptable
    assert "deeplink" in data


async def test_unbind_is_idempotent(client):
    # Calling unbind on a never-bound user should still return 204
    resp = await client.post("/api/v1/notifications/telegram/unbind")
    assert resp.status_code == 204


async def test_bind_codes_are_unique(client):
    a = await client.post("/api/v1/notifications/telegram/bind-code")
    b = await client.post("/api/v1/notifications/telegram/bind-code")
    assert a.json()["data"]["code"] != b.json()["data"]["code"]
