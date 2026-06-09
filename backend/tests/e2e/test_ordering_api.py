from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


async def _create_supplier(client, name="Test Supplier"):
    resp = await client.post("/api/v1/suppliers", json={"name": name})
    assert resp.status_code == 201
    return resp.json()["data"]


async def _create_part(client, ipn="ORD-0001", name="PEI"):
    resp = await client.post("/api/v1/parts", json={"ipn": ipn, "name": name})
    assert resp.status_code == 201
    return resp.json()["data"]


async def test_create_order_request(client):
    resp = await client.post(
        "/api/v1/ordering/requests",
        json={
            "description": "Need more PEI reagent",
            "quantity": 5,
            "justification": "Running low",
            "urgency": "routine",
        },
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["description"] == "Need more PEI reagent"
    assert data["quantity"] == 5
    assert data["status"] == "submitted"
    assert data["urgency"] == "routine"


async def test_create_request_with_part_id(client):
    part = await _create_part(client, ipn="ORD-0002", name="OptiMEM")

    resp = await client.post(
        "/api/v1/ordering/requests",
        json={
            "description": "OptiMEM reorder",
            "quantity": 10,
            "part_id": part["id"],
        },
    )
    assert resp.status_code == 201
    assert resp.json()["data"]["part_id"] == part["id"]


async def test_list_order_requests(client):
    await client.post(
        "/api/v1/ordering/requests",
        json={"description": "Request A", "quantity": 1},
    )
    await client.post(
        "/api/v1/ordering/requests",
        json={"description": "Request B", "quantity": 2},
    )

    resp = await client.get("/api/v1/ordering/requests")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) >= 2


async def test_get_order_request(client):
    create_resp = await client.post(
        "/api/v1/ordering/requests",
        json={"description": "Get test", "quantity": 1},
    )
    request_id = create_resp.json()["data"]["id"]

    resp = await client.get(f"/api/v1/ordering/requests/{request_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["description"] == "Get test"


async def test_get_nonexistent_request_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/ordering/requests/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "ORDER_REQUEST_NOT_FOUND"


async def test_update_request_status(client):
    create_resp = await client.post(
        "/api/v1/ordering/requests",
        json={"description": "Status test", "quantity": 1},
    )
    request_id = create_resp.json()["data"]["id"]

    # submitted (default) → ordered
    resp = await client.patch(
        f"/api/v1/ordering/requests/{request_id}",
        json={"status": "ordered"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "ordered"

    # ordered → received
    resp = await client.patch(
        f"/api/v1/ordering/requests/{request_id}",
        json={"status": "received"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "received"


async def test_cancel_and_defer_transitions(client):
    cancel_create = await client.post(
        "/api/v1/ordering/requests",
        json={"description": "To cancel", "quantity": 1},
    )
    cancel_id = cancel_create.json()["data"]["id"]
    resp = await client.patch(
        f"/api/v1/ordering/requests/{cancel_id}",
        json={"status": "cancelled"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "cancelled"

    defer_create = await client.post(
        "/api/v1/ordering/requests",
        json={"description": "To defer", "quantity": 1},
    )
    defer_id = defer_create.json()["data"]["id"]
    resp = await client.patch(
        f"/api/v1/ordering/requests/{defer_id}",
        json={"status": "deferred"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "deferred"

    # Deferred can come back to submitted
    resp = await client.patch(
        f"/api/v1/ordering/requests/{defer_id}",
        json={"status": "submitted"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "submitted"


async def test_invalid_status_transition_returns_409(client):
    create_resp = await client.post(
        "/api/v1/ordering/requests",
        json={"description": "Invalid transition", "quantity": 1},
    )
    request_id = create_resp.json()["data"]["id"]

    # submitted → received is not allowed (must go through ordered)
    resp = await client.patch(
        f"/api/v1/ordering/requests/{request_id}",
        json={"status": "received"},
    )
    assert resp.status_code == 409
    assert resp.json()["errors"][0]["code"] == "INVALID_ORDER_STATUS_TRANSITION"


async def test_add_comment(client):
    create_resp = await client.post(
        "/api/v1/ordering/requests",
        json={"description": "Comment test", "quantity": 1},
    )
    request_id = create_resp.json()["data"]["id"]

    resp = await client.post(
        f"/api/v1/ordering/requests/{request_id}/comments",
        json={"comment": "Looks good, approved"},
    )
    assert resp.status_code == 201
    assert resp.json()["data"]["comment"] == "Looks good, approved"


async def test_get_comments(client):
    create_resp = await client.post(
        "/api/v1/ordering/requests",
        json={"description": "Comments list test", "quantity": 1},
    )
    request_id = create_resp.json()["data"]["id"]

    await client.post(
        f"/api/v1/ordering/requests/{request_id}/comments",
        json={"comment": "First comment"},
    )
    await client.post(
        f"/api/v1/ordering/requests/{request_id}/comments",
        json={"comment": "Second comment"},
    )

    resp = await client.get(f"/api/v1/ordering/requests/{request_id}/comments")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 2


async def test_convert_to_po(client):
    supplier = await _create_supplier(client, name="Convert PO Supplier")
    part = await _create_part(client, ipn="ORD-0010", name="Convert PO Part")

    create_resp = await client.post(
        "/api/v1/ordering/requests",
        json={
            "description": "Convert test",
            "quantity": 5,
            "justification": "Need for experiment",
        },
    )
    request_id = create_resp.json()["data"]["id"]
    # New request defaults to submitted — convert directly, no approval step.

    resp = await client.post(
        f"/api/v1/ordering/requests/{request_id}/convert-to-po",
        json={"supplier_id": supplier["id"], "part_id": part["id"]},
    )
    assert resp.status_code == 201
    po = resp.json()["data"]
    assert po["reference"].startswith("BB-PO-")
    assert po["supplier_id"] == supplier["id"]

    req_resp = await client.get(f"/api/v1/ordering/requests/{request_id}")
    assert req_resp.json()["data"]["status"] == "ordered"
    assert req_resp.json()["data"]["purchase_order_id"] == po["id"]
