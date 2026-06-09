from __future__ import annotations

from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.tables import users
from src.api.auth import hash_password
from src.config import settings
from tests.e2e.conftest import login_as

pytestmark = pytest.mark.asyncio

# The agent user (seeded in conftest.py)
AGENT_USER_ID = "00000000-0000-0000-0000-000000000000"


async def _create_user(name="Test User"):
    """Insert a user directly into the DB for FK references."""
    email = f"{uuid4().hex[:8]}@test.com"
    user_id = uuid4()
    engine = create_async_engine(settings.database_url)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=user_id,
                email=email,
                name=name,
                hashed_password="$2b$12$dummy",
                role="lab_member",
            )
        )
    await engine.dispose()
    return {"id": str(user_id), "email": email, "name": name}


async def _create_auth_user(app, name: str = "Auth User", role: str = "lab_member"):
    """Insert a user, log in, return (user_id, user_client, headers).

    Each call returns a *separate* AsyncClient with its own cookie jar so
    multiple concurrent sessions don't clobber each other (F-02-06).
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
                role=role,
                is_active=True,
            )
        )
    await engine.dispose()
    user_client, headers = await login_as(app, email, "password123")
    return user_id, user_client, headers


async def _create_checklist(client, name="New Lab Member", role="research_associate"):
    resp = await client.post(
        "/api/v1/onboarding/checklists",
        json={
            "name": name,
            "role": role,
            "description": "Onboarding for new members",
            "items": [
                {"title": "Lab safety training", "category": "safety", "required": True},
                {"title": "Get keycard", "category": "access", "required": True},
                {"title": "Read wiki", "category": "protocols", "required": False},
            ],
        },
    )
    assert resp.status_code == 201
    return resp.json()["data"]


async def test_create_and_list_checklists(client):
    checklist = await _create_checklist(client)
    assert checklist["name"] == "New Lab Member"
    assert checklist["role"] == "research_associate"

    resp = await client.get("/api/v1/onboarding/checklists")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) >= 1


async def test_get_checklist_detail(client):
    checklist = await _create_checklist(client)
    checklist_id = checklist["id"]

    resp = await client.get(f"/api/v1/onboarding/checklists/{checklist_id}")
    assert resp.status_code == 200
    detail = resp.json()["data"]
    assert detail["checklist"]["name"] == "New Lab Member"
    assert len(detail["items"]) == 3
    assert detail["items"][0]["title"] == "Lab safety training"


async def test_get_nonexistent_checklist_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/onboarding/checklists/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "CHECKLIST_NOT_FOUND"


async def test_create_assignment(client):
    user = await _create_user()
    checklist = await _create_checklist(client, name="Assignment Test")

    resp = await client.post(
        "/api/v1/onboarding/assignments",
        json={
            "checklist_id": checklist["id"],
            "user_id": user["id"],
            "assigned_by": "ada",
        },
    )
    assert resp.status_code == 201
    assignment = resp.json()["data"]
    assert assignment["checklist_id"] == checklist["id"]
    assert assignment["status"] == "in_progress"


async def test_list_assignments(client):
    user = await _create_user(name="List Test")
    checklist = await _create_checklist(client, name="List Assignments Test")

    await client.post(
        "/api/v1/onboarding/assignments",
        json={
            "checklist_id": checklist["id"],
            "user_id": user["id"],
            "assigned_by": "ada",
        },
    )

    resp = await client.get("/api/v1/onboarding/assignments")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) >= 1


async def test_get_assignment_detail(client):
    user = await _create_user(name="Detail Test")
    checklist = await _create_checklist(client, name="Detail Test")

    create_resp = await client.post(
        "/api/v1/onboarding/assignments",
        json={
            "checklist_id": checklist["id"],
            "user_id": user["id"],
            "assigned_by": "ada",
        },
    )
    assignment_id = create_resp.json()["data"]["id"]

    resp = await client.get(f"/api/v1/onboarding/assignments/{assignment_id}")
    assert resp.status_code == 200
    detail = resp.json()["data"]
    assert detail["assignment"]["id"] == assignment_id
    assert isinstance(detail["progress"], list)


async def test_complete_item(client, app, db_setup):
    user_id, user_ac, user_headers = await _create_auth_user(app, name="Complete Test")
    checklist = await _create_checklist(client, name="Complete Item Test")

    try:
        # Get checklist items
        detail_resp = await client.get(f"/api/v1/onboarding/checklists/{checklist['id']}")
        items = detail_resp.json()["data"]["items"]

        # Create assignment
        assign_resp = await client.post(
            "/api/v1/onboarding/assignments",
            json={
                "checklist_id": checklist["id"],
                "user_id": str(user_id),
                "assigned_by": "ada",
            },
        )
        assignment_id = assign_resp.json()["data"]["id"]

        # Complete an item as the assignee (use the user's own client)
        resp = await user_ac.post(
            f"/api/v1/onboarding/assignments/{assignment_id}/items/{items[0]['id']}/complete",
            json={"notes": "Done!"},
            headers=user_headers,
        )
        assert resp.status_code == 201
        progress = resp.json()["data"]
        assert progress["completed_at"] is not None
        assert progress["notes"] == "Done!"
    finally:
        await user_ac.aclose()


async def test_complete_all_required_items_auto_completes_assignment(client, app, db_setup):
    user_id, user_ac, user_headers = await _create_auth_user(app, name="Auto Complete")
    checklist = await _create_checklist(client, name="Auto Complete Test")

    try:
        detail_resp = await client.get(f"/api/v1/onboarding/checklists/{checklist['id']}")
        items = detail_resp.json()["data"]["items"]
        required_items = [i for i in items if i["required"]]

        assign_resp = await client.post(
            "/api/v1/onboarding/assignments",
            json={
                "checklist_id": checklist["id"],
                "user_id": str(user_id),
                "assigned_by": "ada",
            },
        )
        assignment_id = assign_resp.json()["data"]["id"]

        # Complete all required items as the assignee (use the user's own client)
        for item in required_items:
            await user_ac.post(
                f"/api/v1/onboarding/assignments/{assignment_id}/items/{item['id']}/complete",
                json={"notes": ""},
                headers=user_headers,
            )

        # Check assignment is now completed
        resp = await client.get(f"/api/v1/onboarding/assignments/{assignment_id}")
        assert resp.json()["data"]["assignment"]["status"] == "completed"
    finally:
        await user_ac.aclose()


async def test_get_nonexistent_assignment_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/onboarding/assignments/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "ASSIGNMENT_NOT_FOUND"


async def test_complete_item_rejects_non_assignee(client, app, db_setup):
    """F-13-02: only the assignee or an admin may mark items complete.

    Each user gets their own AsyncClient (separate cookie jar) so concurrent
    sessions don't clobber each other after F-02-06 cookie auth migration.
    """
    assignee_id, assignee_ac, assignee_headers = await _create_auth_user(
        app, "Assignee User", "lab_member"
    )
    _other_id, other_ac, other_headers = await _create_auth_user(
        app, "Other User", "lab_member"
    )
    _admin_id, admin_ac, admin_headers = await _create_auth_user(
        app, "Admin User", "admin"
    )

    try:
        # Admin creates a checklist via the agent client
        checklist = await _create_checklist(client, name="Ownership Test Checklist")
        items = (
            await client.get(f"/api/v1/onboarding/checklists/{checklist['id']}")
        ).json()["data"]["items"]

        # Admin creates assignment for assignee_id (using agent client)
        assign_resp = await client.post(
            "/api/v1/onboarding/assignments",
            json={
                "checklist_id": checklist["id"],
                "user_id": str(assignee_id),
                "assigned_by": "admin",
            },
        )
        assert assign_resp.status_code == 201
        assignment_id = assign_resp.json()["data"]["id"]

        # other_user tries to complete item 0 → 403
        resp = await other_ac.post(
            f"/api/v1/onboarding/assignments/{assignment_id}/items/{items[0]['id']}/complete",
            json={"notes": ""},
            headers=other_headers,
        )
        assert resp.status_code == 403

        # assignee completes item 0 → 201
        resp = await assignee_ac.post(
            f"/api/v1/onboarding/assignments/{assignment_id}/items/{items[0]['id']}/complete",
            json={"notes": "Done by assignee"},
            headers=assignee_headers,
        )
        assert resp.status_code == 201
        assert resp.json()["data"]["completed_at"] is not None

        # admin completes item 1 → 201
        resp = await admin_ac.post(
            f"/api/v1/onboarding/assignments/{assignment_id}/items/{items[1]['id']}/complete",
            json={"notes": "Done by admin"},
            headers=admin_headers,
        )
        assert resp.status_code == 201
        assert resp.json()["data"]["completed_at"] is not None
    finally:
        await assignee_ac.aclose()
        await other_ac.aclose()
        await admin_ac.aclose()
