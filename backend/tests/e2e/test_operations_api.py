from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Chore CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_chore(client):
    resp = await client.post("/api/v1/chores", json={
        "name": "Clean hood",
        "description": "Wipe with ethanol",
        "category": "cleaning",
        "frequency": "daily",
        "rotation": ["grace", "ada", "alan"],
    })
    assert resp.status_code == 201
    chore = resp.json()["data"]
    assert chore["name"] == "Clean hood"
    assert chore["category"] == "cleaning"
    assert chore["frequency"] == "daily"
    assert chore["rotation"] == ["grace", "ada", "alan"]
    assert chore["current_assignee_index"] == 0
    assert chore["is_active"] is True

    # Get by ID
    resp = await client.get(f"/api/v1/chores/{chore['id']}")
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "Clean hood"


async def test_list_chores(client):
    await client.post("/api/v1/chores", json={
        "name": "A", "category": "cleaning", "frequency": "daily", "rotation": [],
    })
    await client.post("/api/v1/chores", json={
        "name": "B", "category": "safety", "frequency": "weekly", "rotation": [],
    })

    resp = await client.get("/api/v1/chores")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 2


async def test_list_chores_filter_by_category(client):
    await client.post("/api/v1/chores", json={
        "name": "A", "category": "cleaning", "frequency": "daily", "rotation": [],
    })
    await client.post("/api/v1/chores", json={
        "name": "B", "category": "safety", "frequency": "weekly", "rotation": [],
    })

    resp = await client.get("/api/v1/chores", params={"category": "safety"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["name"] == "B"


async def test_update_chore(client):
    resp = await client.post("/api/v1/chores", json={
        "name": "Original", "category": "admin", "frequency": "weekly", "rotation": [],
    })
    chore_id = resp.json()["data"]["id"]

    resp = await client.patch(f"/api/v1/chores/{chore_id}", json={
        "name": "Updated",
        "description": "New description",
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "Updated"
    assert resp.json()["data"]["description"] == "New description"


async def test_get_nonexistent_chore_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/chores/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "CHORE_NOT_FOUND"


# ---------------------------------------------------------------------------
# Complete chore
# ---------------------------------------------------------------------------


async def test_complete_chore_advances_rotation(client):
    resp = await client.post("/api/v1/chores", json={
        "name": "Rotate me",
        "category": "cleaning",
        "frequency": "weekly",
        "rotation": ["grace", "ada", "alan"],
    })
    chore_id = resp.json()["data"]["id"]

    resp = await client.post(f"/api/v1/chores/{chore_id}/complete", json={
        "person": "grace",
        "notes": "Done",
    })
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["current_assignee_index"] == 1
    assert data["last_completed_by"] == "grace"
    assert data["last_completed_at"] is not None


async def test_complete_nonexistent_chore_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.post(f"/api/v1/chores/{fake_id}/complete", json={
        "person": "grace",
    })
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "CHORE_NOT_FOUND"


# ---------------------------------------------------------------------------
# Chore dashboard
# ---------------------------------------------------------------------------


async def test_chore_dashboard(client):
    # Create a chore (never completed → should be due)
    await client.post("/api/v1/chores", json={
        "name": "Due chore",
        "category": "cleaning",
        "frequency": "daily",
        "rotation": ["grace"],
    })

    resp = await client.get("/api/v1/chores/dashboard")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "due" in data
    assert "upcoming" in data
    assert len(data["due"]) >= 1


# ---------------------------------------------------------------------------
# Equipment CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_equipment(client):
    resp = await client.post("/api/v1/equipment", json={
        "name": "Centrifuge",
        "model": "5430R",
        "manufacturer": "Eppendorf",
        "serial_number": "ABC123",
    })
    assert resp.status_code == 201
    equip = resp.json()["data"]
    assert equip["name"] == "Centrifuge"
    assert equip["model"] == "5430R"
    assert equip["status"] == "operational"

    # Get by ID
    resp = await client.get(f"/api/v1/equipment/{equip['id']}")
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "Centrifuge"


async def test_list_equipment(client):
    await client.post("/api/v1/equipment", json={
        "name": "A", "model": "M1", "manufacturer": "X",
    })
    await client.post("/api/v1/equipment", json={
        "name": "B", "model": "M2", "manufacturer": "Y",
    })

    resp = await client.get("/api/v1/equipment")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 2


async def test_list_equipment_search(client):
    await client.post("/api/v1/equipment", json={
        "name": "Centrifuge", "model": "5430R", "manufacturer": "Eppendorf",
    })
    await client.post("/api/v1/equipment", json={
        "name": "PCR Machine", "model": "T100", "manufacturer": "Bio-Rad",
    })

    resp = await client.get("/api/v1/equipment", params={"search": "centrifuge"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["name"] == "Centrifuge"


async def test_update_equipment(client):
    resp = await client.post("/api/v1/equipment", json={
        "name": "Old Name", "model": "M1", "manufacturer": "X",
    })
    equip_id = resp.json()["data"]["id"]

    resp = await client.patch(f"/api/v1/equipment/{equip_id}", json={
        "name": "New Name",
        "status": "needs_maintenance",
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "New Name"
    assert resp.json()["data"]["status"] == "needs_maintenance"


async def test_get_nonexistent_equipment_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/equipment/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "EQUIPMENT_NOT_FOUND"


# ---------------------------------------------------------------------------
# Maintenance
# ---------------------------------------------------------------------------


async def test_log_and_get_maintenance(client):
    resp = await client.post("/api/v1/equipment", json={
        "name": "Flow Cytometer", "model": "LSR", "manufacturer": "BD",
    })
    equip_id = resp.json()["data"]["id"]

    resp = await client.post(f"/api/v1/equipment/{equip_id}/maintenance", json={
        "maintenance_type": "calibration",
        "description": "Annual calibration",
        "performed_by": "ada",
    })
    assert resp.status_code == 201
    log = resp.json()["data"]
    assert log["maintenance_type"] == "calibration"
    assert log["equipment_id"] == equip_id

    # Get maintenance logs
    resp = await client.get(f"/api/v1/equipment/{equip_id}/maintenance")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 1


async def test_log_maintenance_nonexistent_equipment_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.post(f"/api/v1/equipment/{fake_id}/maintenance", json={
        "maintenance_type": "preventive",
        "description": "Oil change",
        "performed_by": "ada",
    })
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "EQUIPMENT_NOT_FOUND"


# ---------------------------------------------------------------------------
# Equipment alerts
# ---------------------------------------------------------------------------


async def test_equipment_alerts(client):
    # Create equipment — no certification expiry → no alerts
    resp = await client.post("/api/v1/equipment", json={
        "name": "No alert", "model": "M1", "manufacturer": "X",
    })

    resp = await client.get("/api/v1/equipment/alerts")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 0


# ---------------------------------------------------------------------------
# Response envelope
# ---------------------------------------------------------------------------


async def test_chores_returns_envelope(client):
    resp = await client.get("/api/v1/chores")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body


async def test_equipment_returns_envelope(client):
    resp = await client.get("/api/v1/equipment")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body


# ---------------------------------------------------------------------------
# Deprecation headers (Phase 5 Deploy 2 — chore → task migration)
# ---------------------------------------------------------------------------


async def test_chore_list_carries_deprecation_header(client):
    resp = await client.get("/api/v1/chores")
    assert resp.status_code == 200
    assert resp.headers.get("Deprecation") == "true"
    assert "Sunset" in resp.headers
    assert 'rel="successor-version"' in resp.headers.get("Link", "")
    # Still returns full data alongside the deprecation header.
    assert "data" in resp.json()


async def test_chore_dashboard_carries_deprecation_header(client):
    resp = await client.get("/api/v1/chores/dashboard")
    assert resp.status_code == 200
    assert resp.headers.get("Deprecation") == "true"


async def test_chore_create_carries_deprecation_header(client):
    resp = await client.post("/api/v1/chores", json={
        "name": "Deprecated chore", "category": "cleaning",
        "frequency": "daily", "rotation": [],
    })
    assert resp.status_code == 201
    assert resp.headers.get("Deprecation") == "true"

    chore_id = resp.json()["data"]["id"]
    # Detail, update, completions, complete all carry the header too.
    detail = await client.get(f"/api/v1/chores/{chore_id}")
    assert detail.headers.get("Deprecation") == "true"

    patched = await client.patch(f"/api/v1/chores/{chore_id}", json={"name": "X"})
    assert patched.headers.get("Deprecation") == "true"

    completions = await client.get(f"/api/v1/chores/{chore_id}/completions")
    assert completions.headers.get("Deprecation") == "true"

    completed = await client.post(
        f"/api/v1/chores/{chore_id}/complete", json={"person": "grace"}
    )
    assert completed.headers.get("Deprecation") == "true"


async def test_equipment_endpoints_do_not_carry_deprecation_header(client):
    resp = await client.get("/api/v1/equipment")
    assert resp.status_code == 200
    assert "Deprecation" not in resp.headers

    resp = await client.get("/api/v1/equipment/alerts")
    assert resp.status_code == 200
    assert "Deprecation" not in resp.headers
