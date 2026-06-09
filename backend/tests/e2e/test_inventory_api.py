from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from src.main import create_app

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


async def test_health_check(client):
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


# ---------------------------------------------------------------------------
# Parts CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_part(client):
    # Create
    resp = await client.post("/api/v1/parts", json={
        "ipn": "REA-0001",
        "name": "FBS",
        "description": "Fetal Bovine Serum",
    })
    assert resp.status_code == 201
    part = resp.json()["data"]
    part_id = part["id"]
    assert part["ipn"] == "REA-0001"
    assert part["name"] == "FBS"
    assert part["description"] == "Fetal Bovine Serum"
    assert part["is_archived"] is False

    # Get
    resp = await client.get(f"/api/v1/parts/{part_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "FBS"


async def test_update_part(client):
    resp = await client.post("/api/v1/parts", json={
        "ipn": "REA-0050",
        "name": "Old Name",
    })
    part_id = resp.json()["data"]["id"]

    resp = await client.patch(f"/api/v1/parts/{part_id}", json={
        "name": "New Name",
        "notes": "updated via PATCH",
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "New Name"
    assert resp.json()["data"]["notes"] == "updated via PATCH"


async def test_archive_part(client):
    resp = await client.post("/api/v1/parts", json={
        "ipn": "REA-0020",
        "name": "Old Reagent",
    })
    part_id = resp.json()["data"]["id"]

    resp = await client.delete(f"/api/v1/parts/{part_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["is_archived"] is True

    # Should not appear in default listing
    resp = await client.get("/api/v1/parts", params={"search": "Old Reagent"})
    assert len(resp.json()["data"]) == 0


async def test_list_parts_with_search(client):
    await client.post("/api/v1/parts", json={
        "ipn": "REA-0010",
        "name": "Anti-CD22 PE",
    })
    await client.post("/api/v1/parts", json={
        "ipn": "REA-0011",
        "name": "Anti-CD19 APC",
    })

    resp = await client.get("/api/v1/parts", params={"search": "CD22"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["name"] == "Anti-CD22 PE"


async def test_list_parts_returns_envelope(client):
    resp = await client.get("/api/v1/parts")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body


async def test_get_nonexistent_part_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/parts/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "PART_NOT_FOUND"


# ---------------------------------------------------------------------------
# Stock receive / deduct
# ---------------------------------------------------------------------------


async def test_receive_and_deduct_stock(client):
    # Create part
    resp = await client.post("/api/v1/parts", json={
        "ipn": "REA-0002",
        "name": "DMEM",
        "reorder_threshold": 2,
    })
    part_id = resp.json()["data"]["id"]

    # Receive stock
    resp = await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 10,
        "lot_number": "LOT456",
    })
    assert resp.status_code == 201
    stock = resp.json()["data"]
    assert stock["quantity"] == 10
    assert stock["lot_number"] == "LOT456"
    assert stock["status"] == "in_stock"

    # Deduct stock
    resp = await client.post(f"/api/v1/parts/{part_id}/stock/deduct", json={
        "quantity": 3,
        "reason": "Used in experiment",
    })
    assert resp.status_code == 200

    # Verify stock reduced
    resp = await client.get(f"/api/v1/parts/{part_id}/stock")
    assert resp.status_code == 200
    items = resp.json()["data"]
    assert len(items) == 1
    assert items[0]["quantity"] == 7.0


async def test_deduct_insufficient_stock_returns_409(client):
    resp = await client.post("/api/v1/parts", json={
        "ipn": "REA-0003",
        "name": "PEI",
    })
    part_id = resp.json()["data"]["id"]
    await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 5,
    })

    resp = await client.post(f"/api/v1/parts/{part_id}/stock/deduct", json={
        "quantity": 10,
        "reason": "Too much",
    })
    assert resp.status_code == 409
    assert resp.json()["errors"][0]["code"] == "INSUFFICIENT_STOCK"


async def test_receive_stock_for_nonexistent_part_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.post(f"/api/v1/parts/{fake_id}/stock/receive", json={
        "quantity": 5,
    })
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "PART_NOT_FOUND"


# ---------------------------------------------------------------------------
# F-08-06 — Decimal quantity / reorder_threshold over the API
# ---------------------------------------------------------------------------


async def test_part_reorder_threshold_roundtrips_fractional(client):
    resp = await client.post("/api/v1/parts", json={
        "ipn": "DEC-API-01",
        "name": "Fractional Threshold",
        "reorder_threshold": 5.5,
    })
    assert resp.status_code == 201
    part_id = resp.json()["data"]["id"]

    resp = await client.get(f"/api/v1/parts/{part_id}")
    assert resp.json()["data"]["reorder_threshold"] == 5.5


async def test_deduct_exact_decimal_no_float_artifact(client):
    """Regression: 0.3 - 0.1 - 0.1 must serialize as exactly 0.1, not 0.0999..."""
    resp = await client.post("/api/v1/parts", json={
        "ipn": "DEC-API-02",
        "name": "Fractional Stock",
    })
    part_id = resp.json()["data"]["id"]

    resp = await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 0.3,
    })
    assert resp.status_code == 201

    for _ in range(2):
        resp = await client.post(f"/api/v1/parts/{part_id}/stock/deduct", json={
            "quantity": 0.1,
            "reason": "fractional use",
        })
        assert resp.status_code == 200

    resp = await client.get(f"/api/v1/parts/{part_id}/stock")
    items = resp.json()["data"]
    assert len(items) == 1
    assert float(items[0]["quantity"]) == 0.1


async def test_deduct_more_than_available_decimal_returns_409(client):
    resp = await client.post("/api/v1/parts", json={
        "ipn": "DEC-API-03",
        "name": "Scarce Reagent",
    })
    part_id = resp.json()["data"]["id"]
    await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 0.5,
    })

    resp = await client.post(f"/api/v1/parts/{part_id}/stock/deduct", json={
        "quantity": 0.75,
        "reason": "too much",
    })
    assert resp.status_code == 409
    assert resp.json()["errors"][0]["code"] == "INSUFFICIENT_STOCK"


async def test_adjust_stock_to_fractional_quantity(client):
    resp = await client.post("/api/v1/parts", json={
        "ipn": "DEC-API-04",
        "name": "Adjustable",
    })
    part_id = resp.json()["data"]["id"]
    resp = await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 10,
    })
    stock_id = resp.json()["data"]["id"]

    resp = await client.post(f"/api/v1/stock/{stock_id}/adjust", json={
        "new_quantity": 2.5,
        "reason": "recount",
    })
    assert resp.status_code == 200
    assert float(resp.json()["data"]["quantity"]) == 2.5


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------


async def test_transaction_history(client):
    resp = await client.post("/api/v1/parts", json={
        "ipn": "REA-0030",
        "name": "Buffer",
    })
    part_id = resp.json()["data"]["id"]
    await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 10,
    })
    await client.post(f"/api/v1/parts/{part_id}/stock/deduct", json={
        "quantity": 3,
        "reason": "test",
    })

    resp = await client.get(f"/api/v1/parts/{part_id}/transactions")
    assert resp.status_code == 200
    txns = resp.json()["data"]
    assert len(txns) == 2

    # Check transaction types
    types = {t["transaction_type"] for t in txns}
    assert "received" in types
    assert "consumed" in types


# ---------------------------------------------------------------------------
# Stock item direct access
# ---------------------------------------------------------------------------


async def test_get_stock_item_directly(client):
    resp = await client.post("/api/v1/parts", json={
        "ipn": "REA-0040",
        "name": "Trypsin",
    })
    part_id = resp.json()["data"]["id"]

    resp = await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 5,
        "lot_number": "LOT-T1",
    })
    stock_id = resp.json()["data"]["id"]

    resp = await client.get(f"/api/v1/stock/{stock_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["lot_number"] == "LOT-T1"


async def test_adjust_stock(client):
    resp = await client.post("/api/v1/parts", json={
        "ipn": "REA-0041",
        "name": "PBS",
    })
    part_id = resp.json()["data"]["id"]
    resp = await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 10,
    })
    stock_id = resp.json()["data"]["id"]

    resp = await client.post(f"/api/v1/stock/{stock_id}/adjust", json={
        "new_quantity": 8,
        "reason": "Spilled some",
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["quantity"] == 8.0


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------


async def test_create_and_list_categories(client):
    resp = await client.post("/api/v1/categories", json={
        "name": "Reagents",
        "description": "Chemical reagents",
    })
    assert resp.status_code == 201
    assert resp.json()["data"]["name"] == "Reagents"

    resp = await client.get("/api/v1/categories")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) >= 1


# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------


async def test_create_and_get_location(client):
    resp = await client.post("/api/v1/locations", json={
        "name": "Room 3100",
        "location_type": "room",
        "temperature": "RT",
    })
    assert resp.status_code == 201
    loc_id = resp.json()["data"]["id"]
    assert resp.json()["data"]["name"] == "Room 3100"

    resp = await client.get(f"/api/v1/locations/{loc_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["temperature"] == "RT"


async def test_move_stock_to_location(client):
    # Create a location
    resp = await client.post("/api/v1/locations", json={
        "name": "Fridge 1",
        "location_type": "freezer",
        "temperature": "4C",
    })
    loc_id = resp.json()["data"]["id"]

    # Create part + stock
    resp = await client.post("/api/v1/parts", json={
        "ipn": "REA-0060",
        "name": "Serum",
    })
    part_id = resp.json()["data"]["id"]
    resp = await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 5,
    })
    stock_id = resp.json()["data"]["id"]

    # Move stock to the location
    resp = await client.post(f"/api/v1/stock/{stock_id}/move", json={
        "new_location_id": loc_id,
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["location_id"] == loc_id


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


async def test_unauthenticated_request_returns_401(client):
    """A request without any auth header should be rejected."""
    transport = ASGITransport(app=create_app())
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as unauth_client:
        resp = await unauth_client.get("/api/v1/parts")
        assert resp.status_code == 401


async def test_bad_api_key_returns_401(client):
    """A request with an invalid API key should be rejected."""
    transport = ASGITransport(app=create_app())
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-API-Key": "wrong-key"},
    ) as bad_client:
        resp = await bad_client.get("/api/v1/parts")
        assert resp.status_code == 401
