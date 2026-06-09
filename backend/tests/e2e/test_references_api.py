from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Reference CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_reference(client):
    resp = await client.post("/api/v1/references", json={
        "title": "CAR-T Cell Longevity",
        "authors": "Lovelace A, Hopper G",
        "year": 2025,
        "journal": "Blood",
        "doi": "10.1182/blood-2025-12345",
        "reference_type": "paper",
        "tags": ["CAR-T", "longevity"],
    })
    assert resp.status_code == 201
    data = resp.json()["data"]
    ref_id = data["id"]
    assert data["title"] == "CAR-T Cell Longevity"
    assert data["authors"] == "Lovelace A, Hopper G"
    assert data["year"] == 2025
    assert data["tags"] == ["CAR-T", "longevity"]
    assert data["is_archived"] is False

    resp = await client.get(f"/api/v1/references/{ref_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["title"] == "CAR-T Cell Longevity"


async def test_list_references_with_search(client):
    await client.post("/api/v1/references", json={
        "title": "SynNotch Circuits",
        "authors": "Smith J",
    })
    await client.post("/api/v1/references", json={
        "title": "CRISPR Guide",
        "authors": "Garcia M",
    })

    resp = await client.get("/api/v1/references", params={"search": "SynNotch"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["title"] == "SynNotch Circuits"


async def test_list_references_filter_by_type(client):
    await client.post("/api/v1/references", json={
        "title": "Paper A",
        "reference_type": "paper",
    })
    await client.post("/api/v1/references", json={
        "title": "Grant B",
        "reference_type": "grant",
    })

    resp = await client.get("/api/v1/references", params={"reference_type": "grant"})
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["title"] == "Grant B"


async def test_list_references_filter_by_tag(client):
    await client.post("/api/v1/references", json={
        "title": "Tagged Paper",
        "tags": ["immunology", "review"],
    })
    await client.post("/api/v1/references", json={
        "title": "Untagged Paper",
        "tags": [],
    })

    resp = await client.get("/api/v1/references", params={"tag": "immunology"})
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["title"] == "Tagged Paper"


async def test_list_references_returns_envelope(client):
    resp = await client.get("/api/v1/references")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body


async def test_update_reference(client):
    resp = await client.post("/api/v1/references", json={"title": "Old Title"})
    ref_id = resp.json()["data"]["id"]

    resp = await client.patch(f"/api/v1/references/{ref_id}", json={
        "title": "New Title",
        "notes": "Updated notes",
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["title"] == "New Title"
    assert resp.json()["data"]["notes"] == "Updated notes"


async def test_delete_reference_archives(client):
    resp = await client.post("/api/v1/references", json={"title": "To Delete"})
    ref_id = resp.json()["data"]["id"]

    resp = await client.delete(f"/api/v1/references/{ref_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["archived"] is True

    # Should no longer appear in listings or direct fetch
    resp = await client.get(f"/api/v1/references/{ref_id}")
    assert resp.status_code == 404


async def test_get_nonexistent_reference_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/references/{fake_id}")
    assert resp.status_code == 404


async def test_get_reference_tags(client):
    await client.post("/api/v1/references", json={
        "title": "Paper A",
        "tags": ["x", "y"],
    })
    await client.post("/api/v1/references", json={
        "title": "Paper B",
        "tags": ["y", "z"],
    })

    resp = await client.get("/api/v1/references/tags")
    assert resp.status_code == 200
    tags = resp.json()["data"]
    assert "x" in tags
    assert "y" in tags
    assert "z" in tags


# ---------------------------------------------------------------------------
# Collection CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_collection(client):
    resp = await client.post("/api/v1/collections", json={
        "name": "CAR-T Literature",
        "description": "Key papers on CAR-T cell therapy",
    })
    assert resp.status_code == 201
    col_id = resp.json()["data"]["id"]
    assert resp.json()["data"]["name"] == "CAR-T Literature"

    resp = await client.get(f"/api/v1/collections/{col_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["collection"]["name"] == "CAR-T Literature"


async def test_list_collections(client):
    await client.post("/api/v1/collections", json={"name": "Alpha"})
    await client.post("/api/v1/collections", json={"name": "Beta"})

    resp = await client.get("/api/v1/collections")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) >= 2


async def test_update_collection(client):
    resp = await client.post("/api/v1/collections", json={"name": "Old Name"})
    col_id = resp.json()["data"]["id"]

    resp = await client.patch(f"/api/v1/collections/{col_id}", json={"name": "New Name"})
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "New Name"


async def test_delete_collection(client):
    resp = await client.post("/api/v1/collections", json={"name": "Temp"})
    col_id = resp.json()["data"]["id"]

    resp = await client.delete(f"/api/v1/collections/{col_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["archived"] is True


# ---------------------------------------------------------------------------
# Collection <-> Reference linking
# ---------------------------------------------------------------------------


async def test_add_and_remove_reference_from_collection(client):
    # Create reference
    resp = await client.post("/api/v1/references", json={"title": "Linkable Paper"})
    ref_id = resp.json()["data"]["id"]

    # Create collection
    resp = await client.post("/api/v1/collections", json={"name": "My Links"})
    col_id = resp.json()["data"]["id"]

    # Add reference to collection
    resp = await client.post(
        f"/api/v1/collections/{col_id}/references",
        params={"ref_id": ref_id},
    )
    assert resp.status_code == 201

    # Check collection detail includes the reference
    resp = await client.get(f"/api/v1/collections/{col_id}")
    assert resp.status_code == 200
    refs = resp.json()["data"]["references"]
    assert len(refs) == 1
    assert refs[0]["id"] == ref_id

    # Remove reference from collection
    resp = await client.delete(f"/api/v1/collections/{col_id}/references/{ref_id}")
    assert resp.status_code == 200

    # Verify removal
    resp = await client.get(f"/api/v1/collections/{col_id}")
    assert len(resp.json()["data"]["references"]) == 0
