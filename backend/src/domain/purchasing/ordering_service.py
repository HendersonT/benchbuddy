from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

from src.domain.notifications.services import NotificationService
from src.domain.purchasing.entities import (
    OrderComment,
    OrderRequest,
    POLine,
    PurchaseOrder,
)
from src.domain.purchasing.errors import (
    InvalidOrderStatusTransitionError,
    OrderRequestNotFoundError,
    UrgentQuotaExceededError,
)
from src.domain.purchasing.ordering_ports import OrderingRepository
from src.domain.purchasing.ports import PurchaseRepository

logger = logging.getLogger(__name__)

# Calendar-month cap on urgent + critical order requests, per requester.
# Single source of truth for both enforcement and the quota endpoint.
URGENT_MONTHLY_LIMIT = 5

_URGENT_URGENCIES = ("urgent", "critical")


# Valid status transitions. Approval was removed 2026-05-04: submitting an
# order request is the request, the lab manager places it externally
# and marks it ordered when done. Side paths cover "won't fulfill" (cancelled)
# and "postponed / needs more info" (deferred).
_VALID_TRANSITIONS = {
    "submitted": {"ordered", "cancelled", "deferred"},
    "ordered":   {"received"},
    "received":  set(),
    "cancelled": set(),
    "deferred":  {"submitted", "ordered", "cancelled"},
}


class OrderingService:
    def __init__(
        self,
        repo: OrderingRepository,
        purchase_repo: PurchaseRepository,
        notification_service: NotificationService | None = None,
    ):
        self._repo = repo
        self._purchase_repo = purchase_repo
        self._notifications = notification_service

    async def create_request(
        self,
        requester_id: UUID,
        description: str,
        quantity: float,
        justification: str = "",
        urgency: str = "routine",
        part_id: UUID | None = None,
        supplier_part_id: UUID | None = None,
        funding_source_id: UUID | None = None,
        status: str = "submitted",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> OrderRequest:
        if urgency in _URGENT_URGENCIES:
            now = datetime.now(timezone.utc)
            used = await self._repo.count_urgent_in_month(
                requester_id, now.year, now.month
            )
            if used >= URGENT_MONTHLY_LIMIT:
                raise UrgentQuotaExceededError(used=used, limit=URGENT_MONTHLY_LIMIT)

        request = OrderRequest(
            requester_id=requester_id,
            part_id=part_id,
            supplier_part_id=supplier_part_id,
            description=description,
            quantity=quantity,
            justification=justification,
            urgency=urgency,
            funding_source_id=funding_source_id,
            status=status,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        created = await self._repo.create_request(request)
        if created.status == "submitted":
            await self._notify_admins_of_new_request(created)
        return created

    async def get_request(self, request_id: UUID) -> OrderRequest | None:
        return await self._repo.get_request(request_id)

    async def get_urgent_quota(self, requester_id: UUID) -> dict:
        """Return the current calendar-month urgent/critical request quota for a
        requester: limit, used, remaining, and the reset date (first day of next
        calendar month, ISO date)."""
        now = datetime.now(timezone.utc)
        used = await self._repo.count_urgent_in_month(requester_id, now.year, now.month)
        remaining = max(URGENT_MONTHLY_LIMIT - used, 0)
        if now.month == 12:
            resets_on = date(now.year + 1, 1, 1)
        else:
            resets_on = date(now.year, now.month + 1, 1)
        return {
            "limit": URGENT_MONTHLY_LIMIT,
            "used": used,
            "remaining": remaining,
            "resets_on": resets_on.isoformat(),
        }

    async def list_requests(
        self,
        status: str | None = None,
        requester_id: UUID | None = None,
        limit: int = 50,
    ) -> list[OrderRequest]:
        return await self._repo.list_requests(
            status=status, requester_id=requester_id, limit=limit,
        )

    async def update_request_status(
        self,
        request_id: UUID,
        new_status: str,
        comment: str = "",
        user_id: UUID | None = None,
        updated_by: str | None = None,
    ) -> OrderRequest:
        request = await self._repo.get_request(request_id)
        if request is None:
            raise OrderRequestNotFoundError(request_id)

        valid_next = _VALID_TRANSITIONS.get(request.status, set())
        if new_status not in valid_next:
            raise InvalidOrderStatusTransitionError(
                request_id, request.status, new_status,
            )

        request.status = new_status
        request.updated_at = datetime.now(timezone.utc)
        if updated_by is not None:
            request.updated_by = updated_by
        request = await self._repo.update_request(request)

        if comment and user_id is not None:
            await self.add_comment(
                request_id, user_id, comment,
                created_by=updated_by,
                updated_by=updated_by,
            )

        return request

    async def add_comment(
        self,
        request_id: UUID,
        user_id: UUID,
        comment: str,
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> OrderComment:
        request = await self._repo.get_request(request_id)
        if request is None:
            raise OrderRequestNotFoundError(request_id)

        order_comment = OrderComment(
            request_id=request_id,
            user_id=user_id,
            comment=comment,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._repo.add_comment(order_comment)

    async def get_comments(self, request_id: UUID) -> list[OrderComment]:
        return await self._repo.get_comments(request_id)

    async def convert_to_po(
        self,
        request_id: UUID,
        supplier_id: UUID,
        part_id: UUID,
        updated_by: str | None = None,
    ) -> PurchaseOrder:
        """Convert a submitted (or deferred) order request to a purchase order.

        Auto-generates reference as BB-PO-YYYY-NNNN and transitions the
        request to 'ordered'.
        """
        request = await self._repo.get_request(request_id)
        if request is None:
            raise OrderRequestNotFoundError(request_id)

        if "ordered" not in _VALID_TRANSITIONS.get(request.status, set()):
            raise InvalidOrderStatusTransitionError(
                request_id, request.status, "ordered",
            )

        now = datetime.now(timezone.utc)
        year = now.year
        seq = await self._repo.get_next_po_sequence(year)
        reference = f"BB-PO-{year}-{seq:04d}"

        po = PurchaseOrder(
            supplier_id=supplier_id,
            reference=reference,
            order_date=now,
            status="pending",
            notes=f"Created from order request. Justification: {request.justification}",
            created_by=updated_by,
            updated_by=updated_by,
        )
        po = await self._purchase_repo.create_purchase_order(po)

        po_line = POLine(
            purchase_order_id=po.id,
            part_id=part_id,
            quantity=int(request.quantity),
            price=Decimal("0"),
            notes=request.description,
            created_by=updated_by,
            updated_by=updated_by,
        )
        await self._purchase_repo.create_po_line(po_line)

        # Update request status to ordered and link to PO
        request.status = "ordered"
        request.purchase_order_id = po.id
        request.updated_at = now
        if updated_by is not None:
            request.updated_by = updated_by
        await self._repo.update_request(request)

        return po

    async def get_pending_requests(self) -> list[OrderRequest]:
        return await self._repo.list_requests(status="submitted")

    async def _notify_admins_of_new_request(self, request: OrderRequest) -> None:
        if self._notifications is None:
            return
        try:
            urgency_tag = f" [{request.urgency.upper()}]" if request.urgency != "routine" else ""
            title = f"New order request{urgency_tag}: {request.description[:60]}"
            message_parts = [f"Quantity: {request.quantity}"]
            if request.justification:
                message_parts.append(f"Justification: {request.justification[:200]}")
            await self._notifications.notify_admins(
                type="order_status",
                title=title,
                message="\n".join(message_parts),
                related_entity_type="order_request",
                related_entity_id=request.id,
            )
        except Exception:
            # Notification failure must not block order submission.
            logger.exception(
                "Failed to send admin notification for order request %s",
                request.id,
            )
