#!/usr/bin/env python3
"""Import InvenTree CSV data into BenchBuddy.

Reads CSV files from data/inventree-import/ and inserts records into the
database.  The script is idempotent: re-running it will skip records that
already exist (matched by name for categories/suppliers, IPN for parts,
reference for POs, etc.).

Usage:
    cd /workspace/benchbuddy/backend
    python scripts/import_inventree.py
"""
from __future__ import annotations

import asyncio
import csv
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

# Ensure the backend src package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters.postgres.tables import (
    categories,
    parts,
    po_lines,
    purchase_orders,
    supplier_parts,
    suppliers,
)
from src.config import settings

# ---------------------------------------------------------------------------
# Resolve the CSV data directory relative to the project root
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent  # /app (backend root inside container)
DATA_DIR = PROJECT_ROOT / "data" / "inventree-import"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _read_csv(filename: str) -> list[dict[str, str]]:
    """Read a CSV file and return a list of row dicts."""
    path = DATA_DIR / filename
    if not path.exists():
        print(f"ERROR: {path} not found")
        sys.exit(1)
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _safe_decimal(value: str) -> Decimal | None:
    """Parse a decimal value, returning None for empty / invalid strings."""
    value = value.strip()
    if not value:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def _safe_int(value: str, default: int = 0) -> int:
    """Parse an integer value, returning *default* for empty / invalid strings."""
    value = value.strip()
    if not value:
        return default
    try:
        return int(float(value))  # float() handles "1.0" etc.
    except (ValueError, TypeError):
        return default


def _parse_date(value: str) -> datetime | None:
    """Parse a YYYY-MM-DD date string into a timezone-aware datetime."""
    value = value.strip()
    if not value:
        return None
    try:
        dt = datetime.strptime(value, "%Y-%m-%d")
        return dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _resolve_category(
    category_path: str,
    category_name_to_id: dict[str, UUID],
) -> UUID | None:
    """Resolve a category path like 'Chemicals/Buffers & Solutions' to an ID.

    Top-level category names may contain '/' (e.g. 'Safety/Cleaning',
    'Office/General'), so we cannot simply split on '/'.  Instead we try to
    match the longest known category name prefix and then use whatever
    follows the next '/' as the sub-category name.
    """
    path = category_path.strip()
    if not path:
        return None

    # Direct match — the path IS the category name
    if path in category_name_to_id:
        return category_name_to_id[path]

    # Try to find the sub-category: iterate through known top-level names and
    # see if the path starts with "TopLevel/" followed by a sub-category name.
    for cat_name in sorted(category_name_to_id, key=len, reverse=True):
        prefix = cat_name + "/"
        if path.startswith(prefix):
            child_name = path[len(prefix):]
            if child_name in category_name_to_id:
                return category_name_to_id[child_name]
            break

    # Last resort: try the part after the last '/'
    last_part = path.rsplit("/", 1)[-1]
    if last_part in category_name_to_id:
        return category_name_to_id[last_part]

    return None


# ---------------------------------------------------------------------------
# Import steps
# ---------------------------------------------------------------------------

async def _import_categories(conn: sa.ext.asyncio.engine.AsyncConnection) -> dict[str, UUID]:
    """Import categories.csv and return {name: UUID} lookup."""
    rows = _read_csv("categories.csv")
    name_to_id: dict[str, UUID] = {}
    created = 0
    skipped = 0

    # Load existing categories
    result = await conn.execute(sa.select(categories.c.id, categories.c.name))
    for row in result:
        name_to_id[row.name] = row.id

    # Pass 1: top-level categories (no parent)
    for row in rows:
        name = row["name"].strip()
        parent = row.get("parent", "").strip()
        if parent:
            continue  # handle in pass 2
        if name in name_to_id:
            skipped += 1
            continue
        cat_id = uuid4()
        await conn.execute(
            sa.insert(categories).values(
                id=cat_id,
                name=name,
                parent_id=None,
                description=row.get("description", "").strip(),
                created_by="import",
                updated_by="import",
            )
        )
        name_to_id[name] = cat_id
        created += 1

    # Pass 2: sub-categories (have a parent)
    for row in rows:
        name = row["name"].strip()
        parent = row.get("parent", "").strip()
        if not parent:
            continue
        if name in name_to_id:
            skipped += 1
            continue
        parent_id = name_to_id.get(parent)
        if parent_id is None:
            print(f"  WARNING: parent category '{parent}' not found for '{name}' — inserting without parent")
        cat_id = uuid4()
        await conn.execute(
            sa.insert(categories).values(
                id=cat_id,
                name=name,
                parent_id=parent_id,
                description=row.get("description", "").strip(),
                created_by="import",
                updated_by="import",
            )
        )
        name_to_id[name] = cat_id
        created += 1

    print(f"Categories: {created} created, {skipped} skipped")
    return name_to_id


async def _import_suppliers(conn: sa.ext.asyncio.engine.AsyncConnection) -> dict[str, UUID]:
    """Import suppliers.csv and return {name: UUID} lookup."""
    rows = _read_csv("suppliers.csv")
    name_to_id: dict[str, UUID] = {}
    created = 0
    skipped = 0

    # Load existing suppliers
    result = await conn.execute(sa.select(suppliers.c.id, suppliers.c.name))
    for row in result:
        name_to_id[row.name] = row.id

    for row in rows:
        name = row["name"].strip()
        if name in name_to_id:
            skipped += 1
            continue
        sup_id = uuid4()
        await conn.execute(
            sa.insert(suppliers).values(
                id=sup_id,
                name=name,
                description=row.get("description", "").strip(),
                website=row.get("website", "").strip(),
                phone=row.get("phone", "").strip(),
                address=row.get("address", "").strip(),
                is_archived=False,
                created_by="import",
                updated_by="import",
            )
        )
        name_to_id[name] = sup_id
        created += 1

    print(f"Suppliers: {created} created, {skipped} skipped")
    return name_to_id


async def _import_parts(
    conn: sa.ext.asyncio.engine.AsyncConnection,
    category_name_to_id: dict[str, UUID],
) -> dict[str, UUID]:
    """Import parts.csv and return {IPN: UUID} lookup."""
    rows = _read_csv("parts.csv")
    ipn_to_id: dict[str, UUID] = {}
    created = 0
    skipped = 0

    # Load existing parts
    result = await conn.execute(sa.select(parts.c.id, parts.c.ipn))
    for row in result:
        ipn_to_id[row.ipn] = row.id

    for row in rows:
        ipn = row["IPN"].strip()
        if ipn in ipn_to_id:
            skipped += 1
            continue
        category_id = _resolve_category(row.get("category", ""), category_name_to_id)
        part_id = uuid4()
        await conn.execute(
            sa.insert(parts).values(
                id=part_id,
                ipn=ipn,
                name=row.get("name", "").strip(),
                description=row.get("description", "").strip(),
                category_id=category_id,
                units=row.get("units", "each").strip() or "each",
                notes=row.get("notes", "").strip(),
                is_archived=False,
                created_by="import",
                updated_by="import",
            )
        )
        ipn_to_id[ipn] = part_id
        created += 1

    print(f"Parts: {created} created, {skipped} skipped")
    return ipn_to_id


async def _import_supplier_parts(
    conn: sa.ext.asyncio.engine.AsyncConnection,
    ipn_to_id: dict[str, UUID],
    supplier_name_to_id: dict[str, UUID],
) -> int:
    """Import supplier_parts.csv. Returns count of created records."""
    rows = _read_csv("supplier_parts.csv")
    created = 0
    skipped = 0

    # Load existing supplier_parts as (part_id, supplier_id) set
    result = await conn.execute(
        sa.select(supplier_parts.c.part_id, supplier_parts.c.supplier_id)
    )
    existing: set[tuple[UUID, UUID]] = {(r.part_id, r.supplier_id) for r in result}

    for row in rows:
        part_ipn = row["part"].strip()
        supplier_name = row["supplier"].strip()
        part_id = ipn_to_id.get(part_ipn)
        supplier_id = supplier_name_to_id.get(supplier_name)

        if part_id is None:
            print(f"  WARNING: part IPN '{part_ipn}' not found — skipping supplier part")
            skipped += 1
            continue
        if supplier_id is None:
            print(f"  WARNING: supplier '{supplier_name}' not found — skipping supplier part")
            skipped += 1
            continue

        if (part_id, supplier_id) in existing:
            skipped += 1
            continue

        price = _safe_decimal(row.get("price", ""))
        await conn.execute(
            sa.insert(supplier_parts).values(
                id=uuid4(),
                part_id=part_id,
                supplier_id=supplier_id,
                sku=row.get("SKU", "").strip(),
                manufacturer=row.get("manufacturer", "").strip(),
                mpn=row.get("MPN", "").strip(),
                price=price if price is not None else Decimal("0"),
                pack_size=row.get("pack_size", "each").strip() or "each",
                note=row.get("note", "").strip(),
                created_by="import",
                updated_by="import",
            )
        )
        existing.add((part_id, supplier_id))
        created += 1

    print(f"Supplier Parts: {created} created, {skipped} skipped")
    return created


async def _import_purchase_orders(
    conn: sa.ext.asyncio.engine.AsyncConnection,
    supplier_name_to_id: dict[str, UUID],
) -> dict[str, UUID]:
    """Import purchase_orders.csv and return {reference: UUID} lookup."""
    rows = _read_csv("purchase_orders.csv")
    ref_to_id: dict[str, UUID] = {}
    created = 0
    skipped = 0

    # Load existing POs
    result = await conn.execute(
        sa.select(purchase_orders.c.id, purchase_orders.c.reference)
    )
    for row in result:
        ref_to_id[row.reference] = row.id

    for row in rows:
        reference = row["reference"].strip()
        if reference in ref_to_id:
            skipped += 1
            continue
        supplier_name = row["supplier"].strip()
        supplier_id = supplier_name_to_id.get(supplier_name)
        if supplier_id is None:
            print(f"  WARNING: supplier '{supplier_name}' not found for PO '{reference}' — skipping")
            skipped += 1
            continue

        po_id = uuid4()
        await conn.execute(
            sa.insert(purchase_orders).values(
                id=po_id,
                supplier_id=supplier_id,
                reference=reference,
                order_date=_parse_date(row.get("order_date", "")),
                status=row.get("status", "pending").strip() or "pending",
                notes=row.get("notes", "").strip(),
                is_archived=False,
                created_by="import",
                updated_by="import",
            )
        )
        ref_to_id[reference] = po_id
        created += 1

    print(f"Purchase Orders: {created} created, {skipped} skipped")
    return ref_to_id


async def _import_po_lines(
    conn: sa.ext.asyncio.engine.AsyncConnection,
    ref_to_id: dict[str, UUID],
    ipn_to_id: dict[str, UUID],
) -> int:
    """Import purchase_order_lines.csv. Returns count of created records."""
    rows = _read_csv("purchase_order_lines.csv")
    created = 0
    skipped = 0

    # Load existing po_lines as (purchase_order_id, part_id, notes) set to
    # detect duplicates.  Using notes because the same part can appear on the
    # same PO more than once in theory, but the notes contain the purchasing
    # system line status which makes each row unique.
    result = await conn.execute(
        sa.select(po_lines.c.purchase_order_id, po_lines.c.part_id, po_lines.c.notes)
    )
    existing: set[tuple[UUID, UUID, str]] = {
        (r.purchase_order_id, r.part_id, r.notes or "") for r in result
    }

    for row in rows:
        order_ref = row["order_reference"].strip()
        part_ipn = row["part"].strip()
        po_id = ref_to_id.get(order_ref)
        part_id = ipn_to_id.get(part_ipn)

        if po_id is None:
            print(f"  WARNING: PO reference '{order_ref}' not found — skipping line")
            skipped += 1
            continue
        if part_id is None:
            print(f"  WARNING: part IPN '{part_ipn}' not found — skipping line")
            skipped += 1
            continue

        notes = row.get("notes", "").strip()
        if (po_id, part_id, notes) in existing:
            skipped += 1
            continue

        price = _safe_decimal(row.get("price", ""))
        await conn.execute(
            sa.insert(po_lines).values(
                id=uuid4(),
                purchase_order_id=po_id,
                part_id=part_id,
                quantity=_safe_int(row.get("quantity", ""), default=1),
                price=price if price is not None else Decimal("0"),
                received=_safe_int(row.get("received", ""), default=0),
                notes=notes,
                created_by="import",
                updated_by="import",
            )
        )
        existing.add((po_id, part_id, notes))
        created += 1

    print(f"PO Lines: {created} created, {skipped} skipped")
    return created


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main() -> None:
    print(f"Importing from: {DATA_DIR}")
    print(f"Database: {settings.database_url.split('@')[-1]}\n")

    engine = create_async_engine(settings.database_url, echo=False)

    async with engine.begin() as conn:
        category_lookup = await _import_categories(conn)
        supplier_lookup = await _import_suppliers(conn)
        ipn_lookup = await _import_parts(conn, category_lookup)
        await _import_supplier_parts(conn, ipn_lookup, supplier_lookup)
        po_lookup = await _import_purchase_orders(conn, supplier_lookup)
        await _import_po_lines(conn, po_lookup, ipn_lookup)

    await engine.dispose()
    print("\nImport complete!")


if __name__ == "__main__":
    asyncio.run(main())
