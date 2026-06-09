from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------


async def test_create_and_list_suppliers(client):
    resp = await client.post("/api/v1/suppliers", json={
        "name": "Thermo Fisher",
        "website": "https://thermofisher.com",
    })
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["name"] == "Thermo Fisher"
    assert data["website"] == "https://thermofisher.com"
    assert data["is_archived"] is False

    resp = await client.get("/api/v1/suppliers")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) >= 1


async def test_supplier_detail(client):
    resp = await client.post("/api/v1/suppliers", json={
        "name": "BioLegend",
    })
    supplier_id = resp.json()["data"]["id"]

    resp = await client.get(f"/api/v1/suppliers/{supplier_id}")
    assert resp.status_code == 200
    body = resp.json()["data"]
    assert body["supplier"]["name"] == "BioLegend"
    # supplier_parts should be an empty list for a new supplier
    assert body["supplier_parts"] == []


async def test_get_nonexistent_supplier_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/suppliers/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "SUPPLIER_NOT_FOUND"


# ---------------------------------------------------------------------------
# Purchase Orders
# ---------------------------------------------------------------------------


async def test_list_purchase_orders_empty(client):
    resp = await client.get("/api/v1/purchase-orders")
    assert resp.status_code == 200
    assert resp.json()["data"] == []
    assert resp.json()["meta"]["has_more"] is False


async def test_get_nonexistent_purchase_order_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/purchase-orders/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "PO_NOT_FOUND"


# ---------------------------------------------------------------------------
# Price History
# ---------------------------------------------------------------------------


async def test_price_history_empty_for_new_part(client):
    resp = await client.post("/api/v1/parts", json={
        "ipn": "PUR-0001",
        "name": "Some Reagent",
    })
    part_id = resp.json()["data"]["id"]

    resp = await client.get(f"/api/v1/parts/{part_id}/price-history")
    assert resp.status_code == 200
    assert resp.json()["data"] == []
