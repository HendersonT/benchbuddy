"""Unit tests for the PO CSV full-export PO importer."""
from __future__ import annotations

import pytest

from src.domain.purchasing.po_csv_import import (
    PoCsvImporter,
    classify_product,
    clean_description,
    clean_manufacturer,
    clean_supplier_name,
    decode_csv_bytes,
    is_po_csv_format,
    normalize_uom,
    parse_price,
    parse_quantity,
    parse_us_date,
)
from tests.fakes.inventory import InMemoryInventoryRepository
from tests.fakes.purchasing import InMemoryPurchaseRepository


# A small sample PO CSV with three lines across two POs and two suppliers.
SAMPLE_PO_CSV = """PO #,PO Line #,PO ID,Supplier ID,Supplier Name,Supplier Number,Supplier Phone,SKU/Catalog #,Product Description,Manufacturer,Mfr Catalog #,Quantity,Unit Price,Extended Price,Qty Net Received,Amount/UOM & UOM,Product Size,CAS #,Creation Date,Line Status,Receive Status,Invoice Status,Category Level 1,Category Level 2
PO123456,1,PO-ID-1,S1,BIOLEGEND INC,12345,+1 555-555-5555,103132,Anti-human CD3 Antibody,BioLegend,103132,2,150.00,300.00,2,1/EA,100ug,,1/7/2026,Approved,Received,Invoiced,Reagents,Antibodies
PO123456,2,PO-ID-1,S1,BIOLEGEND INC,12345,+1 555-555-5555,420101,PE/Cy7 anti-mouse CD45,BioLegend,420101,1,250.00,250.00,1,EA,50ug,,1/7/2026,Approved,Received,Invoiced,Reagents,Antibodies
PO789012,1,PO-ID-2,S2,NEW ENGLAND BIOLABS INC,67890,,M0530S,Q5 High-Fidelity DNA Polymerase,New England Biolabs,M0530S,1,98.50,98.50,0,EA,100u,,2/15/2026,Approved,none,none,Lab,Enzymes
"""


# ---------------------------------------------------------------------------
# Pure-helper tests
# ---------------------------------------------------------------------------


def test_decode_csv_bytes_handles_utf8():
    assert decode_csv_bytes(b"hello,world\n1,2\n") == "hello,world\n1,2\n"


def test_decode_csv_bytes_falls_back_to_cp1252():
    # 0x99 is the trademark symbol in cp1252 — invalid UTF-8 start byte.
    assert decode_csv_bytes(b"PO #,Note\n1,Acme\x99\n").endswith("Acme™\n")


def test_is_po_csv_format_detects_po_csv_columns():
    assert is_po_csv_format(["PO #", "Supplier Name", "SKU/Catalog #"]) is True
    assert is_po_csv_format(["reference", "supplier", "order_date"]) is False
    assert is_po_csv_format([]) is False
    assert is_po_csv_format(None) is False


def test_clean_supplier_name_normalizes_known_names():
    assert clean_supplier_name("BIOLEGEND INC") == "BioLegend"
    assert clean_supplier_name("Some Random Vendor") == "Some Random Vendor"


def test_clean_manufacturer_falls_back_to_supplier_when_self_branded():
    assert clean_manufacturer("", "BioLegend") == "BioLegend"
    assert clean_manufacturer("Unknown", "BioLegend") == "BioLegend"
    # Non-self-branded supplier with empty manufacturer → empty string
    assert clean_manufacturer("", "Amazon") == ""


def test_clean_description_strips_dup():
    # Dedup of comma-split duplicates
    assert clean_description("GenClone Tubes, GenClone Tubes") == "GenClone Tubes"


def test_clean_description_strips_paren_prefix():
    assert clean_description("(91-350) GenClone Tubes") == "GenClone Tubes"


def test_parse_price_handles_commas_and_dollar():
    from decimal import Decimal
    assert parse_price("$2,963.69") == Decimal("2963.69")
    assert parse_price("") == Decimal("0")
    assert parse_price("not a number") == Decimal("0")


def test_parse_quantity_truncates_to_int():
    assert parse_quantity("1") == 1
    assert parse_quantity("1,000") == 1000
    assert parse_quantity("2.5") == 2
    assert parse_quantity("") == 0


def test_parse_us_date_handles_us_format():
    dt = parse_us_date("1/7/2026")
    assert dt is not None and dt.year == 2026 and dt.month == 1 and dt.day == 7
    assert parse_us_date("") is None
    assert parse_us_date("garbage") is None


def test_normalize_uom_known_codes():
    assert normalize_uom("EA") == "Each"
    assert normalize_uom("BX") == "Box"
    # Oddball ratios collapse to "Each"
    assert normalize_uom("0.0025/23") == "Each"


def test_classify_product_routes_antibodies_to_flow():
    row = {"Product Description": "PE/Cy7 anti-mouse CD45 antibody"}
    top, sub = classify_product(row, "BioLegend")
    assert top == "Reagents"
    assert sub == "Flow Cytometry Antibodies & Dyes"


# ---------------------------------------------------------------------------
# End-to-end importer tests against in-memory fakes
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_import_creates_suppliers_parts_and_pos():
    purchase_repo = InMemoryPurchaseRepository()
    inventory_repo = InMemoryInventoryRepository()
    importer = PoCsvImporter(purchase_repo, inventory_repo)

    result = await importer.run(SAMPLE_PO_CSV)

    assert result.rows_processed == 3
    assert result.rows_skipped == 0
    assert result.suppliers_created == 2
    assert result.purchase_orders_created == 2
    assert result.po_lines_created == 3
    assert result.parts_created == 3
    assert result.supplier_parts_created == 3
    assert result.errors == []

    # Suppliers were given clean names
    supplier_names = {s.name for s in await purchase_repo.list_suppliers()}
    assert "BioLegend" in supplier_names
    assert "New England Biolabs" in supplier_names

    # Parts got sequential IPNs starting from 0001
    ipns = sorted(p.ipn for p in inventory_repo.parts.values())
    assert ipns == ["REA-0001", "REA-0002", "REA-0003"]


@pytest.mark.asyncio
async def test_reimport_is_idempotent_on_po_number():
    purchase_repo = InMemoryPurchaseRepository()
    inventory_repo = InMemoryInventoryRepository()
    importer = PoCsvImporter(purchase_repo, inventory_repo)

    first = await importer.run(SAMPLE_PO_CSV)
    second = await importer.run(SAMPLE_PO_CSV)

    # Second run: every PO already exists, nothing new gets created.
    assert second.purchase_orders_created == 0
    assert second.purchase_orders_skipped == 2
    assert second.po_lines_created == 0
    assert second.parts_created == 0
    assert second.suppliers_created == 0

    # No duplication of POs or lines
    assert len(purchase_repo.purchase_orders) == first.purchase_orders_created
    assert len(purchase_repo.po_lines) == first.po_lines_created


@pytest.mark.asyncio
async def test_ipn_counters_continue_from_existing_parts():
    from src.domain.inventory.entities import Part

    purchase_repo = InMemoryPurchaseRepository()
    inventory_repo = InMemoryInventoryRepository()

    # Pre-populate so REA prefix is at 0050
    await inventory_repo.create_part(
        Part(ipn="REA-0050", name="Existing Reagent")
    )

    importer = PoCsvImporter(purchase_repo, inventory_repo)
    await importer.run(SAMPLE_PO_CSV)

    new_ipns = sorted(
        p.ipn for p in inventory_repo.parts.values() if p.ipn != "REA-0050"
    )
    assert new_ipns == ["REA-0051", "REA-0052", "REA-0053"]


@pytest.mark.asyncio
async def test_synthetic_sku_assigned_when_missing():
    csv = (
        "PO #,PO Line #,Supplier Name,SKU/Catalog #,Product Description,Quantity,Unit Price,Creation Date,Line Status\n"
        "POABC,1,AMAZON.COM,,Random office supply,1,12.34,3/1/2026,Approved\n"
    )
    purchase_repo = InMemoryPurchaseRepository()
    inventory_repo = InMemoryInventoryRepository()
    importer = PoCsvImporter(purchase_repo, inventory_repo)

    result = await importer.run(csv)
    assert result.po_lines_created == 1
    sp = next(iter(purchase_repo.supplier_parts.values()))
    assert sp.sku == "NOSKU-POABC-L1"


@pytest.mark.asyncio
async def test_row_with_no_po_number_is_skipped():
    csv = (
        "PO #,PO Line #,Supplier Name,SKU/Catalog #,Product Description,Quantity,Unit Price,Creation Date,Line Status\n"
        ",1,AMAZON.COM,SKU1,Item,1,1.00,3/1/2026,Approved\n"
        "POXYZ,1,AMAZON.COM,SKU2,Item,1,2.00,3/1/2026,Approved\n"
    )
    purchase_repo = InMemoryPurchaseRepository()
    inventory_repo = InMemoryInventoryRepository()
    importer = PoCsvImporter(purchase_repo, inventory_repo)

    result = await importer.run(csv)
    assert result.rows_skipped == 1
    assert result.po_lines_created == 1
