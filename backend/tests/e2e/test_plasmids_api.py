from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Plasmid CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_plasmid(client):
    resp = await client.post("/api/v1/plasmids", json={
        "name": "p109",
        "description": "CD22 construct",
        "backbone": "pLenti",
        "resistance": "ampicillin",
        "insert_description": "CD22 scFv",
        "creator": "grace",
        "tags": ["cd22", "lentiviral"],
    })
    assert resp.status_code == 201
    plasmid = resp.json()["data"]
    assert plasmid["name"] == "p109"
    assert plasmid["backbone"] == "pLenti"
    assert plasmid["resistance"] == "ampicillin"
    assert plasmid["tags"] == ["cd22", "lentiviral"]
    assert plasmid["is_archived"] is False

    # Get by ID
    resp = await client.get(f"/api/v1/plasmids/{plasmid['id']}")
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "p109"


async def test_list_plasmids(client):
    await client.post("/api/v1/plasmids", json={
        "name": "p109", "backbone": "pLenti", "resistance": "amp", "creator": "grace",
    })
    await client.post("/api/v1/plasmids", json={
        "name": "p154", "backbone": "pAAV", "resistance": "kan", "creator": "ada",
    })

    resp = await client.get("/api/v1/plasmids")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 2


async def test_list_plasmids_filter_by_resistance(client):
    await client.post("/api/v1/plasmids", json={
        "name": "p109", "backbone": "pLenti", "resistance": "amp", "creator": "grace",
    })
    await client.post("/api/v1/plasmids", json={
        "name": "p154", "backbone": "pAAV", "resistance": "kan", "creator": "ada",
    })

    resp = await client.get("/api/v1/plasmids", params={"resistance": "kan"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["name"] == "p154"


async def test_list_plasmids_search(client):
    await client.post("/api/v1/plasmids", json={
        "name": "p109", "backbone": "pLenti", "resistance": "amp", "creator": "grace",
    })
    await client.post("/api/v1/plasmids", json={
        "name": "p154", "backbone": "pAAV", "resistance": "kan", "creator": "ada",
    })

    resp = await client.get("/api/v1/plasmids", params={"search": "p109"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["name"] == "p109"


async def test_update_plasmid(client):
    resp = await client.post("/api/v1/plasmids", json={
        "name": "p109", "backbone": "pLenti", "resistance": "amp", "creator": "grace",
    })
    plasmid_id = resp.json()["data"]["id"]

    resp = await client.patch(f"/api/v1/plasmids/{plasmid_id}", json={
        "description": "Updated description",
        "size_bp": 5000,
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["description"] == "Updated description"
    assert resp.json()["data"]["size_bp"] == 5000


async def test_archive_plasmid(client):
    resp = await client.post("/api/v1/plasmids", json={
        "name": "p109", "backbone": "pLenti", "resistance": "amp", "creator": "grace",
    })
    plasmid_id = resp.json()["data"]["id"]

    resp = await client.delete(f"/api/v1/plasmids/{plasmid_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["is_archived"] is True


async def test_get_nonexistent_plasmid_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/plasmids/{fake_id}")
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "PLASMID_NOT_FOUND"


# ---------------------------------------------------------------------------
# GenBank upload / download
# ---------------------------------------------------------------------------


async def test_upload_and_download_genbank(client):
    resp = await client.post("/api/v1/plasmids", json={
        "name": "p109", "backbone": "pLenti", "resistance": "amp", "creator": "grace",
    })
    plasmid_id = resp.json()["data"]["id"]

    genbank_content = "LOCUS p109 5000 bp DNA circular\nFEATURES\n//\n"
    resp = await client.post(
        f"/api/v1/plasmids/{plasmid_id}/genbank",
        content=genbank_content.encode("utf-8"),
    )
    assert resp.status_code == 201
    assert resp.json()["data"]["genbank_filename"] == "p109.gb"

    # Download
    resp = await client.get(f"/api/v1/plasmids/{plasmid_id}/genbank")
    assert resp.status_code == 200
    assert resp.text == genbank_content


async def test_download_genbank_no_file_returns_404(client):
    resp = await client.post("/api/v1/plasmids", json={
        "name": "p200", "backbone": "pLenti", "resistance": "amp", "creator": "grace",
    })
    plasmid_id = resp.json()["data"]["id"]

    resp = await client.get(f"/api/v1/plasmids/{plasmid_id}/genbank")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Primer CRUD (expanded)
# ---------------------------------------------------------------------------


async def test_create_primer_with_new_fields(client):
    resp = await client.post("/api/v1/primers", json={
        "name": "PRM_0001",
        "sequence": "ATCGATCG",
        "description": "Forward primer",
        "melting_temp": 65.0,
        "direction": "forward",
        "purpose": "sequencing",
    })
    assert resp.status_code == 201
    primer = resp.json()["data"]
    assert primer["name"] == "PRM_0001"
    assert primer["direction"] == "forward"
    assert primer["purpose"] == "sequencing"


async def test_create_primer_linked_to_plasmid(client):
    resp = await client.post("/api/v1/plasmids", json={
        "name": "p109", "backbone": "pLenti", "resistance": "amp", "creator": "grace",
    })
    plasmid_id = resp.json()["data"]["id"]

    resp = await client.post("/api/v1/primers", json={
        "name": "FWD_109",
        "sequence": "ATCGATCG",
        "plasmid_id": plasmid_id,
        "direction": "forward",
        "purpose": "cloning",
    })
    assert resp.status_code == 201
    assert resp.json()["data"]["plasmid_id"] == plasmid_id


async def test_list_primers_filter_by_plasmid(client):
    resp = await client.post("/api/v1/plasmids", json={
        "name": "p109", "backbone": "pLenti", "resistance": "amp", "creator": "grace",
    })
    plasmid_id = resp.json()["data"]["id"]

    await client.post("/api/v1/primers", json={
        "name": "linked", "sequence": "ATCG", "plasmid_id": plasmid_id,
    })
    await client.post("/api/v1/primers", json={
        "name": "unlinked", "sequence": "GCTA",
    })

    resp = await client.get("/api/v1/primers", params={"plasmid_id": plasmid_id})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["name"] == "linked"


async def test_get_plasmid_primers(client):
    resp = await client.post("/api/v1/plasmids", json={
        "name": "p109", "backbone": "pLenti", "resistance": "amp", "creator": "grace",
    })
    plasmid_id = resp.json()["data"]["id"]

    await client.post("/api/v1/primers", json={
        "name": "FWD", "sequence": "ATCG", "plasmid_id": plasmid_id,
    })
    await client.post("/api/v1/primers", json={
        "name": "REV", "sequence": "GCTA", "plasmid_id": plasmid_id,
    })

    resp = await client.get(f"/api/v1/plasmids/{plasmid_id}/primers")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 2


# ---------------------------------------------------------------------------
# Response envelope
# ---------------------------------------------------------------------------


async def test_plasmids_returns_envelope(client):
    resp = await client.get("/api/v1/plasmids")
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body
    assert "meta" in body
    assert "errors" in body
