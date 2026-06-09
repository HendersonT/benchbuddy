from __future__ import annotations

from uuid import uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.tables import parts, supplier_parts, suppliers
from src.config import settings

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _seed_part_with_sku(sku: str) -> str:
    """Seed a part + supplier + supplier_part row with the given SKU.

    Returns the part_id (string UUID) so tests can assert resolve maps
    a scanned SKU back to the expected part.
    """
    engine = create_async_engine(settings.database_url)
    part_id = uuid4()
    supplier_id = uuid4()
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(parts).values(
                id=part_id,
                ipn=f"TST-{uuid4().hex[:6]}",
                name="Test Reagent",
            )
        )
        await conn.execute(
            sa.insert(suppliers).values(
                id=supplier_id,
                name="Test Supplier",
            )
        )
        await conn.execute(
            sa.insert(supplier_parts).values(
                id=uuid4(),
                part_id=part_id,
                supplier_id=supplier_id,
                sku=sku,
            )
        )
    await engine.dispose()
    return str(part_id)


# ---------------------------------------------------------------------------
# /resolve — BenchBuddy QR format
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("entity_type", ["stock", "part", "equipment", "location"])
async def test_resolve_recognises_all_valid_entity_types(client, entity_type):
    entity_id = str(uuid4())
    resp = await client.post(
        "/api/v1/barcode/resolve",
        json={"data": f"BB:{entity_type}:{entity_id}"},
    )
    assert resp.status_code == 200
    body = resp.json()["data"]
    assert body["type"] == entity_type
    assert body["id"] == entity_id


async def test_resolve_strips_surrounding_whitespace(client):
    entity_id = str(uuid4())
    resp = await client.post(
        "/api/v1/barcode/resolve",
        json={"data": f"  BB:part:{entity_id}  "},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["id"] == entity_id


async def test_resolve_rejects_unknown_entity_type(client):
    # The format is BB:<type>:<uuid> but "supplier" is not in VALID_TYPES,
    # so resolve() falls through and the SKU fallback also misses.
    resp = await client.post(
        "/api/v1/barcode/resolve",
        json={"data": f"BB:supplier:{uuid4()}"},
    )
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "BARCODE_NOT_FOUND"


async def test_resolve_rejects_non_uuid_id(client):
    resp = await client.post(
        "/api/v1/barcode/resolve",
        json={"data": "BB:part:not-a-uuid"},
    )
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "BARCODE_NOT_FOUND"


async def test_resolve_rejects_malformed_data(client):
    resp = await client.post(
        "/api/v1/barcode/resolve",
        json={"data": "totally garbage scan"},
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# /resolve — SKU fallback (commercial UPC/EAN)
# ---------------------------------------------------------------------------


async def test_resolve_falls_back_to_supplier_part_sku(client):
    sku = "12345678901234"  # commercial barcode shape
    part_id = await _seed_part_with_sku(sku)

    resp = await client.post("/api/v1/barcode/resolve", json={"data": sku})
    assert resp.status_code == 200
    body = resp.json()["data"]
    assert body["type"] == "part"
    assert body["id"] == part_id


async def test_resolve_returns_404_when_sku_unknown(client):
    resp = await client.post(
        "/api/v1/barcode/resolve",
        json={"data": "no-such-sku-anywhere"},
    )
    assert resp.status_code == 404
    assert resp.json()["errors"][0]["code"] == "BARCODE_NOT_FOUND"


# ---------------------------------------------------------------------------
# /generate/{type}/{id} — QR PNG
# ---------------------------------------------------------------------------


async def test_generate_returns_png_bytes(client):
    entity_id = uuid4()
    resp = await client.get(f"/api/v1/barcode/generate/part/{entity_id}")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    # PNG magic number
    assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert f"part_{entity_id}.png" in resp.headers.get("content-disposition", "")


async def test_generate_rejects_invalid_entity_type(client):
    resp = await client.get(f"/api/v1/barcode/generate/widget/{uuid4()}")
    assert resp.status_code == 400
    assert resp.json()["errors"][0]["code"] == "INVALID_ENTITY_TYPE"


async def test_generate_round_trips_through_resolve(client):
    """The QR we generate is encoded as ``BB:<type>:<uuid>``, so resolving
    that exact string must return the same type+id we asked for."""
    entity_id = str(uuid4())
    # Generate (we don't decode the PNG — we know the encoded data shape)
    resp = await client.get(f"/api/v1/barcode/generate/equipment/{entity_id}")
    assert resp.status_code == 200

    # Resolve the same payload the QR encodes
    resp = await client.post(
        "/api/v1/barcode/resolve",
        json={"data": f"BB:equipment:{entity_id}"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"] == {"type": "equipment", "id": entity_id}


# ---------------------------------------------------------------------------
# /labels — printable PDF sheet
# ---------------------------------------------------------------------------


async def test_labels_returns_pdf_bytes(client):
    body = {
        "items": [
            {"id": str(uuid4()), "name": "FBS", "details": "CHM-0001"},
            {"id": str(uuid4()), "name": "OptiMEM", "details": "REA-0042"},
            {"id": str(uuid4()), "name": "PEI", "details": "REA-0212"},
        ],
    }
    resp = await client.post("/api/v1/barcode/labels", json=body)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    # PDF magic number
    assert resp.content[:5] == b"%PDF-"
    assert "labels.pdf" in resp.headers.get("content-disposition", "")


async def test_labels_handles_more_items_than_one_page(client):
    # 3 cols × ~5 rows per page → request 20 to force pagination
    body = {
        "items": [
            {"id": str(uuid4()), "name": f"Item {i}", "details": f"detail {i}"}
            for i in range(20)
        ],
    }
    resp = await client.post("/api/v1/barcode/labels", json=body)
    assert resp.status_code == 200
    assert resp.content[:5] == b"%PDF-"


async def test_labels_handles_empty_item_list(client):
    resp = await client.post("/api/v1/barcode/labels", json={"items": []})
    assert resp.status_code == 200
    # An empty PDF is still a valid PDF; just verify the magic number.
    assert resp.content[:5] == b"%PDF-"


# ---------------------------------------------------------------------------
# Auth — barcode routes require an API key (or JWT)
# ---------------------------------------------------------------------------


async def test_resolve_requires_authentication(client):
    # Drop the agent API key header for this single request
    resp = await client.post(
        "/api/v1/barcode/resolve",
        json={"data": "BB:part:" + str(uuid4())},
        headers={"X-API-Key": ""},
    )
    assert resp.status_code in (401, 403)
