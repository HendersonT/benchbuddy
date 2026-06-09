from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import order_comments, order_requests, purchase_orders
from src.domain.purchasing.entities import OrderComment, OrderRequest
from src.domain.purchasing.ordering_ports import OrderingRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PostgresOrderingRepository(OrderingRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_request(row) -> OrderRequest:
        return OrderRequest(
            id=row.id,
            requester_id=row.requester_id,
            part_id=row.part_id,
            supplier_part_id=row.supplier_part_id,
            description=row.description or "",
            quantity=row.quantity or 0,
            justification=row.justification or "",
            urgency=row.urgency or "routine",
            funding_source_id=row.funding_source_id,
            status=row.status or "draft",
            purchase_order_id=row.purchase_order_id,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_comment(row) -> OrderComment:
        return OrderComment(
            id=row.id,
            request_id=row.request_id,
            user_id=row.user_id,
            comment=row.comment or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get_request(self, request_id: UUID) -> OrderRequest | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(order_requests).where(order_requests.c.id == request_id)
            )
            row = result.first()
            return self._row_to_request(row) if row else None

    async def list_requests(
        self,
        status: str | None = None,
        requester_id: UUID | None = None,
        limit: int = 50,
    ) -> list[OrderRequest]:
        query = sa.select(order_requests)
        if status is not None:
            query = query.where(order_requests.c.status == status)
        if requester_id is not None:
            query = query.where(order_requests.c.requester_id == requester_id)
        query = query.order_by(order_requests.c.created_at.desc()).limit(limit)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_request(r) for r in result.fetchall()]

    async def create_request(self, request: OrderRequest) -> OrderRequest:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(order_requests).values(
                    id=request.id,
                    requester_id=request.requester_id,
                    part_id=request.part_id,
                    supplier_part_id=request.supplier_part_id,
                    description=request.description,
                    quantity=request.quantity,
                    justification=request.justification,
                    urgency=request.urgency,
                    funding_source_id=request.funding_source_id,
                    status=request.status,
                    purchase_order_id=request.purchase_order_id,
                    created_at=now,
                    updated_at=now,
                    created_by=request.created_by,
                    updated_by=request.updated_by,
                )
            )
        request.created_at = now
        request.updated_at = now
        return request

    async def update_request(self, request: OrderRequest) -> OrderRequest:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(order_requests)
                .where(order_requests.c.id == request.id)
                .values(
                    status=request.status,
                    purchase_order_id=request.purchase_order_id,
                    updated_at=now,
                    updated_by=request.updated_by,
                )
            )
        request.updated_at = now
        return request

    async def get_comments(self, request_id: UUID) -> list[OrderComment]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(order_comments)
                .where(order_comments.c.request_id == request_id)
                .order_by(order_comments.c.created_at)
            )
            return [self._row_to_comment(r) for r in result.fetchall()]

    async def add_comment(self, comment: OrderComment) -> OrderComment:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(order_comments).values(
                    id=comment.id,
                    request_id=comment.request_id,
                    user_id=comment.user_id,
                    comment=comment.comment,
                    created_at=now,
                    updated_at=now,
                    created_by=comment.created_by,
                    updated_by=comment.updated_by,
                )
            )
        comment.created_at = now
        comment.updated_at = now
        return comment

    async def get_next_po_sequence(self, year: int) -> int:
        pattern = f"BB-PO-{year}-%"
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(sa.func.count())
                .select_from(purchase_orders)
                .where(purchase_orders.c.reference.like(pattern))
            )
            count = result.scalar() or 0
            return count + 1

    async def count_urgent_in_month(
        self, requester_id: UUID, year: int, month: int
    ) -> int:
        if month == 12:
            next_month_start = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
        else:
            next_month_start = datetime(year, month + 1, 1, tzinfo=timezone.utc)
        month_start = datetime(year, month, 1, tzinfo=timezone.utc)

        query = (
            sa.select(sa.func.count())
            .select_from(order_requests)
            .where(
                order_requests.c.requester_id == requester_id,
                order_requests.c.urgency.in_(("urgent", "critical")),
                order_requests.c.created_at >= month_start,
                order_requests.c.created_at < next_month_start,
            )
        )
        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return result.scalar() or 0
