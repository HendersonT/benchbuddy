from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _create_project(client, name="CD22 Constructs", pi="ada"):
    resp = await client.post("/api/v1/projects", json={
        "name": name,
        "pi": pi,
        "description": "Research project",
        "notes": "Phase 3 test",
    })
    assert resp.status_code == 201
    return resp.json()["data"]


async def _create_milestone(client, project_id, title="Clone insert", **kwargs):
    body = {
        "title": title,
        "description": "A milestone",
        "assigned_to": "grace",
        **kwargs,
    }
    resp = await client.post(
        f"/api/v1/projects/{project_id}/milestones", json=body,
    )
    assert resp.status_code == 201
    return resp.json()["data"]


# ---------------------------------------------------------------------------
# Project CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_project(client):
    project = await _create_project(client)
    project_id = project["id"]
    assert project["name"] == "CD22 Constructs"
    assert project["pi"] == "ada"
    assert project["status"] == "active"
    assert project["is_archived"] is False

    # Get by ID — returns project + milestones
    resp = await client.get(f"/api/v1/projects/{project_id}")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["project"]["name"] == "CD22 Constructs"
    assert data["milestones"] == []


async def test_list_projects(client):
    await _create_project(client, name="Project A")
    await _create_project(client, name="Project B")

    resp = await client.get("/api/v1/projects")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert len(body["data"]) == 2


async def test_list_projects_filter_by_status(client):
    await _create_project(client, name="Active One")
    p2 = await _create_project(client, name="To Archive")
    # Archive the second project
    await client.delete(f"/api/v1/projects/{p2['id']}")

    resp = await client.get("/api/v1/projects", params={"status": "active"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["name"] == "Active One"


async def test_update_project(client):
    project = await _create_project(client)
    project_id = project["id"]

    resp = await client.patch(f"/api/v1/projects/{project_id}", json={
        "name": "Updated Name",
        "notes": "Updated notes",
        "status": "on_hold",
    })
    assert resp.status_code == 200
    updated = resp.json()["data"]
    assert updated["name"] == "Updated Name"
    assert updated["notes"] == "Updated notes"
    assert updated["status"] == "on_hold"


async def test_archive_project(client):
    project = await _create_project(client)
    project_id = project["id"]

    resp = await client.delete(f"/api/v1/projects/{project_id}")
    assert resp.status_code == 204

    # Verify it's archived — should not appear in default list
    resp = await client.get("/api/v1/projects")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 0

    # But appears with include_archived
    resp = await client.get("/api/v1/projects", params={"include_archived": "true"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["is_archived"] is True


async def test_get_nonexistent_project_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/projects/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "PROJECT_NOT_FOUND"


# ---------------------------------------------------------------------------
# Milestone CRUD
# ---------------------------------------------------------------------------


async def test_add_milestone(client):
    project = await _create_project(client)
    project_id = project["id"]

    milestone = await _create_milestone(client, project_id, title="Clone insert")
    assert milestone["title"] == "Clone insert"
    assert milestone["project_id"] == project_id
    assert milestone["status"] == "pending"
    assert milestone["assigned_to"] == "grace"


async def test_list_milestones(client):
    project = await _create_project(client)
    project_id = project["id"]

    await _create_milestone(client, project_id, title="Step 1")
    await _create_milestone(client, project_id, title="Step 2")

    resp = await client.get(f"/api/v1/projects/{project_id}/milestones")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 2


async def test_complete_milestone(client):
    project = await _create_project(client)
    project_id = project["id"]
    milestone = await _create_milestone(client, project_id, title="Finish me")
    milestone_id = milestone["id"]

    resp = await client.post(
        f"/api/v1/projects/{project_id}/milestones/{milestone_id}/complete"
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["status"] == "completed"
    assert data["completed_date"] is not None


async def test_update_milestone(client):
    project = await _create_project(client)
    project_id = project["id"]
    milestone = await _create_milestone(client, project_id, title="Original")
    milestone_id = milestone["id"]

    resp = await client.patch(
        f"/api/v1/projects/{project_id}/milestones/{milestone_id}",
        json={"title": "Updated", "status": "in_progress"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["title"] == "Updated"
    assert data["status"] == "in_progress"


async def test_delete_milestone(client):
    project = await _create_project(client)
    project_id = project["id"]
    milestone = await _create_milestone(client, project_id, title="Remove me")
    milestone_id = milestone["id"]

    resp = await client.delete(
        f"/api/v1/projects/{project_id}/milestones/{milestone_id}"
    )
    assert resp.status_code == 204

    # Verify it's gone
    resp = await client.get(f"/api/v1/projects/{project_id}/milestones")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 0


async def test_delete_nonexistent_milestone_returns_404(client):
    project = await _create_project(client)
    project_id = project["id"]
    fake_id = "00000000-0000-0000-0000-000000000099"

    resp = await client.delete(
        f"/api/v1/projects/{project_id}/milestones/{fake_id}"
    )
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "MILESTONE_NOT_FOUND"


# ---------------------------------------------------------------------------
# Gantt data
# ---------------------------------------------------------------------------


async def test_get_gantt_data(client):
    project = await _create_project(client)
    project_id = project["id"]

    m1 = await _create_milestone(
        client, project_id, title="Step 1", sort_order=1,
    )
    m2 = await _create_milestone(
        client, project_id, title="Step 2", sort_order=2,
        dependencies=[m1["id"]],
    )

    resp = await client.get(f"/api/v1/projects/{project_id}/gantt")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 2
    # Should be sorted by sort_order
    assert data[0]["title"] == "Step 1"
    assert data[1]["title"] == "Step 2"
    assert m1["id"] in data[1]["dependencies"]


async def test_get_gantt_data_nonexistent_project_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/projects/{fake_id}/gantt")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "PROJECT_NOT_FOUND"


# ---------------------------------------------------------------------------
# Project experiments (empty initially)
# ---------------------------------------------------------------------------


async def test_get_project_experiments_empty(client):
    project = await _create_project(client)
    project_id = project["id"]

    resp = await client.get(f"/api/v1/projects/{project_id}/experiments")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data == []


# ---------------------------------------------------------------------------
# Complete project
# ---------------------------------------------------------------------------


async def test_complete_project_with_no_milestones_succeeds(client):
    project = await _create_project(client, name="Empty Project")
    project_id = project["id"]

    resp = await client.post(f"/api/v1/projects/{project_id}/complete")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["status"] == "completed"
    assert data["actual_end_date"] is not None


async def test_complete_project_with_pending_milestone_returns_409(client):
    project = await _create_project(client, name="Has Pending")
    project_id = project["id"]
    milestone = await _create_milestone(client, project_id, title="Unfinished")
    milestone_id = milestone["id"]

    # Try to complete with pending milestone — should fail
    resp = await client.post(f"/api/v1/projects/{project_id}/complete")
    assert resp.status_code == 409
    body = resp.json()
    error = body["errors"][0]
    assert error["code"] == "PROJECT_HAS_PENDING_MILESTONES"
    assert milestone_id in error["pending_milestone_ids"]


async def test_complete_project_after_completing_milestones_succeeds(client):
    project = await _create_project(client, name="Ready")
    project_id = project["id"]
    milestone = await _create_milestone(client, project_id, title="Finish me")
    milestone_id = milestone["id"]

    # Complete the milestone first
    resp = await client.post(
        f"/api/v1/projects/{project_id}/milestones/{milestone_id}/complete"
    )
    assert resp.status_code == 200

    # Now complete the project — should succeed
    resp = await client.post(f"/api/v1/projects/{project_id}/complete")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["status"] == "completed"


# ---------------------------------------------------------------------------
# Response envelope
# ---------------------------------------------------------------------------


async def test_projects_returns_envelope(client):
    resp = await client.get("/api/v1/projects")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body
