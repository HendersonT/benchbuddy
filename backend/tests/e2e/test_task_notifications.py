from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


async def test_assignment_fires_notification(
    client, auth_headers_ada, sample_user_grace, notification_inbox
):
    """Assigning a user to a task creates a task_assigned in-app notification."""
    # Create a task
    r = await client.post(
        "/api/v1/tasks", json={"title": "t"}, headers=auth_headers_ada
    )
    assert r.status_code == 201, r.text
    task_id = r.json()["data"]["id"]

    # Assign Grace to the task
    r2 = await client.post(
        f"/api/v1/tasks/{task_id}/assignees",
        json={"user_id": str(sample_user_grace.id)},
        headers=auth_headers_ada,
    )
    assert r2.status_code == 201, r2.text

    # Grace should have received a task_assigned notification
    notifs = await notification_inbox(sample_user_grace.id)
    assert any(n.type == "task_assigned" for n in notifs), (
        f"Expected task_assigned notification; got types: {[n.type for n in notifs]}"
    )


async def test_mention_fires_notification(
    client, auth_headers_ada, sample_user_grace, notification_inbox
):
    """Mentioning a user in a task comment creates a task_mention notification."""
    # Create a task
    r = await client.post(
        "/api/v1/tasks", json={"title": "t"}, headers=auth_headers_ada
    )
    assert r.status_code == 201, r.text
    task_id = r.json()["data"]["id"]

    # Post a comment that mentions Grace by first name (@grace)
    r2 = await client.post(
        f"/api/v1/tasks/{task_id}/comments",
        json={"body": f"hey @{sample_user_grace.username} look at this"},
        headers=auth_headers_ada,
    )
    assert r2.status_code == 201, r2.text

    # Grace should have received a task_mention notification
    notifs = await notification_inbox(sample_user_grace.id)
    assert any(n.type == "task_mention" for n in notifs), (
        f"Expected task_mention notification; got types: {[n.type for n in notifs]}"
    )
