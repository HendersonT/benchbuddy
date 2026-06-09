from __future__ import annotations

import base64
import json
from datetime import datetime
from uuid import UUID

from src.domain.purchasing.entities import (
    BudgetAllocation,
    FundingSource,
    POLine,
    PurchaseOrder,
    Supplier,
    SupplierPart,
)
from src.domain.purchasing.ports import BudgetRepository, PurchaseRepository


class InMemoryPurchaseRepository(PurchaseRepository):
    def __init__(self):
        self.suppliers: dict[UUID, Supplier] = {}
        self.supplier_parts: dict[UUID, SupplierPart] = {}
        self.purchase_orders: dict[UUID, PurchaseOrder] = {}
        self.po_lines: dict[UUID, POLine] = {}
        # Parts are owned by the inventory module; the fake keeps a minimal
        # copy so PO-line item-name search / enrichment can be exercised.
        self.parts: dict[UUID, object] = {}

    # ── Suppliers ──

    async def get_supplier(self, supplier_id: UUID) -> Supplier | None:
        return self.suppliers.get(supplier_id)

    async def get_supplier_by_name(self, name: str) -> Supplier | None:
        for supplier in self.suppliers.values():
            if supplier.name == name:
                return supplier
        return None

    async def list_suppliers(
        self, include_archived: bool = False
    ) -> list[Supplier]:
        suppliers = list(self.suppliers.values())
        if not include_archived:
            suppliers = [s for s in suppliers if not s.is_archived]
        return suppliers

    async def create_supplier(self, supplier: Supplier) -> Supplier:
        self.suppliers[supplier.id] = supplier
        return supplier

    async def update_supplier(self, supplier: Supplier) -> Supplier:
        self.suppliers[supplier.id] = supplier
        return supplier

    # ── Supplier Parts ──

    async def get_supplier_parts(
        self, supplier_id: UUID
    ) -> list[SupplierPart]:
        return [
            sp
            for sp in self.supplier_parts.values()
            if sp.supplier_id == supplier_id
        ]

    async def get_supplier_parts_for_part(
        self, part_id: UUID
    ) -> list[SupplierPart]:
        return [
            sp
            for sp in self.supplier_parts.values()
            if sp.part_id == part_id
        ]

    async def create_supplier_part(
        self, supplier_part: SupplierPart
    ) -> SupplierPart:
        self.supplier_parts[supplier_part.id] = supplier_part
        return supplier_part

    # ── Purchase Orders ──

    async def get_purchase_order(
        self, po_id: UUID
    ) -> PurchaseOrder | None:
        return self.purchase_orders.get(po_id)

    async def get_purchase_order_by_reference(
        self, reference: str
    ) -> PurchaseOrder | None:
        for po in self.purchase_orders.values():
            if po.reference == reference:
                return po
        return None

    async def list_purchase_orders(
        self,
        supplier_id: UUID | None = None,
        status: str | None = None,
        search: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[PurchaseOrder], str | None]:
        orders = list(self.purchase_orders.values())
        if supplier_id is not None:
            orders = [o for o in orders if o.supplier_id == supplier_id]
        if status is not None:
            orders = [o for o in orders if o.status == status]
        if search:
            term = search.lower()

            def _matches(o: PurchaseOrder) -> bool:
                if term in (o.reference or "").lower():
                    return True
                if term in (o.notes or "").lower():
                    return True
                supplier = self.suppliers.get(o.supplier_id)
                if supplier is not None and term in (supplier.name or "").lower():
                    return True
                # Match if any line references a part whose name/ipn contains term.
                for line in self.po_lines.values():
                    if line.purchase_order_id != o.id:
                        continue
                    part = self.parts.get(line.part_id)
                    if part is None:
                        continue
                    if term in (getattr(part, "name", "") or "").lower():
                        return True
                    if term in (getattr(part, "ipn", "") or "").lower():
                        return True
                return False

            orders = [o for o in orders if _matches(o)]
        orders.sort(key=lambda o: str(o.id))

        start = 0
        if cursor:
            cursor_id = json.loads(base64.b64decode(cursor))["id"]
            for i, o in enumerate(orders):
                if str(o.id) == cursor_id:
                    start = i + 1
                    break

        page = orders[start : start + limit]
        next_cursor = None
        if start + limit < len(orders):
            next_cursor = base64.b64encode(
                json.dumps({"id": str(page[-1].id)}).encode()
            ).decode()
        return page, next_cursor

    async def create_purchase_order(
        self, po: PurchaseOrder
    ) -> PurchaseOrder:
        self.purchase_orders[po.id] = po
        return po

    # ── PO Lines ──

    async def get_po_lines(self, po_id: UUID) -> list[POLine]:
        return [
            line
            for line in self.po_lines.values()
            if line.purchase_order_id == po_id
        ]

    async def create_po_line(self, line: POLine) -> POLine:
        self.po_lines[line.id] = line
        return line

    async def get_po_aggregates(self, po_ids: list[UUID]) -> dict[UUID, dict]:
        from decimal import Decimal

        result: dict[UUID, dict] = {
            po_id: {"total": Decimal("0"), "line_count": 0} for po_id in po_ids
        }
        wanted = set(po_ids)
        for line in self.po_lines.values():
            if line.purchase_order_id not in wanted:
                continue
            entry = result[line.purchase_order_id]
            entry["total"] += Decimal(str(line.price)) * Decimal(str(line.quantity))
            entry["line_count"] += 1
        return result

    async def get_part_info_for_lines(
        self, part_ids: list[UUID]
    ) -> dict[UUID, dict]:
        info: dict[UUID, dict] = {}
        for part_id in part_ids:
            part = self.parts.get(part_id)
            if part is not None:
                info[part_id] = {
                    "name": getattr(part, "name", "") or "",
                    "ipn": getattr(part, "ipn", "") or "",
                }
        return info

    # ── Price History ──

    async def get_price_history(self, part_id: UUID) -> list[POLine]:
        lines = [
            line for line in self.po_lines.values() if line.part_id == part_id
        ]
        # Sort by the order date of the parent PO
        def order_date_key(line: POLine):
            po = self.purchase_orders.get(line.purchase_order_id)
            if po and po.order_date:
                return po.order_date
            return line.created_at
        lines.sort(key=order_date_key)
        return lines

    async def get_supplier_part_by_sku(self, sku: str) -> SupplierPart | None:
        for sp in self.supplier_parts.values():
            if sp.sku == sku:
                return sp
        return None

    async def get_spending_aggregates(
        self,
        start: datetime | None = None,
        end: datetime | None = None,
        group_by: str = "supplier",
    ) -> list[dict]:
        if group_by != "supplier":
            return []

        from decimal import Decimal

        totals: dict = {}  # supplier_id → {"key": name, "supplier_id": id, "total": Decimal, "count": int}

        for line in self.po_lines.values():
            po = self.purchase_orders.get(line.purchase_order_id)
            if po is None:
                continue
            # Apply date filters based on order_date or line created_at
            effective_date = po.order_date or line.created_at
            if start is not None and effective_date is not None and effective_date < start:
                continue
            if end is not None and effective_date is not None and effective_date > end:
                continue

            supplier = self.suppliers.get(po.supplier_id)
            if supplier is None:
                continue

            sid = supplier.id
            line_total = Decimal(str(line.price)) * Decimal(str(line.quantity))
            if sid not in totals:
                totals[sid] = {
                    "key": supplier.name,
                    "supplier_id": sid,
                    "total": Decimal("0"),
                    "count": 0,
                }
            totals[sid]["total"] += line_total
            # count distinct POs: track set of PO ids
            if "_po_ids" not in totals[sid]:
                totals[sid]["_po_ids"] = set()
            totals[sid]["_po_ids"].add(po.id)

        results = []
        for entry in totals.values():
            count = len(entry.pop("_po_ids", set()))
            entry["count"] = count
            results.append(entry)

        results.sort(key=lambda r: r["total"], reverse=True)
        return results


class InMemoryBudgetRepository(BudgetRepository):
    def __init__(self):
        self.funding_sources: dict[UUID, FundingSource] = {}
        self.allocations: dict[UUID, BudgetAllocation] = {}

    async def get_funding_source(self, source_id: UUID) -> FundingSource | None:
        return self.funding_sources.get(source_id)

    async def list_funding_sources(self, status: str | None = None) -> list[FundingSource]:
        sources = list(self.funding_sources.values())
        if status:
            sources = [s for s in sources if s.status == status]
        return sources

    async def create_funding_source(self, source: FundingSource) -> FundingSource:
        self.funding_sources[source.id] = source
        return source

    async def update_funding_source(self, source: FundingSource) -> FundingSource:
        self.funding_sources[source.id] = source
        return source

    async def get_allocations(self, source_id: UUID) -> list[BudgetAllocation]:
        return [a for a in self.allocations.values() if a.funding_source_id == source_id]

    async def create_allocation(self, allocation: BudgetAllocation) -> BudgetAllocation:
        self.allocations[allocation.id] = allocation
        return allocation

    async def get_spending_summary(
        self,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        group_by: str = "category",
    ) -> list[dict]:
        return []

    async def get_spending_by_month(
        self,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
    ) -> list[dict]:
        return []
