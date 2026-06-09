from __future__ import annotations

import pytest
import sqlalchemy as sa
from datetime import date
from uuid import uuid4

from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.tables import users
from src.api.auth import hash_password
from src.config import settings
from tests.e2e.conftest import AGENT_USER_ID, login_as

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

async def _create_lab_member(app, name: str = "Lab Member"):
    """Insert a lab_member user, log in, and return (user_id, user_client, headers).

    Each call returns a *separate* AsyncClient with its own cookie jar so
    multiple concurrent sessions don't clobber each other.  The caller must
    ``await user_client.aclose()`` when done.
    """
    user_id = uuid4()
    email = f"{uuid4().hex[:8]}@test.com"
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=user_id,
                email=email,
                name=name,
                hashed_password=hash_password("password123"),
                role="lab_member",
                is_active=True,
            )
        )
    await engine.dispose()
    user_client, headers = await login_as(app, email, "password123")
    return user_id, user_client, headers


async def _create_admin(app, name: str = "Admin User"):
    """Insert an admin user, log in, and return (user_id, user_client, headers).

    Each call returns a *separate* AsyncClient with its own cookie jar.
    The caller must ``await user_client.aclose()`` when done.
    """
    user_id = uuid4()
    email = f"{uuid4().hex[:8]}@test.com"
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=user_id,
                email=email,
                name=name,
                hashed_password=hash_password("password123"),
                role="admin",
                is_active=True,
            )
        )
    await engine.dispose()
    user_client, headers = await login_as(app, email, "password123")
    return user_id, user_client, headers


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

AGENT_USER_ID_STR = str(AGENT_USER_ID)


async def _create_journal_entry(client, title="Test Entry", **kwargs):
    payload = {
        "title": title,
        "content": kwargs.get("content", "Some lab notes."),
        "author_id": kwargs.get("author_id", AGENT_USER_ID_STR),
        "tags": kwargs.get("tags", []),
        "status": kwargs.get("status", "draft"),
    }
    if "date" in kwargs:
        payload["date"] = kwargs["date"]
    if "project_id" in kwargs:
        payload["project_id"] = kwargs["project_id"]
    resp = await client.post("/api/v1/journal", json=payload)
    assert resp.status_code == 201
    return resp.json()["data"]


# ---------------------------------------------------------------------------
# Journal Entry CRUD
# ---------------------------------------------------------------------------


async def test_create_journal_entry(client):
    resp = await client.post("/api/v1/journal", json={
        "title": "PEI Transfection Day",
        "content": "Ran 6 PEI transfections in 6-well plates.",
        "author_id": AGENT_USER_ID_STR,
        "tags": ["transfection", "pei"],
        "status": "draft",
    })
    assert resp.status_code == 201
    entry = resp.json()["data"]
    assert entry["title"] == "PEI Transfection Day"
    assert entry["tags"] == ["transfection", "pei"]
    assert entry["status"] == "draft"
    assert entry["author_id"] == AGENT_USER_ID_STR
    assert entry["is_archived"] is False


async def test_list_journal_entries(client):
    await _create_journal_entry(client, title="Entry A")
    await _create_journal_entry(client, title="Entry B")

    resp = await client.get("/api/v1/journal")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert len(body["data"]) == 2


async def test_list_journal_entries_filter_by_status(client):
    await _create_journal_entry(client, title="Draft", status="draft")
    await _create_journal_entry(client, title="Published", status="published")

    resp = await client.get("/api/v1/journal", params={"status": "published"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["title"] == "Published"


async def test_list_journal_entries_search(client):
    await _create_journal_entry(
        client, title="PEI Transfection", content="Used PEI protocol."
    )
    await _create_journal_entry(
        client, title="Flow Cytometry", content="Analyzed CD22."
    )

    resp = await client.get("/api/v1/journal", params={"search": "transfection"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["title"] == "PEI Transfection"


async def test_get_journal_entry_detail(client):
    entry = await _create_journal_entry(client, title="Detail Test")
    entry_id = entry["id"]

    resp = await client.get(f"/api/v1/journal/{entry_id}")
    assert resp.status_code == 200
    detail = resp.json()["data"]
    assert detail["title"] == "Detail Test"
    assert "links" in detail
    assert "auto_activity" in detail


async def test_update_journal_entry(client):
    entry = await _create_journal_entry(client, title="Original")
    entry_id = entry["id"]

    resp = await client.patch(f"/api/v1/journal/{entry_id}", json={
        "title": "Updated Title",
        "content": "Updated content.",
        "status": "published",
    })
    assert resp.status_code == 200
    updated = resp.json()["data"]
    assert updated["title"] == "Updated Title"
    assert updated["content"] == "Updated content."
    assert updated["status"] == "published"


async def test_archive_journal_entry(client):
    entry = await _create_journal_entry(client, title="To Archive")
    entry_id = entry["id"]

    resp = await client.delete(f"/api/v1/journal/{entry_id}")
    assert resp.status_code == 200
    archived = resp.json()["data"]
    assert archived["is_archived"] is True

    # Archived entries should not appear in list
    resp = await client.get("/api/v1/journal")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 0


async def test_archive_journal_entry_rejects_non_author(client, app, db_setup):
    """F-13-11: only the author or an admin may archive a journal entry.

    Each user gets their own AsyncClient (separate cookie jar) so concurrent
    sessions don't clobber each other after F-02-06 cookie auth migration.
    """
    author_id, author_ac, author_headers = await _create_lab_member(app, "Author User")
    _other_id, other_ac, other_headers = await _create_lab_member(app, "Other User")
    _admin_id, admin_ac, admin_headers = await _create_admin(app, "Admin User")

    try:
        # Author creates two entries (use the agent client which has API-key auth)
        entry_a = await _create_journal_entry(
            client, title="Author Entry A", author_id=str(author_id)
        )
        entry_b = await _create_journal_entry(
            client, title="Author Entry B", author_id=str(author_id)
        )

        # other_user tries to archive entry_a → 403
        resp = await other_ac.delete(
            f"/api/v1/journal/{entry_a['id']}", headers=other_headers
        )
        assert resp.status_code == 403

        # author archives entry_a → 200
        resp = await author_ac.delete(
            f"/api/v1/journal/{entry_a['id']}", headers=author_headers
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["is_archived"] is True

        # admin archives entry_b → 200
        resp = await admin_ac.delete(
            f"/api/v1/journal/{entry_b['id']}", headers=admin_headers
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["is_archived"] is True
    finally:
        await author_ac.aclose()
        await other_ac.aclose()
        await admin_ac.aclose()


async def test_get_nonexistent_entry_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/journal/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "JOURNAL_ENTRY_NOT_FOUND"


# ---------------------------------------------------------------------------
# Links
# ---------------------------------------------------------------------------


async def test_add_and_remove_links(client):
    entry = await _create_journal_entry(client, title="Link Test")
    entry_id = entry["id"]
    fake_exp_id = "00000000-0000-0000-0000-000000000001"

    # Add link
    resp = await client.post(f"/api/v1/journal/{entry_id}/links", json={
        "entity_type": "experiment",
        "entity_id": fake_exp_id,
        "label": "PEI Transfection #3",
    })
    assert resp.status_code == 201
    link = resp.json()["data"]
    assert link["entity_type"] == "experiment"
    assert link["entity_id"] == fake_exp_id
    assert link["label"] == "PEI Transfection #3"
    link_id = link["id"]

    # Verify link appears in detail
    resp = await client.get(f"/api/v1/journal/{entry_id}")
    assert resp.status_code == 200
    detail = resp.json()["data"]
    assert len(detail["links"]) == 1

    # Remove link
    resp = await client.delete(f"/api/v1/journal/{entry_id}/links/{link_id}")
    assert resp.status_code == 204

    # Verify link is gone
    resp = await client.get(f"/api/v1/journal/{entry_id}")
    assert resp.status_code == 200
    assert len(resp.json()["data"]["links"]) == 0


async def test_duplicate_link_returns_409(client):
    entry = await _create_journal_entry(client, title="Dup Link")
    entry_id = entry["id"]
    fake_id = "00000000-0000-0000-0000-000000000002"

    await client.post(f"/api/v1/journal/{entry_id}/links", json={
        "entity_type": "experiment",
        "entity_id": fake_id,
    })

    resp = await client.post(f"/api/v1/journal/{entry_id}/links", json={
        "entity_type": "experiment",
        "entity_id": fake_id,
    })
    assert resp.status_code == 409
    assert resp.json()["errors"][0]["code"] == "DUPLICATE_JOURNAL_LINK"


# ---------------------------------------------------------------------------
# Daily activity endpoint
# ---------------------------------------------------------------------------


async def test_daily_activity_endpoint(client):
    today = date.today().isoformat()
    resp = await client.get("/api/v1/journal/daily-activity", params={
        "date": today,
        "author_id": AGENT_USER_ID_STR,
    })
    assert resp.status_code == 200
    body = resp.json()["data"]
    assert "chore_completions" in body
    assert "experiments" in body


# ---------------------------------------------------------------------------
# Response envelope
# ---------------------------------------------------------------------------


async def test_journal_returns_envelope(client):
    resp = await client.get("/api/v1/journal")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body
