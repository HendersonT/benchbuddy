"""F-15-02: read_only users receive 403 on every mutating route.

One representative POST/PATCH/PUT/DELETE per router is tested.
All existing tests use admin/lab_member/agent tokens and are unaffected.
"""
from __future__ import annotations

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.tables import users
from src.api.auth import hash_password
from src.config import settings

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Fixture: a read_only JWT
# ---------------------------------------------------------------------------


@pytest.fixture
async def read_only_headers(client, db_setup):
    """Insert a read_only user, log in via /auth/login, return cookie+CSRF headers.

    After F-02-06, auth cookies are persisted automatically in the httpx
    ``AsyncClient`` cookie jar.  This fixture returns:
      - X-CSRF-Token (required for mutating requests)
      - X-API-Key cleared (so the cookie path takes effect instead of agent key)
    """
    from uuid import uuid4

    user_id = uuid4()
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=user_id,
                email="readonly@example.com",
                name="Read Only User",
                hashed_password=hash_password("password123abc"),
                role="read_only",
                is_active=True,
            )
        )
    await engine.dispose()

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "readonly@example.com", "password": "password123abc"},
    )
    assert resp.status_code == 200, resp.text

    csrf = client.cookies.get("bb_csrf")
    assert csrf is not None, "Login did not set bb_csrf cookie"
    return {"X-CSRF-Token": csrf, "X-API-Key": ""}


# ---------------------------------------------------------------------------
# inventory.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_part(client, read_only_headers):
    resp = await client.post(
        "/api/v1/parts",
        json={"ipn": "TST-0001", "name": "Forbidden Part"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


async def test_read_only_cannot_patch_part(client, db_setup, read_only_headers):
    # Create via agent (default client has agent key)
    create = await client.post("/api/v1/parts", json={"ipn": "TST-0002", "name": "A Part"})
    assert create.status_code == 201
    part_id = create.json()["data"]["id"]

    resp = await client.patch(
        f"/api/v1/parts/{part_id}",
        json={"name": "Renamed"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


async def test_read_only_cannot_delete_part(client, db_setup, read_only_headers):
    create = await client.post("/api/v1/parts", json={"ipn": "TST-0003", "name": "Del Part"})
    part_id = create.json()["data"]["id"]

    resp = await client.delete(f"/api/v1/parts/{part_id}", headers=read_only_headers)
    assert resp.status_code == 403


async def test_read_only_cannot_receive_stock(client, db_setup, read_only_headers):
    create = await client.post("/api/v1/parts", json={"ipn": "TST-0004", "name": "Stock Part"})
    part_id = create.json()["data"]["id"]

    resp = await client.post(
        f"/api/v1/parts/{part_id}/stock/receive",
        json={"quantity": 5},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


async def test_read_only_cannot_create_category(client, read_only_headers):
    resp = await client.post(
        "/api/v1/categories",
        json={"name": "ForbiddenCat"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


async def test_read_only_cannot_create_location(client, read_only_headers):
    resp = await client.post(
        "/api/v1/locations",
        json={"name": "Freezer X", "location_type": "freezer"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# purchasing.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_supplier(client, read_only_headers):
    resp = await client.post(
        "/api/v1/suppliers",
        json={"name": "Forbidden Supplier"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# budget.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_funding_source(client, read_only_headers):
    resp = await client.post(
        "/api/v1/funding-sources",
        json={"name": "Forbidden Grant", "total_amount": 10000},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# barcode.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_resolve_barcode(client, read_only_headers):
    resp = await client.post(
        "/api/v1/barcode/resolve",
        json={"data": "BB:part:00000000-0000-0000-0000-000000000001"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# experiments.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_experiment(client, read_only_headers):
    resp = await client.post(
        "/api/v1/experiments",
        json={"title": "Forbidden Experiment", "experimenter": "alice"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# protocols.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_protocol(client, read_only_headers):
    resp = await client.post(
        "/api/v1/protocols",
        json={
            "name": "Forbidden Protocol",
            "category": "general",
            "author": "alice",
            "steps": [],
        },
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# operations.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_chore(client, read_only_headers):
    resp = await client.post(
        "/api/v1/chores",
        json={
            "name": "Forbidden Chore",
            "category": "cleaning",
            "frequency": "weekly",
        },
        headers=read_only_headers,
    )
    assert resp.status_code == 403


async def test_read_only_cannot_create_equipment(client, read_only_headers):
    resp = await client.post(
        "/api/v1/equipment",
        json={"name": "Forbidden Equipment", "manufacturer": "ACME"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# plasmids.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_plasmid(client, read_only_headers):
    resp = await client.post(
        "/api/v1/plasmids",
        json={"name": "pForbidden"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# primers.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_primer(client, read_only_headers):
    resp = await client.post(
        "/api/v1/primers",
        json={"name": "FORB_0001", "sequence": "ATCGATCG"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# projects.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_project(client, read_only_headers):
    resp = await client.post(
        "/api/v1/projects",
        json={"name": "Forbidden Project", "pi": "alice"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# ordering.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_order_request(client, read_only_headers):
    resp = await client.post(
        "/api/v1/ordering/requests",
        json={"title": "Forbidden Order", "item_name": "FBS", "quantity": 1, "unit": "bottle"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# journal.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_journal_entry(client, read_only_headers):
    resp = await client.post(
        "/api/v1/journal",
        json={"content": "Forbidden journal entry"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# onboarding.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_checklist(client, read_only_headers):
    resp = await client.post(
        "/api/v1/onboarding/checklists",
        json={"name": "Forbidden Checklist", "items": []},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# references.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_reference(client, read_only_headers):
    resp = await client.post(
        "/api/v1/references",
        json={"title": "Forbidden Reference", "ref_type": "paper"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# files.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_folder(client, read_only_headers):
    resp = await client.post(
        "/api/v1/folders",
        json={"name": "ForbiddenFolder"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# tasks.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_task(client, read_only_headers):
    resp = await client.post(
        "/api/v1/tasks",
        json={"title": "Forbidden Task"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# boards.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_board(client, read_only_headers):
    resp = await client.post(
        "/api/v1/boards",
        json={"name": "Forbidden Board"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# notifications.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_mark_all_read(client, read_only_headers):
    resp = await client.post(
        "/api/v1/notifications/mark-all-read",
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# calendar.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_create_calendar_event(client, read_only_headers):
    resp = await client.post(
        "/api/v1/calendar/events",
        json={
            "title": "Forbidden Event",
            "start": "2026-06-01T09:00:00",
            "end": "2026-06-01T10:00:00",
        },
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# agent.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_log_experiment_via_agent(client, read_only_headers):
    resp = await client.post(
        "/api/v1/agent/log-experiment",
        json={
            "title": "Forbidden",
            "experimenter": "alice",
            "date": "2026-06-01",
            "materials": [],
        },
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# telegram.py
# ---------------------------------------------------------------------------


async def test_read_only_cannot_bind_telegram(client, read_only_headers):
    resp = await client.post(
        "/api/v1/notifications/telegram/bind-code",
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# auth_routes.py — change-password
# ---------------------------------------------------------------------------


async def test_read_only_cannot_change_password(client, read_only_headers):
    resp = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "password123abc", "new_password": "NewPassword123!"},
        headers=read_only_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Sanity: read_only CAN call GET routes
# ---------------------------------------------------------------------------


async def test_read_only_can_read_parts(client, read_only_headers):
    resp = await client.get("/api/v1/parts", headers=read_only_headers)
    assert resp.status_code == 200


async def test_read_only_can_read_auth_me(client, read_only_headers):
    resp = await client.get("/api/v1/auth/me", headers=read_only_headers)
    assert resp.status_code == 200
    assert resp.json()["data"]["role"] == "read_only"
