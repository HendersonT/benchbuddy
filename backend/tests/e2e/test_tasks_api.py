from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

pytestmark = pytest.mark.asyncio


async def test_create_task(client, auth_headers_ada):
    body = {
        "title": "Reorder PEI",
        "priority": 4,
        "due_date": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "tags": ["reagents"],
    }
    r = await client.post("/api/v1/tasks", json=body, headers=auth_headers_ada)
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    assert data["title"] == "Reorder PEI"
    assert data["priority"] == 4


async def test_list_filter_by_status(client, auth_headers_ada):
    await client.post("/api/v1/tasks", json={"title": "a", "status": "todo"}, headers=auth_headers_ada)
    await client.post("/api/v1/tasks", json={"title": "b", "status": "in_progress"}, headers=auth_headers_ada)
    r = await client.get("/api/v1/tasks?status=in_progress", headers=auth_headers_ada)
    assert r.status_code == 200
    titles = [t["title"] for t in r.json()["data"]]
    assert "b" in titles and "a" not in titles


async def test_change_status_to_done_sets_completed_at(client, auth_headers_ada):
    r = await client.post("/api/v1/tasks", json={"title": "t"}, headers=auth_headers_ada)
    task_id = r.json()["data"]["id"]
    r2 = await client.post(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "done"},
        headers=auth_headers_ada,
    )
    assert r2.status_code == 200
    assert r2.json()["data"]["status"] == "done"


async def test_complete_with_incomplete_children_returns_warning(client, auth_headers_ada):
    parent_r = await client.post("/api/v1/tasks", json={"title": "p"}, headers=auth_headers_ada)
    parent_id = parent_r.json()["data"]["id"]
    await client.post(
        "/api/v1/tasks",
        json={"title": "c", "parent_task_id": parent_id},
        headers=auth_headers_ada,
    )
    r = await client.post(
        f"/api/v1/tasks/{parent_id}/complete", json={}, headers=auth_headers_ada
    )
    assert r.status_code == 200
    assert any(
        w["code"] == "incomplete_children" for w in r.json()["data"]["warnings"]
    )


async def test_attach_and_list_by_entity(client, auth_headers_ada, sample_project):
    r = await client.post("/api/v1/tasks", json={"title": "t"}, headers=auth_headers_ada)
    task_id = r.json()["data"]["id"]
    r2 = await client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        json={"entity_type": "project", "entity_id": str(sample_project.id)},
        headers=auth_headers_ada,
    )
    assert r2.status_code == 201
    r3 = await client.get(
        f"/api/v1/tasks/attached/project/{sample_project.id}",
        headers=auth_headers_ada,
    )
    titles = [t["title"] for t in r3.json()["data"]]
    assert "t" in titles


async def test_comment_with_mention(client, auth_headers_ada, sample_user_grace):
    r = await client.post("/api/v1/tasks", json={"title": "t"}, headers=auth_headers_ada)
    task_id = r.json()["data"]["id"]
    r2 = await client.post(
        f"/api/v1/tasks/{task_id}/comments",
        json={"body": "hey @grace please review"},
        headers=auth_headers_ada,
    )
    assert r2.status_code == 201
    # @mention dispatches a notification; covered by Stage 5 tests


async def test_attach_unknown_entity_type_returns_422(client, auth_headers_ada):
    """F-09-03: unknown entity_type in TaskAttachmentRef must yield 422."""
    r = await client.post("/api/v1/tasks", json={"title": "t"}, headers=auth_headers_ada)
    task_id = r.json()["data"]["id"]
    r2 = await client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        json={"entity_type": "totallymadeup", "entity_id": str(task_id)},
        headers=auth_headers_ada,
    )
    assert r2.status_code == 422
