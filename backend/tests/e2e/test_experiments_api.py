from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _create_part(client, ipn="REA-0100", name="PEI"):
    resp = await client.post("/api/v1/parts", json={"ipn": ipn, "name": name})
    assert resp.status_code == 201
    return resp.json()["data"]


async def _receive_stock(client, part_id, quantity=100, lot_number="LOT1"):
    resp = await client.post(
        f"/api/v1/parts/{part_id}/stock/receive",
        json={"quantity": quantity, "lot_number": lot_number},
    )
    assert resp.status_code == 201
    return resp.json()["data"]


# ---------------------------------------------------------------------------
# Experiment CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_experiment(client):
    resp = await client.post("/api/v1/experiments", json={
        "title": "PEI Transfection",
        "experimenter": "grace",
        "notes": "6-well plates",
        "tags": ["transfection", "pei"],
    })
    assert resp.status_code == 201
    exp = resp.json()["data"]
    exp_id = exp["id"]
    assert exp["title"] == "PEI Transfection"
    assert exp["experimenter"] == "grace"
    assert exp["status"] == "in_progress"
    assert exp["tags"] == ["transfection", "pei"]

    # Get by ID
    resp = await client.get(f"/api/v1/experiments/{exp_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["title"] == "PEI Transfection"


async def test_list_experiments(client):
    await client.post("/api/v1/experiments", json={
        "title": "Exp A", "experimenter": "grace",
    })
    await client.post("/api/v1/experiments", json={
        "title": "Exp B", "experimenter": "ada",
    })

    resp = await client.get("/api/v1/experiments")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert len(body["data"]) == 2


async def test_list_experiments_filter_by_experimenter(client):
    await client.post("/api/v1/experiments", json={
        "title": "Exp A", "experimenter": "grace",
    })
    await client.post("/api/v1/experiments", json={
        "title": "Exp B", "experimenter": "ada",
    })

    resp = await client.get("/api/v1/experiments", params={"experimenter": "grace"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["experimenter"] == "grace"


async def test_list_experiments_search(client):
    await client.post("/api/v1/experiments", json={
        "title": "PEI Transfection", "experimenter": "grace",
    })
    await client.post("/api/v1/experiments", json={
        "title": "Flow Cytometry", "experimenter": "ada",
    })

    resp = await client.get("/api/v1/experiments", params={"search": "transfection"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["title"] == "PEI Transfection"


async def test_update_experiment(client):
    resp = await client.post("/api/v1/experiments", json={
        "title": "Original", "experimenter": "grace",
    })
    exp_id = resp.json()["data"]["id"]

    resp = await client.patch(f"/api/v1/experiments/{exp_id}", json={
        "title": "Updated Title",
        "notes": "Updated notes",
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["title"] == "Updated Title"
    assert resp.json()["data"]["notes"] == "Updated notes"


async def test_get_nonexistent_experiment_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/experiments/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "EXPERIMENT_NOT_FOUND"


# ---------------------------------------------------------------------------
# Complete experiment
# ---------------------------------------------------------------------------


async def test_complete_experiment(client):
    resp = await client.post("/api/v1/experiments", json={
        "title": "Finish Me", "experimenter": "grace",
    })
    exp_id = resp.json()["data"]["id"]

    resp = await client.post(f"/api/v1/experiments/{exp_id}/complete")
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "completed"


async def test_complete_already_completed_returns_409(client):
    resp = await client.post("/api/v1/experiments", json={
        "title": "Done Already", "experimenter": "grace",
    })
    exp_id = resp.json()["data"]["id"]
    await client.post(f"/api/v1/experiments/{exp_id}/complete")

    resp = await client.post(f"/api/v1/experiments/{exp_id}/complete")
    assert resp.status_code == 409
    assert resp.json()["errors"][0]["code"] == "INVALID_EXPERIMENT_STATE"


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------


async def test_add_material_with_stock_deduction(client):
    part = await _create_part(client)
    stock = await _receive_stock(client, part["id"], quantity=100)

    resp = await client.post("/api/v1/experiments", json={
        "title": "Material Test", "experimenter": "grace",
    })
    exp_id = resp.json()["data"]["id"]

    resp = await client.post(f"/api/v1/experiments/{exp_id}/materials", json={
        "part_id": part["id"],
        "stock_item_id": stock["id"],
        "planned_quantity": 18,
        "actual_quantity": 18,
        "unit": "uL",
    })
    assert resp.status_code == 201
    mat = resp.json()["data"]
    assert mat["part_id"] == part["id"]
    assert mat["actual_quantity"] == 18

    # Verify stock was deducted
    resp = await client.get(f"/api/v1/parts/{part['id']}/stock")
    items = resp.json()["data"]
    assert items[0]["quantity"] == 82  # 100 - 18


async def test_add_material_to_completed_experiment_returns_409(client):
    part = await _create_part(client, ipn="REA-0200", name="OptiMEM")
    stock = await _receive_stock(client, part["id"])

    resp = await client.post("/api/v1/experiments", json={
        "title": "Completed Exp", "experimenter": "grace",
    })
    exp_id = resp.json()["data"]["id"]
    await client.post(f"/api/v1/experiments/{exp_id}/complete")

    resp = await client.post(f"/api/v1/experiments/{exp_id}/materials", json={
        "part_id": part["id"],
        "stock_item_id": stock["id"],
        "planned_quantity": 10,
        "actual_quantity": 10,
        "unit": "uL",
    })
    assert resp.status_code == 409
    assert resp.json()["errors"][0]["code"] == "INVALID_EXPERIMENT_STATE"


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------


async def test_add_and_delete_result(client):
    resp = await client.post("/api/v1/experiments", json={
        "title": "Result Test", "experimenter": "grace",
    })
    exp_id = resp.json()["data"]["id"]

    # Add result
    resp = await client.post(f"/api/v1/experiments/{exp_id}/results", json={
        "result_type": "gel_image",
        "title": "Lane 1-6",
        "description": "Expected band at 1.2 kb",
    })
    assert resp.status_code == 201
    result = resp.json()["data"]
    result_id = result["id"]
    assert result["result_type"] == "gel_image"
    assert result["title"] == "Lane 1-6"

    # Delete result
    resp = await client.delete(
        f"/api/v1/experiments/{exp_id}/results/{result_id}"
    )
    assert resp.status_code == 204


async def test_add_result_with_structured_data(client):
    resp = await client.post("/api/v1/experiments", json={
        "title": "Data Test", "experimenter": "ada",
    })
    exp_id = resp.json()["data"]["id"]

    resp = await client.post(f"/api/v1/experiments/{exp_id}/results", json={
        "result_type": "measurement",
        "title": "OD600",
        "data": {"readings": [0.4, 0.5], "unit": "AU"},
    })
    assert resp.status_code == 201
    assert resp.json()["data"]["data"] == {"readings": [0.4, 0.5], "unit": "AU"}


async def test_add_result_to_nonexistent_experiment_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.post(f"/api/v1/experiments/{fake_id}/results", json={
        "result_type": "text_note",
        "title": "Note",
    })
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "EXPERIMENT_NOT_FOUND"


# ---------------------------------------------------------------------------
# Response envelope
# ---------------------------------------------------------------------------


async def test_experiments_returns_envelope(client):
    resp = await client.get("/api/v1/experiments")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body
