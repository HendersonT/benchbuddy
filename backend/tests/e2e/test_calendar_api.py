from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

pytestmark = pytest.mark.asyncio


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _create_event(client, **overrides):
    body = {
        "title": "Lab meeting",
        "start_at": _iso(_now() + timedelta(days=1)),
        "end_at": _iso(_now() + timedelta(days=1, hours=1)),
        "event_type": "meeting",
        "tags": ["weekly"],
        "owner": "ada",
        "attendees": ["grace"],
        "description": "Weekly stand-up",
    }
    body.update(overrides)
    resp = await client.post("/api/v1/calendar/events", json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


async def test_create_and_get_event(client):
    event = await _create_event(client)
    assert event["title"] == "Lab meeting"
    assert event["event_type"] == "meeting"
    assert event["tags"] == ["weekly"]
    assert event["owner"] == "ada"
    assert event["attendees"] == ["grace"]
    assert event["is_cancelled"] is False

    resp = await client.get(f"/api/v1/calendar/events/{event['id']}")
    assert resp.status_code == 200
    assert resp.json()["data"]["title"] == "Lab meeting"


async def test_create_rejects_inverted_range(client):
    now = _now()
    resp = await client.post("/api/v1/calendar/events", json={
        "title": "Bad",
        "start_at": _iso(now),
        "end_at": _iso(now - timedelta(hours=1)),
    })
    assert resp.status_code == 422
    body = resp.json()
    assert body["errors"][0]["code"] == "INVALID_CALENDAR_RANGE"


async def test_update_event(client):
    event = await _create_event(client)
    resp = await client.patch(
        f"/api/v1/calendar/events/{event['id']}",
        json={"title": "Renamed", "tags": ["off-site"]},
    )
    assert resp.status_code == 200
    body = resp.json()["data"]
    assert body["title"] == "Renamed"
    assert body["tags"] == ["off-site"]


async def test_cancel_event_hidden_by_default(client):
    event = await _create_event(client)
    await client.patch(
        f"/api/v1/calendar/events/{event['id']}",
        json={"is_cancelled": True},
    )
    now = _now()
    resp = await client.get(
        "/api/v1/calendar/events",
        params={
            "start": _iso(now),
            "end": _iso(now + timedelta(days=7)),
        },
    )
    assert resp.status_code == 200
    titles = [o["title"] for o in resp.json()["data"]]
    assert "Lab meeting" not in titles

    # Including cancelled should bring it back
    resp = await client.get(
        "/api/v1/calendar/events",
        params={
            "start": _iso(now),
            "end": _iso(now + timedelta(days=7)),
            "include_cancelled": "true",
        },
    )
    titles = [o["title"] for o in resp.json()["data"]]
    assert "Lab meeting" in titles


async def test_delete_event(client):
    event = await _create_event(client)
    resp = await client.delete(f"/api/v1/calendar/events/{event['id']}")
    assert resp.status_code == 204
    resp = await client.get(f"/api/v1/calendar/events/{event['id']}")
    assert resp.status_code == 404


async def test_list_window_and_filters(client):
    now = _now()
    in_window = await _create_event(
        client,
        title="In window",
        start_at=_iso(now + timedelta(days=1)),
        end_at=_iso(now + timedelta(days=1, hours=1)),
        event_type="meeting",
        tags=["sprint"],
    )
    await _create_event(
        client,
        title="Vacation",
        start_at=_iso(now + timedelta(days=2)),
        end_at=_iso(now + timedelta(days=5)),
        event_type="vacation",
        tags=["pto"],
        owner="grace",
        attendees=[],
    )

    # Window filter
    resp = await client.get(
        "/api/v1/calendar/events",
        params={
            "start": _iso(now),
            "end": _iso(now + timedelta(days=7)),
        },
    )
    titles = sorted(o["title"] for o in resp.json()["data"])
    assert titles == ["In window", "Vacation"]

    # Type filter
    resp = await client.get(
        "/api/v1/calendar/events",
        params={
            "start": _iso(now),
            "end": _iso(now + timedelta(days=7)),
            "types": "vacation",
        },
    )
    titles = [o["title"] for o in resp.json()["data"]]
    assert titles == ["Vacation"]

    # Tag filter
    resp = await client.get(
        "/api/v1/calendar/events",
        params={
            "start": _iso(now),
            "end": _iso(now + timedelta(days=7)),
            "tags": "pto",
        },
    )
    titles = [o["title"] for o in resp.json()["data"]]
    assert titles == ["Vacation"]

    # Owner filter — grace as owner OR attendee
    resp = await client.get(
        "/api/v1/calendar/events",
        params={
            "start": _iso(now),
            "end": _iso(now + timedelta(days=7)),
            "owners": "grace",
        },
    )
    titles = sorted(o["title"] for o in resp.json()["data"])
    assert titles == ["In window", "Vacation"]


async def test_tags_endpoint(client):
    await _create_event(client, tags=["alpha", "beta"])
    await _create_event(client, title="x", tags=["beta", "gamma"])
    resp = await client.get("/api/v1/calendar/tags")
    assert resp.status_code == 200
    assert resp.json()["data"] == ["alpha", "beta", "gamma"]


async def test_aggregation_includes_chore_due_dates(client):
    # Create a daily chore that was completed 2 days ago -> overdue, due now.
    completed = _now() - timedelta(days=2)
    resp = await client.post("/api/v1/chores", json={
        "name": "Wipe bench",
        "category": "cleaning",
        "frequency": "daily",
        "rotation": ["ada"],
    })
    assert resp.status_code == 201
    chore_id = resp.json()["data"]["id"]
    # Complete once so last_completed_at is set in the past
    await client.post(f"/api/v1/chores/{chore_id}/complete", json={"person": "ada"})

    now = _now()
    resp = await client.get(
        "/api/v1/calendar/events",
        params={
            "start": _iso(now - timedelta(days=1)),
            "end": _iso(now + timedelta(days=2)),
            "sources": "chore",
        },
    )
    occurrences = resp.json()["data"]
    chore_titles = [o["title"] for o in occurrences if o["source"] == "chore"]
    assert any("Wipe bench" in t for t in chore_titles)
