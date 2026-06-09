from __future__ import annotations

from abc import ABC, abstractmethod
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


class PurchaseRepository(ABC):
    # ── Suppliers ──

    @abstractmethod
    async def get_supplier(self, supplier_id: UUID) -> Supplier | None: ...

    @abstractmethod
    async def get_supplier_by_name(self, name: str) -> Supplier | None: ...

    @abstractmethod
    async def list_suppliers(
        self, include_archived: bool = False
    ) -> list[Supplier]: ...

    @abstractmethod
    async def create_supplier(self, supplier: Supplier) -> Supplier: ...

    @abstractmethod
    async def update_supplier(self, supplier: Supplier) -> Supplier: ...

    # ── Supplier Parts ──

    @abstractmethod
    async def get_supplier_parts(
        self, supplier_id: UUID
    ) -> list[SupplierPart]: ...

    @abstractmethod
    async def get_supplier_parts_for_part(
        self, part_id: UUID
    ) -> list[SupplierPart]: ...

    @abstractmethod
    async def create_supplier_part(
        self, supplier_part: SupplierPart
    ) -> SupplierPart: ...

    # ── Purchase Orders ──

    @abstractmethod
    async def get_purchase_order(
        self, po_id: UUID
    ) -> PurchaseOrder | None: ...

    @abstractmethod
    async def get_purchase_order_by_reference(
        self, reference: str
    ) -> PurchaseOrder | None: ...

    @abstractmethod
    async def list_purchase_orders(
        self,
        supplier_id: UUID | None = None,
        status: str | None = None,
        search: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[PurchaseOrder], str | None]: ...

    @abstractmethod
    async def get_po_aggregates(
        self, po_ids: list[UUID]
    ) -> dict[UUID, dict]:
        """Return {po_id: {"total": Decimal, "line_count": int}} for the given
        purchase orders, computed in a single aggregate query (no per-PO
        round-trips)."""
        ...

    @abstractmethod
    async def get_part_info_for_lines(
        self, part_ids: list[UUID]
    ) -> dict[UUID, dict]:
        """Batch-fetch part name/ipn for line enrichment. Returns
        {part_id: {"name": str, "ipn": str}}."""
        ...

    @abstractmethod
    async def create_purchase_order(
        self, po: PurchaseOrder
    ) -> PurchaseOrder: ...

    # ── PO Lines ──

    @abstractmethod
    async def get_po_lines(self, po_id: UUID) -> list[POLine]: ...

    @abstractmethod
    async def create_po_line(self, line: POLine) -> POLine: ...

    # ── Price History ──

    @abstractmethod
    async def get_price_history(self, part_id: UUID) -> list[POLine]: ...

    # ── Supplier Part lookup by SKU ──

    @abstractmethod
    async def get_supplier_part_by_sku(self, sku: str) -> SupplierPart | None: ...

    # ── Batch aggregates ──

    @abstractmethod
    async def get_spending_aggregates(
        self,
        start: datetime | None = None,
        end: datetime | None = None,
        group_by: str = "supplier",
    ) -> list[dict]: ...
    """Returns [{"key": str, "total": Decimal, "count": int}, ...] in one
    GROUP BY query per mode instead of per-supplier/per-order round-trips.
    Supported group_by values: "supplier"."""


class BudgetRepository(ABC):
    @abstractmethod
    async def get_funding_source(self, source_id: UUID) -> "FundingSource | None": ...

    @abstractmethod
    async def list_funding_sources(
        self, status: str | None = None
    ) -> "list[FundingSource]": ...

    @abstractmethod
    async def create_funding_source(
        self, source: "FundingSource"
    ) -> "FundingSource": ...

    @abstractmethod
    async def update_funding_source(
        self, source: "FundingSource"
    ) -> "FundingSource": ...

    @abstractmethod
    async def get_allocations(
        self, source_id: UUID
    ) -> "list[BudgetAllocation]": ...

    @abstractmethod
    async def create_allocation(
        self, allocation: "BudgetAllocation"
    ) -> "BudgetAllocation": ...

    @abstractmethod
    async def get_spending_summary(
        self,
        period_start: "datetime | None" = None,
        period_end: "datetime | None" = None,
        group_by: str = "category",
    ) -> list[dict]: ...

    @abstractmethod
    async def get_spending_by_month(
        self,
        period_start: "datetime | None" = None,
        period_end: "datetime | None" = None,
    ) -> list[dict]: ...
