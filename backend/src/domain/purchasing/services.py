from __future__ import annotations

import csv
import io
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from src.domain.purchasing.entities import (
    BudgetAllocation,
    FundingSource,
    POLine,
    PurchaseOrder,
    Supplier,
    SupplierPart,
)
from src.domain.purchasing.errors import (
    DuplicatePOError,
    FundingSourceNotFoundError,
    SupplierNotFoundError,
)
from src.domain.purchasing.ports import BudgetRepository, PurchaseRepository


class PurchasingService:
    def __init__(self, repo: PurchaseRepository, budget_repo: BudgetRepository | None = None):
        self._repo = repo
        self._budget_repo = budget_repo

    async def create_supplier(
        self,
        name: str,
        description: str = "",
        website: str = "",
        phone: str = "",
        address: str = "",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> Supplier:
        supplier = Supplier(
            name=name,
            description=description,
            website=website,
            phone=phone,
            address=address,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._repo.create_supplier(supplier)

    async def create_purchase_order(
        self,
        supplier_id: UUID,
        reference: str,
        order_date: datetime | None,
        status: str,
        notes: str,
        lines: list[dict],
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> PurchaseOrder:
        # Verify supplier exists
        supplier = await self._repo.get_supplier(supplier_id)
        if supplier is None:
            raise SupplierNotFoundError(supplier_id)

        # Check for duplicate reference
        existing = await self._repo.get_purchase_order_by_reference(reference)
        if existing is not None:
            raise DuplicatePOError(reference)

        effective_updated_by = updated_by if updated_by is not None else created_by

        po = PurchaseOrder(
            supplier_id=supplier_id,
            reference=reference,
            order_date=order_date,
            status=status,
            notes=notes,
            created_by=created_by,
            updated_by=effective_updated_by,
        )
        po = await self._repo.create_purchase_order(po)

        for line_data in lines:
            part_id = line_data.get("part_id")
            po_line = POLine(
                purchase_order_id=po.id,
                part_id=part_id if part_id is not None else uuid4(),
                quantity=line_data.get("quantity", 0),
                price=line_data.get("price", Decimal("0")),
                notes=line_data.get("notes", ""),
                created_by=created_by,
                updated_by=effective_updated_by,
            )
            await self._repo.create_po_line(po_line)

        return po

    async def get_price_history(self, part_id: UUID) -> list[POLine]:
        return await self._repo.get_price_history(part_id)

    async def get_spending_summary(self) -> dict:
        """Return total spend aggregated by supplier.

        Uses get_spending_aggregates for a single JOIN + GROUP BY query instead
        of iterating suppliers → orders → lines (~200+ round-trips → 1).
        """
        rows = await self._repo.get_spending_aggregates(group_by="supplier")

        by_supplier = [
            {
                "supplier_id": row["supplier_id"],
                "supplier_name": row["key"],
                "total": row["total"],
            }
            for row in rows
            if row["total"] > 0
        ]
        total_spend = sum((s["total"] for s in by_supplier), Decimal("0"))

        return {
            "total_spend": total_spend,
            "by_supplier": by_supplier,
        }

    # ------------------------------------------------------------------
    # Read operations — delegate to repo
    # ------------------------------------------------------------------

    async def get_supplier(self, supplier_id: UUID) -> Supplier | None:
        return await self._repo.get_supplier(supplier_id)

    async def update_supplier(self, supplier: Supplier) -> Supplier:
        return await self._repo.update_supplier(supplier)

    async def list_suppliers(self, include_archived: bool = False) -> list[Supplier]:
        return await self._repo.list_suppliers(include_archived=include_archived)

    async def get_supplier_parts(self, supplier_id: UUID) -> list[SupplierPart]:
        return await self._repo.get_supplier_parts(supplier_id)

    async def get_purchase_order(self, po_id: UUID) -> PurchaseOrder | None:
        return await self._repo.get_purchase_order(po_id)

    async def list_purchase_orders(
        self,
        supplier_id: UUID | None = None,
        status: str | None = None,
        search: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[PurchaseOrder], str | None]:
        return await self._repo.list_purchase_orders(
            supplier_id=supplier_id,
            status=status,
            search=search,
            cursor=cursor,
            limit=limit,
        )

    async def get_po_aggregates(self, po_ids: list[UUID]) -> dict[UUID, dict]:
        return await self._repo.get_po_aggregates(po_ids)

    async def get_part_info_for_lines(
        self, part_ids: list[UUID]
    ) -> dict[UUID, dict]:
        return await self._repo.get_part_info_for_lines(part_ids)

    async def get_po_lines(self, po_id: UUID) -> list[POLine]:
        return await self._repo.get_po_lines(po_id)

    async def get_supplier_part_by_sku(self, sku: str) -> SupplierPart | None:
        return await self._repo.get_supplier_part_by_sku(sku)

    async def import_csv(self, csv_content: str) -> dict[str, int]:
        """Import purchase orders from CSV content.

        Expected columns: reference, supplier, order_date, status, notes
        Returns dict with imported and skipped counts.
        """
        reader = csv.DictReader(io.StringIO(csv_content))
        imported = 0
        skipped = 0

        for row in reader:
            reference = row.get("reference", "").strip()
            if not reference:
                skipped += 1
                continue

            # Skip duplicates
            existing = await self._repo.get_purchase_order_by_reference(reference)
            if existing is not None:
                skipped += 1
                continue

            # Resolve or create supplier
            supplier_name = row.get("supplier", "").strip()
            supplier_id: UUID | None = None
            if supplier_name:
                supplier = await self._repo.get_supplier_by_name(supplier_name)
                if supplier is None:
                    supplier = Supplier(
                        name=supplier_name,
                        created_by="system",
                        updated_by="system",
                    )
                    supplier = await self._repo.create_supplier(supplier)
                supplier_id = supplier.id

            order_date_str = row.get("order_date", "").strip()
            order_date: datetime | None = None
            if order_date_str:
                try:
                    order_date = datetime.fromisoformat(order_date_str)
                except ValueError:
                    pass

            po = PurchaseOrder(
                supplier_id=supplier_id or uuid4(),
                reference=reference,
                order_date=order_date,
                status=row.get("status", "pending").strip() or "pending",
                notes=row.get("notes", "").strip(),
                created_by="system",
                updated_by="system",
            )
            await self._repo.create_purchase_order(po)
            imported += 1

        return {"imported": imported, "skipped": skipped}

    # ------------------------------------------------------------------
    # Budget / Funding operations
    # ------------------------------------------------------------------

    async def get_funding_source(self, source_id: UUID) -> FundingSource | None:
        if self._budget_repo is None:
            return None
        return await self._budget_repo.get_funding_source(source_id)

    async def list_funding_sources(self, status: str | None = None) -> list[FundingSource]:
        if self._budget_repo is None:
            return []
        return await self._budget_repo.list_funding_sources(status=status)

    async def create_funding_source(
        self,
        name: str,
        total_amount: float,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        notes: str = "",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> FundingSource:
        if self._budget_repo is None:
            raise RuntimeError("Budget repository not configured")
        source = FundingSource(
            name=name,
            total_amount=Decimal(str(total_amount)),
            start_date=start_date,
            end_date=end_date,
            notes=notes,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._budget_repo.create_funding_source(source)

    async def create_allocation(
        self,
        funding_source_id: UUID,
        category: str,
        amount: float,
        period: str,
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> BudgetAllocation:
        if self._budget_repo is None:
            raise RuntimeError("Budget repository not configured")
        allocation = BudgetAllocation(
            funding_source_id=funding_source_id,
            category=category,
            amount=Decimal(str(amount)),
            period=period,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._budget_repo.create_allocation(allocation)

    async def get_allocations(self, source_id: UUID) -> list[BudgetAllocation]:
        if self._budget_repo is None:
            return []
        return await self._budget_repo.get_allocations(source_id)

    async def get_reorder_suggestions(self) -> list[dict]:
        """Placeholder: returns empty list. Real logic is in InventoryService."""
        return []


class BudgetService:
    """Manages funding sources, budget allocations, and spending analytics."""

    def __init__(self, repo: BudgetRepository):
        self._repo = repo

    async def get_funding_source(self, source_id: UUID) -> FundingSource | None:
        return await self._repo.get_funding_source(source_id)

    async def list_funding_sources(
        self, status: str | None = None
    ) -> list[FundingSource]:
        return await self._repo.list_funding_sources(status=status)

    async def create_funding_source(
        self,
        name: str,
        total_amount: float,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        notes: str = "",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> FundingSource:
        source = FundingSource(
            name=name,
            total_amount=Decimal(str(total_amount)),
            start_date=start_date,
            end_date=end_date,
            notes=notes,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._repo.create_funding_source(source)

    async def update_funding_source(
        self,
        source_id: UUID,
        name: str | None = None,
        total_amount: float | None = None,
        start_date: datetime | None = ...,
        end_date: datetime | None = ...,
        status: str | None = None,
        notes: str | None = None,
        updated_by: str | None = None,
    ) -> FundingSource:
        source = await self._repo.get_funding_source(source_id)
        if source is None:
            raise FundingSourceNotFoundError(source_id)

        if name is not None:
            source.name = name
        if total_amount is not None:
            source.total_amount = Decimal(str(total_amount))
        if start_date is not ...:
            source.start_date = start_date
        if end_date is not ...:
            source.end_date = end_date
        if status is not None:
            source.status = status
        if notes is not None:
            source.notes = notes
        if updated_by is not None:
            source.updated_by = updated_by

        return await self._repo.update_funding_source(source)

    async def get_allocations(
        self, source_id: UUID
    ) -> list[BudgetAllocation]:
        return await self._repo.get_allocations(source_id)

    async def create_allocation(
        self,
        funding_source_id: UUID,
        category: str,
        amount: float,
        period: str,
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> BudgetAllocation:
        allocation = BudgetAllocation(
            funding_source_id=funding_source_id,
            category=category,
            amount=Decimal(str(amount)),
            period=period,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._repo.create_allocation(allocation)

    async def get_spending_summary(
        self,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        group_by: str = "category",
    ) -> list[dict]:
        return await self._repo.get_spending_summary(
            period_start=period_start,
            period_end=period_end,
            group_by=group_by,
        )

    async def get_spending_by_month(
        self,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
    ) -> list[dict]:
        return await self._repo.get_spending_by_month(
            period_start=period_start,
            period_end=period_end,
        )
