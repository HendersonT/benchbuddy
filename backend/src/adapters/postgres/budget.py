from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    budget_allocations,
    categories,
    funding_sources,
    parts,
    po_lines,
    purchase_orders,
    suppliers,
)
from src.domain.purchasing.entities import BudgetAllocation, FundingSource
from src.domain.purchasing.ports import BudgetRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PostgresBudgetRepository(BudgetRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    # -- row -> entity helpers ------------------------------------------------

    @staticmethod
    def _row_to_funding_source(row) -> FundingSource:
        return FundingSource(
            id=row.id,
            name=row.name,
            total_amount=Decimal(str(row.total_amount)) if row.total_amount is not None else Decimal("0"),
            start_date=row.start_date,
            end_date=row.end_date,
            status=row.status or "active",
            notes=row.notes or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_allocation(row) -> BudgetAllocation:
        return BudgetAllocation(
            id=row.id,
            funding_source_id=row.funding_source_id,
            category=row.category or "",
            amount=Decimal(str(row.amount)) if row.amount is not None else Decimal("0"),
            period=row.period or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    # -- Funding Sources ------------------------------------------------------

    async def get_funding_source(self, source_id: UUID) -> FundingSource | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(funding_sources).where(funding_sources.c.id == source_id)
            )
            row = result.first()
            return self._row_to_funding_source(row) if row else None

    async def list_funding_sources(
        self, status: str | None = None
    ) -> list[FundingSource]:
        query = sa.select(funding_sources)
        if status:
            query = query.where(funding_sources.c.status == status)
        query = query.order_by(funding_sources.c.name)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_funding_source(r) for r in result.fetchall()]

    async def create_funding_source(self, source: FundingSource) -> FundingSource:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(funding_sources).values(
                    id=source.id,
                    name=source.name,
                    total_amount=source.total_amount,
                    start_date=source.start_date,
                    end_date=source.end_date,
                    status=source.status,
                    notes=source.notes,
                    created_at=now,
                    updated_at=now,
                    created_by=source.created_by,
                    updated_by=source.updated_by,
                )
            )
        source.created_at = now
        source.updated_at = now
        return source

    async def update_funding_source(self, source: FundingSource) -> FundingSource:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(funding_sources)
                .where(funding_sources.c.id == source.id)
                .values(
                    name=source.name,
                    total_amount=source.total_amount,
                    start_date=source.start_date,
                    end_date=source.end_date,
                    status=source.status,
                    notes=source.notes,
                    updated_at=now,
                    updated_by=source.updated_by,
                )
            )
        source.updated_at = now
        return source

    # -- Allocations ----------------------------------------------------------

    async def get_allocations(self, source_id: UUID) -> list[BudgetAllocation]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(budget_allocations).where(
                    budget_allocations.c.funding_source_id == source_id
                )
            )
            return [self._row_to_allocation(r) for r in result.fetchall()]

    async def create_allocation(
        self, allocation: BudgetAllocation
    ) -> BudgetAllocation:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(budget_allocations).values(
                    id=allocation.id,
                    funding_source_id=allocation.funding_source_id,
                    category=allocation.category,
                    amount=allocation.amount,
                    period=allocation.period,
                    created_at=now,
                    updated_at=now,
                    created_by=allocation.created_by,
                    updated_by=allocation.updated_by,
                )
            )
        allocation.created_at = now
        allocation.updated_at = now
        return allocation

    # -- Spending Summary (aggregation from PO data) --------------------------

    async def get_spending_summary(
        self,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        group_by: str = "category",
    ) -> list[dict]:
        """Return aggregated spending from PO lines, grouped by the requested dimension."""
        total_expr = sa.func.sum(po_lines.c.price * po_lines.c.quantity).label("total")

        if group_by == "supplier":
            query = (
                sa.select(
                    suppliers.c.id.label("group_id"),
                    suppliers.c.name.label("group_name"),
                    total_expr,
                )
                .select_from(
                    po_lines.join(
                        purchase_orders,
                        po_lines.c.purchase_order_id == purchase_orders.c.id,
                    ).join(
                        suppliers,
                        purchase_orders.c.supplier_id == suppliers.c.id,
                    )
                )
                .group_by(suppliers.c.id, suppliers.c.name)
                .order_by(total_expr.desc())
            )
        elif group_by == "funding_source":
            query = (
                sa.select(
                    funding_sources.c.id.label("group_id"),
                    funding_sources.c.name.label("group_name"),
                    sa.func.coalesce(
                        sa.func.sum(budget_allocations.c.amount), 0
                    ).label("total"),
                )
                .select_from(
                    funding_sources.outerjoin(
                        budget_allocations,
                        budget_allocations.c.funding_source_id == funding_sources.c.id,
                    )
                )
                .group_by(funding_sources.c.id, funding_sources.c.name)
                .order_by(funding_sources.c.name)
            )
        else:
            # Default: group by part category
            # NOTE: must join purchase_orders so date filters don't cause a cross join
            query = (
                sa.select(
                    categories.c.id.label("group_id"),
                    categories.c.name.label("group_name"),
                    total_expr,
                )
                .select_from(
                    po_lines.join(
                        purchase_orders,
                        po_lines.c.purchase_order_id == purchase_orders.c.id,
                    ).join(
                        parts,
                        po_lines.c.part_id == parts.c.id,
                    ).outerjoin(
                        categories,
                        parts.c.category_id == categories.c.id,
                    )
                )
                .group_by(categories.c.id, categories.c.name)
                .order_by(total_expr.desc())
            )

        # Apply date filters on the parent PO order_date
        if group_by not in ("funding_source",):
            if period_start is not None:
                query = query.where(purchase_orders.c.order_date >= period_start)
            if period_end is not None:
                query = query.where(purchase_orders.c.order_date <= period_end)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        return [
            {
                "group_id": str(r.group_id) if r.group_id else None,
                "group_name": r.group_name or "Uncategorized",
                "total": float(r.total) if r.total else 0.0,
            }
            for r in rows
        ]

    async def get_spending_by_month(
        self,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
    ) -> list[dict]:
        """Return monthly spending aggregated from PO lines."""
        month_expr = sa.func.date_trunc("month", purchase_orders.c.order_date).label(
            "month"
        )
        total_expr = sa.func.sum(po_lines.c.price * po_lines.c.quantity).label("total")

        query = (
            sa.select(month_expr, total_expr)
            .select_from(
                po_lines.join(
                    purchase_orders,
                    po_lines.c.purchase_order_id == purchase_orders.c.id,
                )
            )
            .where(purchase_orders.c.order_date.isnot(None))
            .group_by(month_expr)
            .order_by(month_expr)
        )

        if period_start is not None:
            query = query.where(purchase_orders.c.order_date >= period_start)
        if period_end is not None:
            query = query.where(purchase_orders.c.order_date <= period_end)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        return [
            {
                "month": r.month.isoformat() if r.month else None,
                "total": float(r.total) if r.total else 0.0,
            }
            for r in rows
        ]
