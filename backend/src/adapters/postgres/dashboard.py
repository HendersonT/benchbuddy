from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    parts,
    purchase_orders,
    stock_items,
    stock_transactions,
)
from src.domain.common.dashboard import (
    DashboardData,
    DashboardQuery,
    LowStockPartData,
    RecentTransactionData,
)


class PostgresDashboardQuery(DashboardQuery):
    """Read-only dashboard queries against PostgreSQL."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def get_summary(self) -> DashboardData:
        async with self._engine.connect() as conn:
            # 1. Total non-archived parts
            total_parts_q = sa.select(sa.func.count()).select_from(parts).where(
                parts.c.is_archived == sa.false()
            )
            total_parts = (await conn.execute(total_parts_q)).scalar_one()

            # 2. Total stock items
            total_stock_q = sa.select(sa.func.count()).select_from(stock_items)
            total_stock = (await conn.execute(total_stock_q)).scalar_one()

            # 3. Pending purchase orders
            pending_po_q = (
                sa.select(sa.func.count())
                .select_from(purchase_orders)
                .where(purchase_orders.c.status == "pending")
            )
            pending_po_count = (await conn.execute(pending_po_q)).scalar_one()

            # 4. 10 most recent stock transactions, joined with part info
            recent_txn_q = (
                sa.select(
                    stock_transactions.c.id,
                    stock_transactions.c.stock_item_id,
                    stock_transactions.c.transaction_type,
                    stock_transactions.c.quantity,
                    stock_transactions.c.reason,
                    stock_transactions.c.performed_by,
                    stock_transactions.c.created_at,
                    parts.c.name.label("part_name"),
                    parts.c.ipn.label("part_ipn"),
                )
                .select_from(
                    stock_transactions.join(
                        stock_items,
                        stock_transactions.c.stock_item_id == stock_items.c.id,
                    ).join(
                        parts,
                        stock_items.c.part_id == parts.c.id,
                    )
                )
                .order_by(stock_transactions.c.created_at.desc())
                .limit(10)
            )
            recent_txn_rows = (await conn.execute(recent_txn_q)).fetchall()
            recent_transactions = [
                RecentTransactionData(
                    id=row.id,
                    stock_item_id=row.stock_item_id,
                    transaction_type=row.transaction_type,
                    quantity=row.quantity,
                    reason=row.reason or "",
                    performed_by=row.performed_by or "",
                    created_at=row.created_at,
                    part_name=row.part_name,
                    part_ipn=row.part_ipn,
                )
                for row in recent_txn_rows
            ]

            # 5. Parts where current stock < reorder_threshold (threshold > 0)
            #    current stock = SUM of stock_items.quantity for that part
            #    (matches get_current_stock() which uses stock_items.quantity)
            stock_by_part = (
                sa.select(
                    stock_items.c.part_id,
                    sa.func.coalesce(
                        sa.func.sum(stock_items.c.quantity), 0
                    ).label("current_stock"),
                )
                .select_from(stock_items)
                .group_by(stock_items.c.part_id)
            ).subquery("stock_by_part")

            low_stock_q = (
                sa.select(
                    parts.c.id,
                    parts.c.ipn,
                    parts.c.name,
                    parts.c.units,
                    parts.c.reorder_threshold,
                    sa.func.coalesce(stock_by_part.c.current_stock, 0).label(
                        "current_stock"
                    ),
                )
                .select_from(
                    parts.outerjoin(
                        stock_by_part, parts.c.id == stock_by_part.c.part_id
                    )
                )
                .where(
                    sa.and_(
                        parts.c.reorder_threshold > 0,
                        parts.c.is_archived == sa.false(),
                        sa.func.coalesce(stock_by_part.c.current_stock, 0)
                        < parts.c.reorder_threshold,
                    )
                )
                .order_by(
                    (
                        sa.func.coalesce(stock_by_part.c.current_stock, 0)
                        - parts.c.reorder_threshold
                    ).asc()
                )
                .limit(20)
            )
            low_stock_rows = (await conn.execute(low_stock_q)).fetchall()
            low_stock_parts = [
                LowStockPartData(
                    id=row.id,
                    ipn=row.ipn,
                    name=row.name,
                    units=row.units,
                    reorder_threshold=row.reorder_threshold,
                    current_stock=row.current_stock,
                )
                for row in low_stock_rows
            ]

        return DashboardData(
            total_parts=total_parts,
            total_stock_items=total_stock,
            pending_po_count=pending_po_count,
            recent_transactions=recent_transactions,
            low_stock_parts=low_stock_parts,
        )
