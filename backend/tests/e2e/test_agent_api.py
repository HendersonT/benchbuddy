from __future__ import annotations

import json

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _create_part(client, ipn, name):
    resp = await client.post("/api/v1/parts", json={"ipn": ipn, "name": name})
    assert resp.status_code == 201
    return resp.json()["data"]


async def _create_protocol(client, name, steps=None):
    resp = await client.post("/api/v1/protocols", json={
        "name": name,
        "category": "molecular_biology",
        "steps": steps or [],
    })
    assert resp.status_code == 201
    return resp.json()["data"]


# ---------------------------------------------------------------------------
# POST /api/v1/agent/log-experiment
# ---------------------------------------------------------------------------


async def test_log_experiment_resolves_parts(client):
    await _create_part(client, "REA-0100", "PEI")
    await _create_part(client, "REA-0101", "OptiMEM")

    resp = await client.post("/api/v1/agent/log-experiment", json={
        "title": "PEI Transfection",
        "experimenter": "grace",
        "materials": [
            {"part_name": "PEI", "quantity": 18, "unit": "uL"},
            {"part_name": "OptiMEM", "quantity": 600, "unit": "uL"},
        ],
        "notes": "6-well plates, 3:1 ratio",
    })
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["experiment"]["title"] == "PEI Transfection"
    assert data["experiment"]["experimenter"] == "grace"
    assert data["experiment"]["status"] == "in_progress"
    assert len(data["materials"]) == 2
    # unresolved_materials field is no longer in the success response —
    # unresolved parts always cause a 422 instead.
    assert "unresolved_materials" not in data


async def test_log_experiment_with_protocol(client):
    await _create_protocol(client, "PEI Transfection", steps=[
        {"title": "Mix DNA and PEI", "step_order": 1},
    ])

    resp = await client.post("/api/v1/agent/log-experiment", json={
        "title": "PEI test",
        "experimenter": "ada",
        "protocol_name": "PEI Transfection",
    })
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["experiment"]["protocol_version_id"] is not None


async def test_log_experiment_unresolved_materials_returns_422(client):
    resp = await client.post("/api/v1/agent/log-experiment", json={
        "title": "Missing Parts",
        "experimenter": "grace",
        "materials": [
            {"part_name": "NonexistentReagent", "quantity": 10, "unit": "mL"},
        ],
    })
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["unresolved_materials"] is True


async def test_log_experiment_unresolved_materials_does_not_echo_names(client):
    """Security property: submitted part names must never appear in the error response."""
    fake_names = ["totallyfakereagent99", "anotherghostpart", "xyznosuchchemical"]
    resp = await client.post("/api/v1/agent/log-experiment", json={
        "title": "Echo probe",
        "experimenter": "grace",
        "materials": [
            {"part_name": name, "quantity": 1, "unit": "mL"} for name in fake_names
        ],
    })
    assert resp.status_code == 422
    response_text = json.dumps(resp.json())
    for name in fake_names:
        assert name not in response_text, f"Name '{name}' was echoed back in response"


async def test_log_experiment_no_materials(client):
    resp = await client.post("/api/v1/agent/log-experiment", json={
        "title": "Simple Observation",
        "experimenter": "alan",
        "notes": "Just observing cells",
    })
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["experiment"]["title"] == "Simple Observation"
    assert len(data["materials"]) == 0


async def test_log_experiment_protocol_not_found_still_works(client):
    resp = await client.post("/api/v1/agent/log-experiment", json={
        "title": "Unknown Protocol",
        "experimenter": "grace",
        "protocol_name": "Nonexistent Protocol",
    })
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["experiment"]["protocol_version_id"] is None


async def test_log_experiment_returns_envelope(client):
    resp = await client.post("/api/v1/agent/log-experiment", json={
        "title": "Envelope test",
        "experimenter": "grace",
    })
    assert resp.status_code == 201
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body


# ---------------------------------------------------------------------------
# GET /api/v1/agent/alerts
# ---------------------------------------------------------------------------


async def test_alerts_returns_expected_structure(client):
    resp = await client.get("/api/v1/agent/alerts")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "low_stock" in data
    assert "expiring_items" in data
    assert "overdue_chores" in data
    assert "equipment_alerts" in data
    assert isinstance(data["low_stock"], list)
    assert isinstance(data["expiring_items"], list)
    assert isinstance(data["overdue_chores"], list)
    assert isinstance(data["equipment_alerts"], list)


async def test_alerts_returns_envelope(client):
    resp = await client.get("/api/v1/agent/alerts")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body


async def test_alerts_shows_low_stock(client):
    """A part below reorder threshold should appear in low_stock alerts."""
    part = await _create_part(client, "REA-0500", "Low Stock Alert")
    # Set reorder threshold
    await client.patch(f"/api/v1/parts/{part['id']}", json={
        "reorder_threshold": 50,
    })
    # Receive only 5 units — well below threshold of 50
    await client.post(
        f"/api/v1/parts/{part['id']}/stock/receive",
        json={"quantity": 5, "lot_number": "LOT-ALERT"},
    )

    resp = await client.get("/api/v1/agent/alerts")
    assert resp.status_code == 200
    low_stock = resp.json()["data"]["low_stock"]
    found = [s for s in low_stock if s["name"] == "Low Stock Alert"]
    assert len(found) == 1
    assert found[0]["current_stock"] == 5
    assert found[0]["reorder_threshold"] == 50


async def test_alerts_shows_overdue_chores(client):
    """A never-completed daily chore should appear as overdue/due."""
    await client.post("/api/v1/chores", json={
        "name": "Alert chore",
        "category": "cleaning",
        "frequency": "daily",
        "rotation": ["grace"],
    })

    resp = await client.get("/api/v1/agent/alerts")
    assert resp.status_code == 200
    overdue = resp.json()["data"]["overdue_chores"]
    assert len(overdue) >= 1
    names = [c["name"] for c in overdue]
    assert "Alert chore" in names


# ---------------------------------------------------------------------------
# GET /api/v1/agent/daily-summary
# ---------------------------------------------------------------------------


async def test_daily_summary_returns_expected_structure(client):
    resp = await client.get("/api/v1/agent/daily-summary")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "experiments_today" in data
    assert "stock_changes" in data
    assert "chores_completed" in data
    assert isinstance(data["experiments_today"], list)
    assert isinstance(data["stock_changes"], list)
    assert isinstance(data["chores_completed"], list)


async def test_daily_summary_returns_envelope(client):
    resp = await client.get("/api/v1/agent/daily-summary")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body


async def test_daily_summary_shows_todays_experiments(client):
    """An experiment created today should appear in daily summary."""
    await client.post("/api/v1/experiments", json={
        "title": "Today's Experiment",
        "experimenter": "grace",
    })

    resp = await client.get("/api/v1/agent/daily-summary")
    assert resp.status_code == 200
    experiments = resp.json()["data"]["experiments_today"]
    titles = [e["title"] for e in experiments]
    assert "Today's Experiment" in titles


async def test_daily_summary_shows_stock_changes(client):
    """Receiving stock should appear in daily summary stock changes."""
    part = await _create_part(client, "REA-0600", "Summary Part")
    await client.post(
        f"/api/v1/parts/{part['id']}/stock/receive",
        json={"quantity": 50, "lot_number": "LOT-SUMMARY"},
    )

    resp = await client.get("/api/v1/agent/daily-summary")
    assert resp.status_code == 200
    changes = resp.json()["data"]["stock_changes"]
    assert len(changes) >= 1
    # At least one transaction should be "received"
    received = [c for c in changes if c["transaction_type"] == "received"]
    assert len(received) >= 1
