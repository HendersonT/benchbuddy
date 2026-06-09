from __future__ import annotations

import json


async def test_log_task_resolves_names(client, auth_headers_agent, sample_project, sample_user_ada):
    body = {
        "title": "follow up on PEI back-order",
        "priority": 4,
        "assignees": [sample_user_ada.username],
        "attachments": [{"type": "project", "name": sample_project.name}],
    }
    r = await client.post("/api/v1/agent/log-task", json=body, headers=auth_headers_agent)
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    assert data["task"]["title"] == "follow up on PEI back-order"
    assert data["unresolved"]["attachments"] == []
    # assignees field must not appear in the response
    assert "assignees" not in data["unresolved"]


async def test_log_task_unresolved_assignee_returns_422(client, auth_headers_agent):
    body = {
        "title": "x",
        "assignees": ["does-not-exist"],
    }
    r = await client.post("/api/v1/agent/log-task", json=body, headers=auth_headers_agent)
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert detail["unresolved_assignees"] is True


async def test_log_task_unresolved_assignee_does_not_echo_names(client, auth_headers_agent):
    """Security property: submitted assignee names must never appear in the error response."""
    fake_names = ["totallyfakename99", "anotherghostuser", "xyznosuchperson"]
    body = {
        "title": "x",
        "assignees": fake_names,
    }
    r = await client.post("/api/v1/agent/log-task", json=body, headers=auth_headers_agent)
    assert r.status_code == 422
    response_text = json.dumps(r.json())
    for name in fake_names:
        assert name not in response_text, f"Name '{name}' was echoed back in response"


async def test_log_task_unresolved_attachment_still_reports(client, auth_headers_agent):
    """Unresolved attachments (not assignees) are reported in the 201 response."""
    body = {
        "title": "y",
        "assignees": [],
        "attachments": [{"type": "project", "name": "no such project"}],
    }
    r = await client.post("/api/v1/agent/log-task", json=body, headers=auth_headers_agent)
    assert r.status_code == 201
    data = r.json()["data"]
    assert len(data["unresolved"]["attachments"]) == 1
