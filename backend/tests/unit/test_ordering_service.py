from __future__ import annotations

import pytest
from uuid import uuid4

from src.domain.notifications.services import NotificationService
from src.domain.purchasing.entities import Supplier
from src.domain.purchasing.errors import (
    InvalidOrderStatusTransitionError,
    OrderRequestNotFoundError,
    UrgentQuotaExceededError,
)
from src.domain.purchasing.ordering_service import (
    URGENT_MONTHLY_LIMIT,
    OrderingService,
)
from tests.fakes.notifications import InMemoryNotificationRepository
from tests.fakes.ordering import InMemoryOrderingRepository
from tests.fakes.purchasing import InMemoryPurchaseRepository


@pytest.fixture
def ordering_repo():
    return InMemoryOrderingRepository()


@pytest.fixture
def purchase_repo():
    return InMemoryPurchaseRepository()


@pytest.fixture
def notification_repo():
    return InMemoryNotificationRepository()


@pytest.fixture
def notification_service(notification_repo):
    return NotificationService(notification_repo)


@pytest.fixture
def service(ordering_repo, purchase_repo, notification_service):
    return OrderingService(ordering_repo, purchase_repo, notification_service)


async def test_create_request(service, ordering_repo):
    requester_id = uuid4()
    request = await service.create_request(
        requester_id=requester_id,
        description="Need more PEI",
        quantity=5,
        justification="Running low",
        urgency="routine",
    )

    assert request.description == "Need more PEI"
    assert request.quantity == 5
    assert request.status == "submitted"
    assert request.requester_id == requester_id

    stored = await ordering_repo.get_request(request.id)
    assert stored is not None


async def test_create_request_with_part_id(service):
    part_id = uuid4()
    request = await service.create_request(
        requester_id=uuid4(),
        description="PEI",
        quantity=5,
        part_id=part_id,
    )

    assert request.part_id == part_id


async def test_create_request_notifies_admins(
    service, notification_repo,
):
    admin_id = uuid4()
    notification_repo.seed_admins([admin_id])

    await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        urgency="urgent",
    )

    sent, _ = await notification_repo.list_for_user(admin_id)
    assert len(sent) == 1
    assert "order request" in sent[0].title.lower()
    assert "URGENT" in sent[0].title  # urgency tag for non-routine
    assert sent[0].related_entity_type == "order_request"


async def test_create_request_routine_omits_urgency_tag(
    service, notification_repo,
):
    admin_id = uuid4()
    notification_repo.seed_admins([admin_id])

    await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        urgency="routine",
    )

    sent, _ = await notification_repo.list_for_user(admin_id)
    assert len(sent) == 1
    # Routine requests don't shout in the title
    assert "[" not in sent[0].title


async def test_submitted_to_ordered(service):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    updated = await service.update_request_status(request.id, "ordered")
    assert updated.status == "ordered"


async def test_submitted_to_cancelled(service):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    updated = await service.update_request_status(request.id, "cancelled")
    assert updated.status == "cancelled"


async def test_submitted_to_deferred(service):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    updated = await service.update_request_status(request.id, "deferred")
    assert updated.status == "deferred"


async def test_deferred_back_to_submitted(service):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    await service.update_request_status(request.id, "deferred")
    updated = await service.update_request_status(request.id, "submitted")
    assert updated.status == "submitted"


async def test_deferred_to_ordered(service):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    await service.update_request_status(request.id, "deferred")
    updated = await service.update_request_status(request.id, "ordered")
    assert updated.status == "ordered"


async def test_ordered_to_received(service):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    await service.update_request_status(request.id, "ordered")
    updated = await service.update_request_status(request.id, "received")
    assert updated.status == "received"


async def test_invalid_status_transition_raises(service):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    # submitted → received is not allowed (must go through ordered)
    with pytest.raises(InvalidOrderStatusTransitionError):
        await service.update_request_status(request.id, "received")


async def test_received_is_terminal(service):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    await service.update_request_status(request.id, "ordered")
    await service.update_request_status(request.id, "received")
    with pytest.raises(InvalidOrderStatusTransitionError):
        await service.update_request_status(request.id, "ordered")


async def test_cancelled_is_terminal(service):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    await service.update_request_status(request.id, "cancelled")
    with pytest.raises(InvalidOrderStatusTransitionError):
        await service.update_request_status(request.id, "submitted")


async def test_update_nonexistent_request_raises(service):
    with pytest.raises(OrderRequestNotFoundError):
        await service.update_request_status(uuid4(), "ordered")


async def test_add_comment(service, ordering_repo):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )

    user_id = uuid4()
    comment = await service.add_comment(request.id, user_id, "Looks good")

    assert comment.comment == "Looks good"
    assert comment.user_id == user_id

    comments = await service.get_comments(request.id)
    assert len(comments) == 1


async def test_add_comment_nonexistent_request_raises(service):
    with pytest.raises(OrderRequestNotFoundError):
        await service.add_comment(uuid4(), uuid4(), "test")


async def test_update_status_with_comment(service, ordering_repo):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )

    user_id = uuid4()
    await service.update_request_status(
        request.id, "deferred", comment="Need more justification", user_id=user_id,
    )

    comments = await service.get_comments(request.id)
    assert len(comments) == 1
    assert comments[0].comment == "Need more justification"


async def test_convert_to_po_from_submitted(service, purchase_repo):
    supplier = Supplier(name="Thermo Fisher")
    await purchase_repo.create_supplier(supplier)

    part_id = uuid4()
    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        justification="Running low on stock",
    )

    po = await service.convert_to_po(
        request_id=request.id,
        supplier_id=supplier.id,
        part_id=part_id,
    )

    assert po.reference.startswith("BB-PO-")
    assert po.supplier_id == supplier.id
    assert po.status == "pending"

    updated_request = await service.get_request(request.id)
    assert updated_request.status == "ordered"
    assert updated_request.purchase_order_id == po.id

    lines = await purchase_repo.get_po_lines(po.id)
    assert len(lines) == 1
    assert lines[0].quantity == 5


async def test_convert_to_po_from_deferred(service, purchase_repo):
    supplier = Supplier(name="Thermo Fisher")
    await purchase_repo.create_supplier(supplier)

    part_id = uuid4()
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    await service.update_request_status(request.id, "deferred")

    po = await service.convert_to_po(
        request_id=request.id,
        supplier_id=supplier.id,
        part_id=part_id,
    )
    assert po.reference.startswith("BB-PO-")

    updated_request = await service.get_request(request.id)
    assert updated_request.status == "ordered"


async def test_convert_to_po_fails_from_terminal_state(service, purchase_repo):
    request = await service.create_request(
        requester_id=uuid4(), description="Need PEI", quantity=5,
    )
    await service.update_request_status(request.id, "cancelled")

    with pytest.raises(InvalidOrderStatusTransitionError):
        await service.convert_to_po(request.id, uuid4(), uuid4())


async def test_convert_to_po_fails_if_not_found(service):
    with pytest.raises(OrderRequestNotFoundError):
        await service.convert_to_po(uuid4(), uuid4(), uuid4())


async def test_get_pending_requests(service):
    r1 = await service.create_request(
        requester_id=uuid4(), description="A", quantity=1,
    )
    r2 = await service.create_request(
        requester_id=uuid4(), description="B", quantity=2,
    )
    # r1 stays submitted (default), r2 gets cancelled
    await service.update_request_status(r2.id, "cancelled")

    pending = await service.get_pending_requests()
    assert len(pending) == 1
    assert pending[0].id == r1.id


async def test_list_requests_filter_by_requester(service):
    requester_id = uuid4()
    await service.create_request(
        requester_id=requester_id, description="A", quantity=1,
    )
    await service.create_request(
        requester_id=uuid4(), description="B", quantity=2,
    )

    results = await service.list_requests(requester_id=requester_id)
    assert len(results) == 1
    assert results[0].requester_id == requester_id


async def test_create_request_without_notification_service():
    """OrderingService still works when no NotificationService is wired."""
    repo = InMemoryOrderingRepository()
    purchase_repo = InMemoryPurchaseRepository()
    svc = OrderingService(repo, purchase_repo, notification_service=None)

    request = await svc.create_request(
        requester_id=uuid4(), description="PEI", quantity=5,
    )
    assert request.status == "submitted"


# ---------------------------------------------------------------------------
# F-15-01 — created_by / updated_by audit-field population
# ---------------------------------------------------------------------------


async def test_create_request_populates_audit_fields(service):
    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        created_by="user-1",
        updated_by="user-1",
    )

    assert request.created_by == "user-1"
    assert request.updated_by == "user-1"


async def test_create_request_defaults_updated_by_to_created_by(service):
    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        created_by="user-2",
    )

    assert request.created_by == "user-2"
    assert request.updated_by == "user-2"


async def test_add_comment_populates_audit_fields(service):
    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        created_by="user-1",
    )

    comment = await service.add_comment(
        request.id,
        uuid4(),
        "Looks good",
        created_by="user-3",
        updated_by="user-3",
    )

    assert comment.created_by == "user-3"
    assert comment.updated_by == "user-3"


async def test_add_comment_defaults_updated_by_to_created_by(service):
    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        created_by="user-1",
    )

    comment = await service.add_comment(
        request.id,
        uuid4(),
        "Looks good",
        created_by="user-3",
    )

    assert comment.created_by == "user-3"
    assert comment.updated_by == "user-3"


async def test_update_request_status_rewrites_updated_by(service):
    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        created_by="user-1",
    )
    assert request.updated_by == "user-1"

    updated = await service.update_request_status(
        request.id, "ordered", updated_by="user-2",
    )

    assert updated.created_by == "user-1"  # untouched
    assert updated.updated_by == "user-2"  # rewritten by transition actor


async def test_mark_cancelled_rewrites_updated_by(service):
    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        created_by="user-1",
    )

    updated = await service.update_request_status(
        request.id, "cancelled", updated_by="user-9",
    )

    assert updated.updated_by == "user-9"


async def test_mark_deferred_rewrites_updated_by(service):
    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        created_by="user-1",
    )

    updated = await service.update_request_status(
        request.id, "deferred", updated_by="user-9",
    )

    assert updated.updated_by == "user-9"


async def test_mark_received_rewrites_updated_by(service):
    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        created_by="user-1",
    )
    await service.update_request_status(request.id, "ordered", updated_by="user-2")

    updated = await service.update_request_status(
        request.id, "received", updated_by="user-3",
    )

    assert updated.updated_by == "user-3"


async def test_convert_to_po_rewrites_updated_by_on_request(service, purchase_repo):
    supplier = Supplier(name="Thermo Fisher")
    await purchase_repo.create_supplier(supplier)

    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        created_by="user-1",
    )

    await service.convert_to_po(
        request_id=request.id,
        supplier_id=supplier.id,
        part_id=uuid4(),
        updated_by="user-5",
    )

    refetched = await service.get_request(request.id)
    assert refetched.status == "ordered"
    assert refetched.updated_by == "user-5"


# ---------------------------------------------------------------------------
# B1 — Urgent/critical monthly quota
# ---------------------------------------------------------------------------


async def test_urgent_quota_limit_is_five():
    assert URGENT_MONTHLY_LIMIT == 5


async def test_count_urgent_in_month_counts_urgent_and_critical(ordering_repo):
    requester_id = uuid4()
    from datetime import datetime, timezone

    from src.domain.purchasing.entities import OrderRequest

    for urgency in ["urgent", "critical", "urgent", "routine"]:
        req = OrderRequest(
            requester_id=requester_id,
            description="x",
            quantity=1,
            urgency=urgency,
            created_at=datetime(2026, 5, 10, tzinfo=timezone.utc),
        )
        ordering_repo.requests[req.id] = req

    count = await ordering_repo.count_urgent_in_month(requester_id, 2026, 5)
    assert count == 3  # urgent + critical + urgent (routine excluded)


async def test_count_urgent_in_month_scopes_to_requester(ordering_repo):
    from datetime import datetime, timezone

    from src.domain.purchasing.entities import OrderRequest

    me = uuid4()
    other = uuid4()
    for owner in [me, me, other]:
        req = OrderRequest(
            requester_id=owner,
            description="x",
            quantity=1,
            urgency="urgent",
            created_at=datetime(2026, 5, 10, tzinfo=timezone.utc),
        )
        ordering_repo.requests[req.id] = req

    assert await ordering_repo.count_urgent_in_month(me, 2026, 5) == 2
    assert await ordering_repo.count_urgent_in_month(other, 2026, 5) == 1


async def test_count_urgent_in_month_scopes_to_calendar_month(ordering_repo):
    from datetime import datetime, timezone

    from src.domain.purchasing.entities import OrderRequest

    requester_id = uuid4()
    dates = [
        datetime(2026, 5, 1, tzinfo=timezone.utc),
        datetime(2026, 5, 31, tzinfo=timezone.utc),
        datetime(2026, 4, 30, tzinfo=timezone.utc),
        datetime(2026, 6, 1, tzinfo=timezone.utc),
    ]
    for created in dates:
        req = OrderRequest(
            requester_id=requester_id,
            description="x",
            quantity=1,
            urgency="urgent",
            created_at=created,
        )
        ordering_repo.requests[req.id] = req

    assert await ordering_repo.count_urgent_in_month(requester_id, 2026, 5) == 2


async def test_create_urgent_request_succeeds_under_limit(service):
    requester_id = uuid4()
    for _ in range(URGENT_MONTHLY_LIMIT - 1):
        await service.create_request(
            requester_id=requester_id,
            description="x",
            quantity=1,
            urgency="urgent",
        )
    # The fifth (== limit) still succeeds because the count before it is 4.
    request = await service.create_request(
        requester_id=requester_id,
        description="x",
        quantity=1,
        urgency="critical",
    )
    assert request.urgency == "critical"


async def test_create_urgent_request_blocked_at_limit(service):
    requester_id = uuid4()
    for _ in range(URGENT_MONTHLY_LIMIT):
        await service.create_request(
            requester_id=requester_id,
            description="x",
            quantity=1,
            urgency="urgent",
        )
    with pytest.raises(UrgentQuotaExceededError) as exc:
        await service.create_request(
            requester_id=requester_id,
            description="x",
            quantity=1,
            urgency="urgent",
        )
    assert exc.value.used == URGENT_MONTHLY_LIMIT
    assert exc.value.limit == URGENT_MONTHLY_LIMIT


async def test_critical_counts_toward_urgent_quota(service):
    requester_id = uuid4()
    for _ in range(URGENT_MONTHLY_LIMIT):
        await service.create_request(
            requester_id=requester_id,
            description="x",
            quantity=1,
            urgency="critical",
        )
    with pytest.raises(UrgentQuotaExceededError):
        await service.create_request(
            requester_id=requester_id,
            description="x",
            quantity=1,
            urgency="urgent",
        )


async def test_routine_requests_not_limited(service):
    requester_id = uuid4()
    for _ in range(URGENT_MONTHLY_LIMIT + 3):
        request = await service.create_request(
            requester_id=requester_id,
            description="x",
            quantity=1,
            urgency="routine",
        )
    assert request.urgency == "routine"


async def test_quota_scoped_per_requester(service):
    a = uuid4()
    b = uuid4()
    for _ in range(URGENT_MONTHLY_LIMIT):
        await service.create_request(
            requester_id=a, description="x", quantity=1, urgency="urgent",
        )
    # A different requester is unaffected.
    request = await service.create_request(
        requester_id=b, description="x", quantity=1, urgency="urgent",
    )
    assert request.urgency == "urgent"


async def test_get_urgent_quota_reports_usage(service):
    requester_id = uuid4()
    for _ in range(2):
        await service.create_request(
            requester_id=requester_id, description="x", quantity=1, urgency="urgent",
        )
    quota = await service.get_urgent_quota(requester_id)
    assert quota["limit"] == URGENT_MONTHLY_LIMIT
    assert quota["used"] == 2
    assert quota["remaining"] == URGENT_MONTHLY_LIMIT - 2
    # resets_on is the first day of next month (ISO date string)
    assert "resets_on" in quota


async def test_update_status_with_comment_audits_both(service):
    """The comment carved out of a status transition gets the actor too."""
    request = await service.create_request(
        requester_id=uuid4(),
        description="Need PEI",
        quantity=5,
        created_by="user-1",
    )

    user_id = uuid4()
    await service.update_request_status(
        request.id,
        "deferred",
        comment="Need more justification",
        user_id=user_id,
        updated_by="user-9",
    )

    refetched = await service.get_request(request.id)
    assert refetched.updated_by == "user-9"

    comments = await service.get_comments(request.id)
    assert len(comments) == 1
    assert comments[0].created_by == "user-9"
    assert comments[0].updated_by == "user-9"
