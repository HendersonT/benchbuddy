from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


async def test_notifications_test_endpoint_returns_409_when_in_app_disabled(
    client, auth_headers_ada
):
    """POST /api/v1/notifications/test must return 409 (not 500) when the
    admin has disabled in_app delivery for the requested type.

    Regression test for F-07-04 follow-up: after 03f7579, create_notification
    returns None when the user opted out of in_app. The route was passing
    None into the response serializer, causing AttributeError and a 500.
    """
    # Ada's existing preferences need to disable in_app for type="system"
    # before we hit the test endpoint. Set the full preferences map with
    # system.in_app=False and leave the other types alone (default-ish).
    prefs_body = {
        "preferences": {
            "order_status":         {"in_app": True,  "telegram": False, "sms": False},
            "chore_reminder":       {"in_app": True,  "telegram": False, "sms": False},
            "experiment_milestone": {"in_app": True,  "telegram": False, "sms": False},
            "low_stock":            {"in_app": True,  "telegram": False, "sms": False},
            "system":               {"in_app": False, "telegram": False, "sms": False},
            "task_assigned":        {"in_app": True,  "telegram": False, "sms": False},
            "task_due_soon":        {"in_app": True,  "telegram": False, "sms": False},
            "task_overdue":         {"in_app": True,  "telegram": False, "sms": False},
            "task_mention":         {"in_app": True,  "telegram": False, "sms": False},
        },
    }
    r = await client.patch(
        "/api/v1/notifications/preferences",
        json=prefs_body,
        headers=auth_headers_ada,
    )
    assert r.status_code == 200, r.text
    # Sanity check: the prefs landed.
    assert r.json()["data"]["preferences"]["system"]["in_app"] is False

    # Now hit the smoke-test endpoint with type="system" (the disabled type).
    r2 = await client.post(
        "/api/v1/notifications/test",
        json={
            "type": "system",
            "title": "Smoke test",
            "message": "Should be suppressed",
        },
        headers=auth_headers_ada,
    )

    # Must be 409, not 500.
    assert r2.status_code == 409, r2.text
    detail = r2.json()["detail"]
    assert "suppressed" in detail.lower()
    assert "system" in detail  # mentions the offending type
    assert "in_app" in detail


async def test_notifications_test_endpoint_succeeds_when_enabled(
    client, auth_headers_ada
):
    """Sanity counterpart: with defaults (in_app=True for system), the
    /notifications/test endpoint should return 201 with a serialized
    notification body — confirming the 409 branch is the only new path
    and the happy path still works.
    """
    r = await client.post(
        "/api/v1/notifications/test",
        json={
            "type": "system",
            "title": "Hello",
            "message": "World",
        },
        headers=auth_headers_ada,
    )
    # FastAPI's default success status for POST is 200 here (no status_code
    # override on the route), and ApiResponse wraps the body.
    assert r.status_code == 200, r.text
    body = r.json()["data"]
    assert body["title"] == "Hello"
    assert body["type"] == "system"
