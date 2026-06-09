"""Unit tests for F-08-02: LowStockAlert → admin in-app notification.

These tests exercise the handler directly (synthesised event) and also via the
full InventoryService + InMemoryEventBus path.
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from uuid import uuid4

from src.adapters.in_memory_event_bus import InMemoryEventBus
from src.domain.inventory.entities import Part, StockItem
from src.domain.inventory.services import InventoryService, LowStockAlert
from src.domain.notifications.low_stock_handler import LowStockNotificationHandler
from src.domain.notifications.services import NotificationService
from tests.fakes.inventory import InMemoryInventoryRepository, InMemoryLocationRepository
from tests.fakes.notifications import InMemoryNotificationRepository


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_notification_service(
    admin_ids: list, extra_user_ids: list | None = None
) -> tuple[NotificationService, InMemoryNotificationRepository]:
    repo = InMemoryNotificationRepository()
    repo.seed_admins(admin_ids)
    if extra_user_ids:
        repo.seed_users(extra_user_ids)
    svc = NotificationService(repo, ws_push=None, telegram_service=None)
    return svc, repo


def _make_inventory_service(
    notification_svc: NotificationService,
) -> InventoryService:
    inv_repo = InMemoryInventoryRepository()
    loc_repo = InMemoryLocationRepository()
    bus = InMemoryEventBus()
    handler = LowStockNotificationHandler(notification_svc)
    bus.subscribe(LowStockAlert, handler.on_low_stock)
    return InventoryService(inv_repo, loc_repo, bus), inv_repo


# ---------------------------------------------------------------------------
# Handler-level tests (synthesised event)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_handler_notifies_admin_on_low_stock_event():
    """Calling the handler with a synthesised event creates a notification for the admin."""
    admin_id = uuid4()
    notification_svc, repo = _make_notification_service([admin_id])
    handler = LowStockNotificationHandler(notification_svc)

    part_id = uuid4()
    event = LowStockAlert(
        part_id=part_id,
        part_name="FBS",
        current_stock=2.0,
        threshold=5.0,
    )
    await handler.on_low_stock(event)

    notifications = list(repo._notifications.values())
    assert len(notifications) == 1
    n = notifications[0]
    assert n.user_id == admin_id
    assert n.type == "low_stock"
    assert "FBS" in n.title
    assert str(part_id) == str(n.related_entity_id)
    assert n.related_entity_type == "part"


@pytest.mark.asyncio
async def test_handler_does_not_notify_non_admin():
    """Lab members (non-admin users) do NOT receive low_stock notifications."""
    admin_id = uuid4()
    lab_member_id = uuid4()
    notification_svc, repo = _make_notification_service(
        admin_ids=[admin_id],
        extra_user_ids=[lab_member_id],
    )
    handler = LowStockNotificationHandler(notification_svc)

    part_id = uuid4()
    await handler.on_low_stock(
        LowStockAlert(
            part_id=part_id,
            part_name="OptiMEM",
            current_stock=0.5,
            threshold=1.0,
        )
    )

    # Only 1 notification, for the admin
    notifications = list(repo._notifications.values())
    assert len(notifications) == 1
    assert notifications[0].user_id == admin_id

    # Explicitly confirm lab member has none
    member_notes = [n for n in notifications if n.user_id == lab_member_id]
    assert member_notes == []


@pytest.mark.asyncio
async def test_handler_notifies_multiple_admins():
    """All admin users receive the notification."""
    admin1, admin2, admin3 = uuid4(), uuid4(), uuid4()
    notification_svc, repo = _make_notification_service([admin1, admin2, admin3])
    handler = LowStockNotificationHandler(notification_svc)

    await handler.on_low_stock(
        LowStockAlert(
            part_id=uuid4(),
            part_name="PEI",
            current_stock=1.0,
            threshold=2.0,
        )
    )

    admin_notified = {n.user_id for n in repo._notifications.values()}
    assert admin_notified == {admin1, admin2, admin3}


@pytest.mark.asyncio
async def test_handler_no_admins_no_notifications():
    """When there are no admin users, no notifications are created (no crash)."""
    notification_svc, repo = _make_notification_service(admin_ids=[])
    handler = LowStockNotificationHandler(notification_svc)

    await handler.on_low_stock(
        LowStockAlert(
            part_id=uuid4(),
            part_name="DME",
            current_stock=0.0,
            threshold=1.0,
        )
    )

    assert len(repo._notifications) == 0


# ---------------------------------------------------------------------------
# Full-path tests: InventoryService deduction fires event → notification
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_deduct_below_threshold_creates_low_stock_notification():
    """Deducting stock below the reorder threshold fires LowStockAlert and creates a notification."""
    admin_id = uuid4()
    notification_svc, repo = _make_notification_service([admin_id])
    inv_svc, inv_repo = _make_inventory_service(notification_svc)

    # Create a part with a reorder threshold of 10
    part = Part(name="FBS", reorder_threshold=Decimal("10"))
    await inv_repo.create_part(part)

    # Receive 20 units
    stock_item = StockItem(part_id=part.id, quantity=Decimal("20"))
    await inv_repo.create_stock_item(stock_item)

    # Deduct 15 → leaves 5, which is below threshold of 10
    await inv_svc.deduct_stock(
        stock_item_id=stock_item.id,
        quantity=Decimal("15"),
        reason="experiment",
        performed_by="grace",
    )

    notifications = list(repo._notifications.values())
    assert len(notifications) == 1
    n = notifications[0]
    assert n.user_id == admin_id
    assert n.type == "low_stock"
    assert part.name in n.title
    assert str(part.id) == str(n.related_entity_id)


@pytest.mark.asyncio
async def test_deduct_above_threshold_does_not_create_notification():
    """Deducting stock that stays above the reorder threshold produces no notification."""
    admin_id = uuid4()
    notification_svc, repo = _make_notification_service([admin_id])
    inv_svc, inv_repo = _make_inventory_service(notification_svc)

    part = Part(name="Trypan Blue", reorder_threshold=Decimal("5"))
    await inv_repo.create_part(part)

    stock_item = StockItem(part_id=part.id, quantity=Decimal("50"))
    await inv_repo.create_stock_item(stock_item)

    # Deduct 5 → leaves 45, well above threshold of 5
    await inv_svc.deduct_stock(
        stock_item_id=stock_item.id,
        quantity=Decimal("5"),
        reason="used in assay",
        performed_by="katherine",
    )

    assert len(repo._notifications) == 0


@pytest.mark.asyncio
async def test_deduct_no_threshold_set_does_not_create_notification():
    """Parts with no reorder threshold (0) never fire the alert."""
    admin_id = uuid4()
    notification_svc, repo = _make_notification_service([admin_id])
    inv_svc, inv_repo = _make_inventory_service(notification_svc)

    part = Part(name="DMSO", reorder_threshold=Decimal("0"))  # No threshold
    await inv_repo.create_part(part)

    stock_item = StockItem(part_id=part.id, quantity=Decimal("10"))
    await inv_repo.create_stock_item(stock_item)

    await inv_svc.deduct_stock(
        stock_item_id=stock_item.id,
        quantity=Decimal("9.9"),
        reason="used",
        performed_by="ada",
    )

    assert len(repo._notifications) == 0
