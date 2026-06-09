from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from src.main import create_app

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Dashboard summary — structure and response envelope
# ---------------------------------------------------------------------------


async def test_dashboard_summary_returns_200_with_correct_structure(client):
    """GET /api/v1/dashboard/summary returns the expected envelope and fields."""
    resp = await client.get("/api/v1/dashboard/summary")
    assert resp.status_code == 200

    body = resp.json()

    # Verify ApiResponse envelope
    assert "data" in body
    assert "meta" in body
    assert "errors" in body
    assert body["errors"] == []

    # Verify DashboardSummary fields
    data = body["data"]
    assert "total_parts" in data
    assert "total_stock_items" in data
    assert "pending_po_count" in data
    assert "recent_transactions" in data
    assert "low_stock_parts" in data


async def test_dashboard_summary_counts_are_non_negative_integers(client):
    """All count fields should be non-negative integers."""
    resp = await client.get("/api/v1/dashboard/summary")
    assert resp.status_code == 200

    data = resp.json()["data"]

    assert isinstance(data["total_parts"], int)
    assert isinstance(data["total_stock_items"], int)
    assert isinstance(data["pending_po_count"], int)

    assert data["total_parts"] >= 0
    assert data["total_stock_items"] >= 0
    assert data["pending_po_count"] >= 0


async def test_dashboard_summary_lists_are_arrays(client):
    """recent_transactions and low_stock_parts should be lists."""
    resp = await client.get("/api/v1/dashboard/summary")
    assert resp.status_code == 200

    data = resp.json()["data"]

    assert isinstance(data["recent_transactions"], list)
    assert isinstance(data["low_stock_parts"], list)


# ---------------------------------------------------------------------------
# Dashboard summary — reflects data changes
# ---------------------------------------------------------------------------


async def test_dashboard_summary_reflects_created_parts(client):
    """After creating parts, total_parts should increase."""
    # Get baseline
    resp = await client.get("/api/v1/dashboard/summary")
    baseline = resp.json()["data"]["total_parts"]

    # Create a part
    await client.post("/api/v1/parts", json={
        "ipn": "DASH-0001",
        "name": "Dashboard Test Part",
    })

    # Verify count increased
    resp = await client.get("/api/v1/dashboard/summary")
    assert resp.json()["data"]["total_parts"] == baseline + 1


async def test_dashboard_summary_reflects_stock_items(client):
    """After receiving stock, total_stock_items should increase."""
    # Create a part and receive stock
    resp = await client.post("/api/v1/parts", json={
        "ipn": "DASH-0002",
        "name": "Dashboard Stock Part",
    })
    part_id = resp.json()["data"]["id"]

    # Get baseline
    resp = await client.get("/api/v1/dashboard/summary")
    baseline_stock = resp.json()["data"]["total_stock_items"]

    await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 10,
        "lot_number": "LOT-DASH-1",
    })

    # Verify stock count increased
    resp = await client.get("/api/v1/dashboard/summary")
    assert resp.json()["data"]["total_stock_items"] == baseline_stock + 1


async def test_dashboard_summary_includes_recent_transactions(client):
    """After stock operations, recent_transactions should be populated."""
    resp = await client.post("/api/v1/parts", json={
        "ipn": "DASH-0003",
        "name": "Dashboard Txn Part",
    })
    part_id = resp.json()["data"]["id"]

    await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 20,
    })

    resp = await client.get("/api/v1/dashboard/summary")
    data = resp.json()["data"]
    txns = data["recent_transactions"]

    assert len(txns) >= 1

    # Verify transaction structure
    txn = txns[0]
    assert "id" in txn
    assert "stock_item_id" in txn
    assert "transaction_type" in txn
    assert "quantity" in txn
    assert "reason" in txn
    assert "performed_by" in txn
    assert "created_at" in txn
    assert "part_name" in txn
    assert "part_ipn" in txn


async def test_dashboard_summary_includes_low_stock_parts(client):
    """A part with stock below reorder_threshold should appear in low_stock_parts."""
    # Create a part with a reorder threshold
    resp = await client.post("/api/v1/parts", json={
        "ipn": "DASH-0004",
        "name": "Low Stock Test Part",
        "reorder_threshold": 10,
    })
    part_id = resp.json()["data"]["id"]

    # Receive stock below the threshold
    await client.post(f"/api/v1/parts/{part_id}/stock/receive", json={
        "quantity": 3,
    })

    resp = await client.get("/api/v1/dashboard/summary")
    low_stock = resp.json()["data"]["low_stock_parts"]

    # Find our part in the low stock list
    matching = [p for p in low_stock if p["ipn"] == "DASH-0004"]
    assert len(matching) == 1

    part = matching[0]
    assert part["name"] == "Low Stock Test Part"
    assert part["reorder_threshold"] == 10
    assert part["current_stock"] < part["reorder_threshold"]

    # Verify low_stock_part structure
    assert "id" in part
    assert "ipn" in part
    assert "units" in part


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


async def test_dashboard_summary_requires_authentication(client):
    """A request without auth should be rejected with 401."""
    transport = ASGITransport(app=create_app())
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as unauth_client:
        resp = await unauth_client.get("/api/v1/dashboard/summary")
        assert resp.status_code == 401


async def test_dashboard_summary_rejects_bad_api_key(client):
    """A request with an invalid API key should be rejected with 401."""
    transport = ASGITransport(app=create_app())
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-API-Key": "invalid-key-12345"},
    ) as bad_client:
        resp = await bad_client.get("/api/v1/dashboard/summary")
        assert resp.status_code == 401
