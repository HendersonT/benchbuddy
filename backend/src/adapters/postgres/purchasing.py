from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    parts,
    po_lines,
    purchase_orders,
    supplier_parts,
    suppliers,
)
from src.domain.purchasing.entities import (
    POLine,
    PurchaseOrder,
    Supplier,
    SupplierPart,
)
from src.domain.purchasing.ports import PurchaseRepository


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _encode_cursor(row_id: UUID, sort_date: datetime | None = None) -> str:
    payload: dict[str, str] = {"id": str(row_id)}
    if sort_date is not None:
        payload["sd"] = sort_date.isoformat()
    return base64.b64encode(json.dumps(payload).encode()).decode()


def _decode_cursor(cursor: str) -> tuple[str, datetime | None]:
    data = json.loads(base64.b64decode(cursor))
    sd = data.get("sd")
    sort_date = datetime.fromisoformat(sd) if sd else None
    return data["id"], sort_date


# ---------------------------------------------------------------------------
# PostgresPurchaseRepository
# ---------------------------------------------------------------------------


class PostgresPurchaseRepository(PurchaseRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    # -- row → entity helpers ------------------------------------------------

    @staticmethod
    def _row_to_supplier(row) -> Supplier:
        return Supplier(
            id=row.id,
            name=row.name,
            description=row.description or "",
            website=row.website or "",
            phone=row.phone or "",
            address=row.address or "",
            is_archived=row.is_archived,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_supplier_part(row) -> SupplierPart:
        return SupplierPart(
            id=row.id,
            part_id=row.part_id,
            supplier_id=row.supplier_id,
            sku=row.sku or "",
            manufacturer=row.manufacturer or "",
            mpn=row.mpn or "",
            price=Decimal(str(row.price)) if row.price is not None else Decimal("0"),
            pack_size=row.pack_size or "each",
            note=row.note or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_purchase_order(row) -> PurchaseOrder:
        return PurchaseOrder(
            id=row.id,
            supplier_id=row.supplier_id,
            reference=row.reference,
            order_date=row.order_date,
            status=row.status or "pending",
            notes=row.notes or "",
            is_archived=row.is_archived,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_po_line(row) -> POLine:
        return POLine(
            id=row.id,
            purchase_order_id=row.purchase_order_id,
            part_id=row.part_id,
            quantity=row.quantity,
            price=Decimal(str(row.price)) if row.price is not None else Decimal("0"),
            received=row.received,
            notes=row.notes or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    # ── Suppliers ──────────────────────────────────────────────────────────

    async def get_supplier(self, supplier_id: UUID) -> Supplier | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(suppliers).where(suppliers.c.id == supplier_id)
            )
            row = result.first()
            return self._row_to_supplier(row) if row else None

    async def get_supplier_by_name(self, name: str) -> Supplier | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(suppliers).where(suppliers.c.name == name)
            )
            row = result.first()
            return self._row_to_supplier(row) if row else None

    async def list_suppliers(
        self, include_archived: bool = False
    ) -> list[Supplier]:
        query = sa.select(suppliers)
        if not include_archived:
            query = query.where(suppliers.c.is_archived == False)  # noqa: E712
        query = query.order_by(suppliers.c.name)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_supplier(r) for r in result.fetchall()]

    async def create_supplier(self, supplier: Supplier) -> Supplier:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(suppliers).values(
                    id=supplier.id,
                    name=supplier.name,
                    description=supplier.description,
                    website=supplier.website,
                    phone=supplier.phone,
                    address=supplier.address,
                    is_archived=supplier.is_archived,
                    created_at=now,
                    updated_at=now,
                    created_by=supplier.created_by,
                    updated_by=supplier.updated_by,
                )
            )
        supplier.created_at = now
        supplier.updated_at = now
        return supplier

    async def update_supplier(self, supplier: Supplier) -> Supplier:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(suppliers)
                .where(suppliers.c.id == supplier.id)
                .values(
                    name=supplier.name,
                    description=supplier.description,
                    website=supplier.website,
                    phone=supplier.phone,
                    address=supplier.address,
                    is_archived=supplier.is_archived,
                    updated_at=now,
                    updated_by=supplier.updated_by,
                )
            )
        supplier.updated_at = now
        return supplier

    # ── Supplier Parts ─────────────────────────────────────────────────────

    async def get_supplier_parts(
        self, supplier_id: UUID
    ) -> list[SupplierPart]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(supplier_parts).where(
                    supplier_parts.c.supplier_id == supplier_id
                )
            )
            return [self._row_to_supplier_part(r) for r in result.fetchall()]

    async def get_supplier_parts_for_part(
        self, part_id: UUID
    ) -> list[SupplierPart]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(supplier_parts).where(
                    supplier_parts.c.part_id == part_id
                )
            )
            return [self._row_to_supplier_part(r) for r in result.fetchall()]

    async def create_supplier_part(
        self, supplier_part: SupplierPart
    ) -> SupplierPart:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(supplier_parts).values(
                    id=supplier_part.id,
                    part_id=supplier_part.part_id,
                    supplier_id=supplier_part.supplier_id,
                    sku=supplier_part.sku,
                    manufacturer=supplier_part.manufacturer,
                    mpn=supplier_part.mpn,
                    price=supplier_part.price,
                    pack_size=supplier_part.pack_size,
                    note=supplier_part.note,
                    created_at=now,
                    updated_at=now,
                    created_by=supplier_part.created_by,
                    updated_by=supplier_part.updated_by,
                )
            )
        supplier_part.created_at = now
        supplier_part.updated_at = now
        return supplier_part

    # ── Purchase Orders ────────────────────────────────────────────────────

    async def get_purchase_order(
        self, po_id: UUID
    ) -> PurchaseOrder | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(purchase_orders).where(
                    purchase_orders.c.id == po_id
                )
            )
            row = result.first()
            return self._row_to_purchase_order(row) if row else None

    async def get_purchase_order_by_reference(
        self, reference: str
    ) -> PurchaseOrder | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(purchase_orders).where(
                    purchase_orders.c.reference == reference
                )
            )
            row = result.first()
            return self._row_to_purchase_order(row) if row else None

    async def list_purchase_orders(
        self,
        supplier_id: UUID | None = None,
        status: str | None = None,
        search: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[PurchaseOrder], str | None]:
        query = sa.select(purchase_orders)

        if supplier_id is not None:
            query = query.where(purchase_orders.c.supplier_id == supplier_id)
        if status is not None:
            query = query.where(purchase_orders.c.status == status)
        if search:
            like = f"%{search}%"
            # Match reference / notes / supplier name, OR a contained PO line
            # whose part name/ipn matches (EXISTS subquery, no N+1).
            line_part_match = (
                sa.select(sa.literal(1))
                .select_from(
                    po_lines.join(parts, po_lines.c.part_id == parts.c.id)
                )
                .where(
                    po_lines.c.purchase_order_id == purchase_orders.c.id,
                    sa.or_(
                        parts.c.name.ilike(like),
                        parts.c.ipn.ilike(like),
                    ),
                )
                .exists()
            )
            supplier_match = (
                sa.select(sa.literal(1))
                .select_from(suppliers)
                .where(
                    suppliers.c.id == purchase_orders.c.supplier_id,
                    suppliers.c.name.ilike(like),
                )
                .exists()
            )
            query = query.where(
                sa.or_(
                    purchase_orders.c.reference.ilike(like),
                    purchase_orders.c.notes.ilike(like),
                    supplier_match,
                    line_part_match,
                )
            )
        sort_date = sa.func.coalesce(
            purchase_orders.c.order_date, purchase_orders.c.created_at
        )

        if cursor:
            cursor_id, cursor_sort_date = _decode_cursor(cursor)
            # Standard keyset pagination on (sort_date desc, id desc):
            # rows after the cursor are those with strictly older sort_date,
            # OR same sort_date but smaller id.
            if cursor_sort_date is not None:
                query = query.where(
                    sa.or_(
                        sort_date < cursor_sort_date,
                        sa.and_(
                            sort_date == cursor_sort_date,
                            purchase_orders.c.id < cursor_id,
                        ),
                    )
                )
            else:
                query = query.where(purchase_orders.c.id < cursor_id)

        query = query.order_by(
            sa.desc(sort_date),
            sa.desc(purchase_orders.c.id),
        ).limit(limit + 1)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        items = [self._row_to_purchase_order(r) for r in rows[:limit]]
        next_cursor = None
        if len(rows) > limit:
            last = items[-1]
            cursor_sort_date = last.order_date or last.created_at
            next_cursor = _encode_cursor(last.id, cursor_sort_date)
        return items, next_cursor

    async def create_purchase_order(
        self, po: PurchaseOrder
    ) -> PurchaseOrder:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(purchase_orders).values(
                    id=po.id,
                    supplier_id=po.supplier_id,
                    reference=po.reference,
                    order_date=po.order_date,
                    status=po.status,
                    notes=po.notes,
                    is_archived=po.is_archived,
                    created_at=now,
                    updated_at=now,
                    created_by=po.created_by,
                    updated_by=po.updated_by,
                )
            )
        po.created_at = now
        po.updated_at = now
        return po

    # ── PO Lines ───────────────────────────────────────────────────────────

    async def get_po_lines(self, po_id: UUID) -> list[POLine]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(po_lines).where(
                    po_lines.c.purchase_order_id == po_id
                )
            )
            return [self._row_to_po_line(r) for r in result.fetchall()]

    async def create_po_line(self, line: POLine) -> POLine:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(po_lines).values(
                    id=line.id,
                    purchase_order_id=line.purchase_order_id,
                    part_id=line.part_id,
                    quantity=line.quantity,
                    price=line.price,
                    received=line.received,
                    notes=line.notes,
                    created_at=now,
                    updated_at=now,
                    created_by=line.created_by,
                    updated_by=line.updated_by,
                )
            )
        line.created_at = now
        line.updated_at = now
        return line

    async def get_po_aggregates(self, po_ids: list[UUID]) -> dict[UUID, dict]:
        """Return {po_id: {"total": Decimal, "line_count": int}} via one
        GROUP BY over po_lines for the requested purchase orders."""
        result: dict[UUID, dict] = {
            po_id: {"total": Decimal("0"), "line_count": 0} for po_id in po_ids
        }
        if not po_ids:
            return result

        query = (
            sa.select(
                po_lines.c.purchase_order_id.label("po_id"),
                sa.func.coalesce(
                    sa.func.sum(po_lines.c.price * po_lines.c.quantity), Decimal("0")
                ).label("total"),
                sa.func.count().label("line_count"),
            )
            .where(po_lines.c.purchase_order_id.in_(po_ids))
            .group_by(po_lines.c.purchase_order_id)
        )
        async with self._engine.connect() as conn:
            rows = (await conn.execute(query)).fetchall()

        for row in rows:
            result[row._mapping["po_id"]] = {
                "total": Decimal(str(row._mapping["total"])),
                "line_count": row._mapping["line_count"],
            }
        return result

    async def get_part_info_for_lines(
        self, part_ids: list[UUID]
    ) -> dict[UUID, dict]:
        """Batch-fetch part name/ipn for the given part ids in one query."""
        if not part_ids:
            return {}

        query = sa.select(parts.c.id, parts.c.name, parts.c.ipn).where(
            parts.c.id.in_(part_ids)
        )
        async with self._engine.connect() as conn:
            rows = (await conn.execute(query)).fetchall()

        return {
            row._mapping["id"]: {
                "name": row._mapping["name"] or "",
                "ipn": row._mapping["ipn"] or "",
            }
            for row in rows
        }

    # ── SKU Lookup ──────────────────────────────────────────────────────

    async def get_supplier_part_by_sku(self, sku: str) -> SupplierPart | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(supplier_parts).where(supplier_parts.c.sku == sku).limit(1)
            )
            row = result.fetchone()
            return self._row_to_supplier_part(row) if row else None

    # ── Price History ──────────────────────────────────────────────────────

    async def get_price_history(self, part_id: UUID) -> list[POLine]:
        """Return PO lines for a given part, ordered by the parent PO's order_date."""
        query = (
            sa.select(po_lines)
            .join(
                purchase_orders,
                po_lines.c.purchase_order_id == purchase_orders.c.id,
            )
            .where(po_lines.c.part_id == part_id)
            .order_by(
                sa.func.coalesce(
                    purchase_orders.c.order_date,
                    po_lines.c.created_at,
                )
            )
        )

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_po_line(r) for r in result.fetchall()]

    # ── Batch spending aggregates ─────────────────────────────────────────────

    async def get_spending_aggregates(
        self,
        start: datetime | None = None,
        end: datetime | None = None,
        group_by: str = "supplier",
    ) -> list[dict]:
        """Return total spend grouped by supplier in a single JOIN + GROUP BY query.

        Returns [{"key": supplier_name, "supplier_id": UUID, "total": Decimal,
                  "count": int}, ...] sorted by total descending.
        Only "supplier" grouping is currently implemented; other group_by values
        fall back gracefully to an empty list.
        """
        if group_by != "supplier":
            return []

        # JOIN po_lines → purchase_orders → suppliers and aggregate
        query = (
            sa.select(
                suppliers.c.id.label("supplier_id"),
                suppliers.c.name.label("supplier_name"),
                sa.func.coalesce(
                    sa.func.sum(po_lines.c.price * po_lines.c.quantity), Decimal("0")
                ).label("total"),
                sa.func.count(sa.distinct(purchase_orders.c.id)).label("order_count"),
            )
            .select_from(
                po_lines
                .join(purchase_orders, po_lines.c.purchase_order_id == purchase_orders.c.id)
                .join(suppliers, purchase_orders.c.supplier_id == suppliers.c.id)
            )
            .group_by(suppliers.c.id, suppliers.c.name)
            .order_by(sa.desc("total"))
        )

        if start is not None:
            query = query.where(
                sa.func.coalesce(purchase_orders.c.order_date, po_lines.c.created_at) >= start
            )
        if end is not None:
            query = query.where(
                sa.func.coalesce(purchase_orders.c.order_date, po_lines.c.created_at) <= end
            )

        async with self._engine.connect() as conn:
            result = await conn.execute(query)

        rows = result.fetchall()
        return [
            {
                "key": row._mapping["supplier_name"],
                "supplier_id": row._mapping["supplier_id"],
                "total": Decimal(str(row._mapping["total"])),
                "count": row._mapping["order_count"],
            }
            for row in rows
        ]
