from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _create_part(client, ipn="REA-0300", name="FBS", reorder_threshold=0):
    resp = await client.post("/api/v1/parts", json={
        "ipn": ipn,
        "name": name,
        "reorder_threshold": reorder_threshold,
    })
    assert resp.status_code == 201
    return resp.json()["data"]


async def _receive_stock(client, part_id, quantity=100, lot_number="LOT1"):
    resp = await client.post(
        f"/api/v1/parts/{part_id}/stock/receive",
        json={"quantity": quantity, "lot_number": lot_number},
    )
    assert resp.status_code == 201
    return resp.json()["data"]


async def _create_funding_source(client, name="R01 CA12345", total_amount=50000):
    resp = await client.post("/api/v1/funding-sources", json={
        "name": name,
        "total_amount": total_amount,
        "notes": "NIH grant",
    })
    assert resp.status_code == 201
    return resp.json()["data"]


# ---------------------------------------------------------------------------
# Spending Summary
# ---------------------------------------------------------------------------


async def test_get_spending_summary(client):
    resp = await client.get("/api/v1/spending/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert isinstance(body["data"], list)


async def test_get_spending_summary_by_month(client):
    resp = await client.get("/api/v1/spending/summary", params={"group_by": "month"})
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert isinstance(body["data"], list)


# ---------------------------------------------------------------------------
# Burn Rate
# ---------------------------------------------------------------------------


async def test_get_burn_rate_for_part(client):
    part = await _create_part(client)
    await _receive_stock(client, part["id"], quantity=100)

    resp = await client.get(f"/api/v1/spending/burn-rate/{part['id']}")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "part_id" in data
    assert "burn_rate_per_day" in data
    assert "current_stock" in data
    assert data["current_stock"] == 100
    assert data["trailing_days"] == 90


async def test_get_burn_rate_with_custom_trailing_days(client):
    part = await _create_part(client, ipn="REA-0301", name="Custom Trailing")
    await _receive_stock(client, part["id"], quantity=50)

    resp = await client.get(
        f"/api/v1/spending/burn-rate/{part['id']}",
        params={"trailing_days": 30},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["trailing_days"] == 30


# ---------------------------------------------------------------------------
# Reorder Suggestions
# ---------------------------------------------------------------------------


async def test_get_reorder_suggestions_empty(client):
    """No parts with low stock — should return empty list."""
    resp = await client.get("/api/v1/reorder-suggestions")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert isinstance(body["data"], list)


async def test_get_reorder_suggestions_with_low_stock(client):
    """Part with stock below threshold should appear in suggestions."""
    part = await _create_part(
        client, ipn="REA-0302", name="Running Low", reorder_threshold=50,
    )
    # Receive only 10 units — well below the 50 threshold
    await _receive_stock(client, part["id"], quantity=10)

    resp = await client.get("/api/v1/reorder-suggestions")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) >= 1
    # Find our part in the results
    found = [s for s in data if s["ipn"] == "REA-0302"]
    assert len(found) == 1
    assert found[0]["current_stock"] == 10
    assert found[0]["reorder_threshold"] == 50


# ---------------------------------------------------------------------------
# Funding Sources
# ---------------------------------------------------------------------------


async def test_create_and_list_funding_sources(client):
    source = await _create_funding_source(client)
    assert source["name"] == "R01 CA12345"
    assert source["total_amount"] == 50000
    assert source["status"] == "active"
    assert source["notes"] == "NIH grant"

    resp = await client.get("/api/v1/funding-sources")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) >= 1
    names = [s["name"] for s in data]
    assert "R01 CA12345" in names


async def test_list_funding_sources_filter_by_status(client):
    await _create_funding_source(client, name="Active Grant")
    # Create another one — by default active
    await _create_funding_source(client, name="Another Grant")

    resp = await client.get("/api/v1/funding-sources", params={"status": "active"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert all(s["status"] == "active" for s in data)


# ---------------------------------------------------------------------------
# Budget Allocations
# ---------------------------------------------------------------------------


async def test_create_allocation(client):
    source = await _create_funding_source(client, name="Allocation Test Grant")
    source_id = source["id"]

    resp = await client.post(
        f"/api/v1/funding-sources/{source_id}/allocations",
        json={
            "category": "reagents",
            "amount": 10000,
            "period": "FY2026",
        },
    )
    assert resp.status_code == 201
    allocation = resp.json()["data"]
    assert allocation["category"] == "reagents"
    assert allocation["amount"] == 10000
    assert allocation["period"] == "FY2026"
    assert allocation["funding_source_id"] == source_id


async def test_list_allocations(client):
    source = await _create_funding_source(client, name="Multi Allocation Grant")
    source_id = source["id"]

    await client.post(
        f"/api/v1/funding-sources/{source_id}/allocations",
        json={"category": "reagents", "amount": 5000, "period": "FY2026"},
    )
    await client.post(
        f"/api/v1/funding-sources/{source_id}/allocations",
        json={"category": "equipment", "amount": 15000, "period": "FY2026"},
    )

    resp = await client.get(f"/api/v1/funding-sources/{source_id}/allocations")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 2
    categories = {a["category"] for a in data}
    assert categories == {"reagents", "equipment"}


# ---------------------------------------------------------------------------
# Response envelope
# ---------------------------------------------------------------------------


async def test_spending_summary_returns_envelope(client):
    resp = await client.get("/api/v1/spending/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body


async def test_funding_sources_returns_envelope(client):
    resp = await client.get("/api/v1/funding-sources")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body
