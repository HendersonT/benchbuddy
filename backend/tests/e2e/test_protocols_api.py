from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Create + Get
# ---------------------------------------------------------------------------


async def test_create_and_get_protocol(client):
    resp = await client.post("/api/v1/protocols", json={
        "name": "PEI Transfection",
        "category": "molecular_biology",
        "steps": [
            {"title": "Seed cells", "description": "Seed 1e6 per well", "step_order": 1},
            {"title": "Add PEI", "description": "Add 18 uL PEI", "step_order": 2},
        ],
    })
    assert resp.status_code == 201
    proto = resp.json()["data"]
    proto_id = proto["id"]
    assert proto["name"] == "PEI Transfection"
    assert proto["category"] == "molecular_biology"
    assert proto["current_version"] == 1

    # Get detail returns protocol + version + steps
    resp = await client.get(f"/api/v1/protocols/{proto_id}")
    assert resp.status_code == 200
    detail = resp.json()["data"]
    assert detail["protocol"]["name"] == "PEI Transfection"
    assert detail["version"]["version"] == 1
    assert len(detail["steps"]) == 2
    assert detail["steps"][0]["title"] == "Seed cells"
    assert detail["steps"][1]["title"] == "Add PEI"


async def test_create_protocol_without_steps(client):
    resp = await client.post("/api/v1/protocols", json={
        "name": "Empty Protocol",
        "category": "general",
    })
    assert resp.status_code == 201
    assert resp.json()["data"]["current_version"] == 1


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------


async def test_list_protocols(client):
    await client.post("/api/v1/protocols", json={
        "name": "Protocol A", "category": "general",
    })
    await client.post("/api/v1/protocols", json={
        "name": "Protocol B", "category": "assay",
    })

    resp = await client.get("/api/v1/protocols")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert len(body["data"]) == 2


async def test_list_protocols_filter_by_category(client):
    await client.post("/api/v1/protocols", json={
        "name": "PCR", "category": "molecular_biology",
    })
    await client.post("/api/v1/protocols", json={
        "name": "Flow", "category": "assay",
    })

    resp = await client.get("/api/v1/protocols", params={"category": "assay"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["name"] == "Flow"


async def test_list_protocols_search(client):
    await client.post("/api/v1/protocols", json={
        "name": "PEI Transfection", "category": "molecular_biology",
    })
    await client.post("/api/v1/protocols", json={
        "name": "Flow Cytometry", "category": "assay",
    })

    resp = await client.get("/api/v1/protocols", params={"search": "transfection"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["name"] == "PEI Transfection"


# ---------------------------------------------------------------------------
# Update (immutable versioning)
# ---------------------------------------------------------------------------


async def test_update_protocol_creates_new_version(client):
    resp = await client.post("/api/v1/protocols", json={
        "name": "Versioned Protocol",
        "category": "molecular_biology",
        "steps": [
            {"title": "Step 1", "description": "Original", "step_order": 1},
        ],
    })
    proto_id = resp.json()["data"]["id"]

    # Update → creates version 2
    resp = await client.put(f"/api/v1/protocols/{proto_id}", json={
        "changelog": "Added step 2",
        "steps": [
            {"title": "Step 1", "description": "Original", "step_order": 1},
            {"title": "Step 2", "description": "New step", "step_order": 2},
        ],
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["current_version"] == 2

    # Get returns latest version (2) with 2 steps
    resp = await client.get(f"/api/v1/protocols/{proto_id}")
    detail = resp.json()["data"]
    assert detail["version"]["version"] == 2
    assert len(detail["steps"]) == 2


async def test_old_version_still_accessible(client):
    resp = await client.post("/api/v1/protocols", json={
        "name": "History Protocol",
        "category": "general",
        "steps": [
            {"title": "V1 Step", "description": "", "step_order": 1},
        ],
    })
    proto_id = resp.json()["data"]["id"]

    # Get version 1 ID
    resp = await client.get(f"/api/v1/protocols/{proto_id}/versions")
    v1_id = resp.json()["data"][0]["id"]

    # Update to v2
    await client.put(f"/api/v1/protocols/{proto_id}", json={
        "changelog": "v2",
        "steps": [
            {"title": "V2 Step A", "description": "", "step_order": 1},
            {"title": "V2 Step B", "description": "", "step_order": 2},
        ],
    })

    # Old version 1 still accessible with original steps
    resp = await client.get(f"/api/v1/protocols/{proto_id}/versions/{v1_id}")
    assert resp.status_code == 200
    detail = resp.json()["data"]
    assert detail["version"]["version"] == 1
    assert len(detail["steps"]) == 1
    assert detail["steps"][0]["title"] == "V1 Step"


async def test_versions_list(client):
    resp = await client.post("/api/v1/protocols", json={
        "name": "Multi Version", "category": "general",
    })
    proto_id = resp.json()["data"]["id"]
    await client.put(f"/api/v1/protocols/{proto_id}", json={
        "changelog": "v2 changes", "steps": [],
    })
    await client.put(f"/api/v1/protocols/{proto_id}", json={
        "changelog": "v3 changes", "steps": [],
    })

    resp = await client.get(f"/api/v1/protocols/{proto_id}/versions")
    assert resp.status_code == 200
    versions = resp.json()["data"]
    assert len(versions) == 3
    assert versions[0]["version"] == 1
    assert versions[1]["version"] == 2
    assert versions[1]["changelog"] == "v2 changes"
    assert versions[2]["version"] == 3


# ---------------------------------------------------------------------------
# Archive (soft delete)
# ---------------------------------------------------------------------------


async def test_archive_protocol(client):
    resp = await client.post("/api/v1/protocols", json={
        "name": "To Archive", "category": "general",
    })
    proto_id = resp.json()["data"]["id"]

    resp = await client.delete(f"/api/v1/protocols/{proto_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["is_archived"] is True

    # Should not appear in default listing
    resp = await client.get("/api/v1/protocols")
    assert all(p["id"] != proto_id for p in resp.json()["data"])


# ---------------------------------------------------------------------------
# Error cases
# ---------------------------------------------------------------------------


async def test_get_nonexistent_protocol_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/protocols/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "PROTOCOL_NOT_FOUND"


async def test_update_nonexistent_protocol_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.put(f"/api/v1/protocols/{fake_id}", json={
        "changelog": "nope", "steps": [],
    })
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "PROTOCOL_NOT_FOUND"


async def test_get_nonexistent_version_returns_404(client):
    resp = await client.post("/api/v1/protocols", json={
        "name": "Test", "category": "general",
    })
    proto_id = resp.json()["data"]["id"]
    fake_vid = "00000000-0000-0000-0000-000000000099"

    resp = await client.get(f"/api/v1/protocols/{proto_id}/versions/{fake_vid}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "PROTOCOL_VERSION_NOT_FOUND"


# ---------------------------------------------------------------------------
# Steps with materials and equipment
# ---------------------------------------------------------------------------


async def test_steps_with_expected_materials_and_equipment(client):
    resp = await client.post("/api/v1/protocols", json={
        "name": "Material Protocol",
        "category": "molecular_biology",
        "steps": [
            {
                "title": "Mix",
                "description": "Mix reagents",
                "step_order": 1,
                "expected_materials": [
                    {"part_id": "00000000-0000-0000-0000-000000000001", "quantity": 10, "unit": "uL"},
                ],
                "expected_equipment": ["vortex", "pipette"],
                "duration_minutes": 5,
                "warnings": "Handle with care",
            },
        ],
    })
    assert resp.status_code == 201
    proto_id = resp.json()["data"]["id"]

    resp = await client.get(f"/api/v1/protocols/{proto_id}")
    step = resp.json()["data"]["steps"][0]
    assert step["expected_materials"][0]["quantity"] == 10
    assert step["expected_equipment"] == ["vortex", "pipette"]
    assert step["duration_minutes"] == 5
    assert step["warnings"] == "Handle with care"


# ---------------------------------------------------------------------------
# Envelope
# ---------------------------------------------------------------------------


async def test_protocols_returns_envelope(client):
    resp = await client.get("/api/v1/protocols")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body
