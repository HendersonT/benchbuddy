from __future__ import annotations

import json

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# File upload / download
# ---------------------------------------------------------------------------


async def test_upload_and_get_file(client, tmp_path):
    resp = await client.post(
        "/api/v1/files/upload",
        files={"file": ("gel_image.png", b"fake-png-bytes", "image/png")},
        data={"description": "Gel photo", "tags": json.dumps(["gel", "experiment"])},
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    file_id = data["id"]
    assert data["filename"] == "gel_image.png"
    # .png is not in the lab-extension override map, but mimetypes.guess_type
    # returns "image/png" — client_mime is still ignored (F-04-04 preserved).
    assert data["mime_type"] == "image/png"
    assert data["description"] == "Gel photo"
    assert data["tags"] == ["gel", "experiment"]
    assert data["file_size"] == len(b"fake-png-bytes")

    # Get metadata
    resp = await client.get(f"/api/v1/files/{file_id}")
    assert resp.status_code == 200
    assert resp.json()["data"]["filename"] == "gel_image.png"


async def test_download_file(client):
    resp = await client.post(
        "/api/v1/files/upload",
        files={"file": ("report.pdf", b"pdf-content", "application/pdf")},
    )
    file_id = resp.json()["data"]["id"]

    resp = await client.get(f"/api/v1/files/{file_id}/download")
    assert resp.status_code == 200
    assert resp.content == b"pdf-content"
    assert "report.pdf" in resp.headers.get("content-disposition", "")


async def test_upload_to_folder(client):
    # Create folder
    resp = await client.post("/api/v1/folders", json={"name": "Flow Data"})
    folder_id = resp.json()["data"]["id"]

    # Upload into folder
    resp = await client.post(
        "/api/v1/files/upload",
        files={"file": ("data.fcs", b"fcs-bytes", "application/octet-stream")},
        data={"folder_id": folder_id},
    )
    assert resp.status_code == 201
    assert resp.json()["data"]["folder_id"] == folder_id


# ---------------------------------------------------------------------------
# File listing / search
# ---------------------------------------------------------------------------


async def test_list_files(client):
    await client.post(
        "/api/v1/files/upload",
        files={"file": ("a.txt", b"a", "text/plain")},
    )
    await client.post(
        "/api/v1/files/upload",
        files={"file": ("b.txt", b"b", "text/plain")},
    )

    resp = await client.get("/api/v1/files")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) >= 2
    assert "meta" in resp.json()


async def test_list_files_search(client):
    await client.post(
        "/api/v1/files/upload",
        files={"file": ("gel_photo.png", b"x", "image/png")},
        data={"description": "Gel electrophoresis"},
    )
    await client.post(
        "/api/v1/files/upload",
        files={"file": ("notes.txt", b"y", "text/plain")},
    )

    resp = await client.get("/api/v1/files", params={"search": "gel"})
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 1


async def test_list_files_filter_by_tag(client):
    await client.post(
        "/api/v1/files/upload",
        files={"file": ("tagged.txt", b"x", "text/plain")},
        data={"tags": json.dumps(["important"])},
    )
    await client.post(
        "/api/v1/files/upload",
        files={"file": ("other.txt", b"y", "text/plain")},
        data={"tags": json.dumps(["draft"])},
    )

    resp = await client.get("/api/v1/files", params={"tag": "important"})
    data = resp.json()["data"]
    assert len(data) == 1
    assert data[0]["filename"] == "tagged.txt"


async def test_get_file_tags(client):
    await client.post(
        "/api/v1/files/upload",
        files={"file": ("a.txt", b"a", "text/plain")},
        data={"tags": json.dumps(["alpha", "beta"])},
    )
    await client.post(
        "/api/v1/files/upload",
        files={"file": ("b.txt", b"b", "text/plain")},
        data={"tags": json.dumps(["beta", "gamma"])},
    )

    resp = await client.get("/api/v1/files/tags")
    assert resp.status_code == 200
    tags = resp.json()["data"]
    assert "alpha" in tags
    assert "beta" in tags
    assert "gamma" in tags


# ---------------------------------------------------------------------------
# File update / delete / move
# ---------------------------------------------------------------------------


async def test_update_file_metadata(client):
    resp = await client.post(
        "/api/v1/files/upload",
        files={"file": ("img.png", b"x", "image/png")},
    )
    file_id = resp.json()["data"]["id"]

    resp = await client.patch(f"/api/v1/files/{file_id}", json={
        "description": "Updated description",
        "tags": ["new-tag"],
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["description"] == "Updated description"
    assert resp.json()["data"]["tags"] == ["new-tag"]


async def test_delete_file_archives(client):
    resp = await client.post(
        "/api/v1/files/upload",
        files={"file": ("old.txt", b"x", "text/plain")},
    )
    file_id = resp.json()["data"]["id"]

    resp = await client.delete(f"/api/v1/files/{file_id}")
    assert resp.status_code == 200

    resp = await client.get(f"/api/v1/files/{file_id}")
    assert resp.status_code == 404


async def test_move_file(client):
    # Create folder
    resp = await client.post("/api/v1/folders", json={"name": "Destination"})
    folder_id = resp.json()["data"]["id"]

    # Upload file at root
    resp = await client.post(
        "/api/v1/files/upload",
        files={"file": ("moveme.txt", b"x", "text/plain")},
    )
    file_id = resp.json()["data"]["id"]

    # Move to folder
    resp = await client.post(f"/api/v1/files/{file_id}/move", json={"folder_id": folder_id})
    assert resp.status_code == 200
    assert resp.json()["data"]["folder_id"] == folder_id


async def test_get_nonexistent_file_returns_404(client):
    fake_id = "00000000-0000-0000-0000-000000000099"
    resp = await client.get(f"/api/v1/files/{fake_id}")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Folder CRUD
# ---------------------------------------------------------------------------


async def test_create_and_list_folders(client):
    resp = await client.post("/api/v1/folders", json={
        "name": "Protocols",
        "description": "Lab protocols",
    })
    assert resp.status_code == 201
    assert resp.json()["data"]["name"] == "Protocols"

    resp = await client.get("/api/v1/folders")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) >= 1


async def test_create_subfolder(client):
    resp = await client.post("/api/v1/folders", json={"name": "Root"})
    root_id = resp.json()["data"]["id"]

    resp = await client.post("/api/v1/folders", json={
        "name": "Child",
        "parent_id": root_id,
    })
    assert resp.status_code == 201
    assert resp.json()["data"]["parent_id"] == root_id


async def test_get_folder_contents(client):
    # Create folder
    resp = await client.post("/api/v1/folders", json={"name": "My Folder"})
    folder_id = resp.json()["data"]["id"]

    # Create subfolder
    await client.post("/api/v1/folders", json={
        "name": "Subfolder",
        "parent_id": folder_id,
    })

    # Upload file into folder
    await client.post(
        "/api/v1/files/upload",
        files={"file": ("infile.txt", b"x", "text/plain")},
        data={"folder_id": folder_id},
    )

    resp = await client.get(f"/api/v1/folders/{folder_id}")
    assert resp.status_code == 200
    contents = resp.json()["data"]
    assert len(contents["subfolders"]) == 1
    assert len(contents["files"]) == 1
    assert contents["folder"]["name"] == "My Folder"


async def test_update_folder(client):
    resp = await client.post("/api/v1/folders", json={"name": "Old"})
    folder_id = resp.json()["data"]["id"]

    resp = await client.patch(f"/api/v1/folders/{folder_id}", json={"name": "New"})
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "New"


async def test_delete_folder(client):
    resp = await client.post("/api/v1/folders", json={"name": "Temp"})
    folder_id = resp.json()["data"]["id"]

    resp = await client.delete(f"/api/v1/folders/{folder_id}")
    assert resp.status_code == 200

    resp = await client.get(f"/api/v1/folders/{folder_id}")
    assert resp.status_code == 404


async def test_get_breadcrumbs(client):
    resp = await client.post("/api/v1/folders", json={"name": "Root"})
    root_id = resp.json()["data"]["id"]

    resp = await client.post("/api/v1/folders", json={
        "name": "Mid",
        "parent_id": root_id,
    })
    mid_id = resp.json()["data"]["id"]

    resp = await client.post("/api/v1/folders", json={
        "name": "Leaf",
        "parent_id": mid_id,
    })
    leaf_id = resp.json()["data"]["id"]

    resp = await client.get(f"/api/v1/folders/{leaf_id}/breadcrumbs")
    assert resp.status_code == 200
    breadcrumbs = resp.json()["data"]
    assert len(breadcrumbs) == 3
    assert breadcrumbs[0]["name"] == "Root"
    assert breadcrumbs[1]["name"] == "Mid"
    assert breadcrumbs[2]["name"] == "Leaf"
