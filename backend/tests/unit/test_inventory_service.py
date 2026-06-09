from __future__ import annotations

from decimal import Decimal

import pytest
from uuid import uuid4

from src.domain.common.events import DomainEvent
from src.domain.inventory.entities import Part, StockItem, Location
from src.domain.inventory.entities import Category
from src.domain.inventory.errors import (
    CategoryNotEmptyError,
    CategoryNotFoundError,
    InsufficientStockError,
    PartNotFoundError,
)
from src.domain.inventory.services import InventoryService, LowStockAlert
from tests.fakes.inventory import InMemoryInventoryRepository, InMemoryLocationRepository
from tests.fakes.events import InMemoryEventBus


@pytest.fixture
def repo():
    return InMemoryInventoryRepository()


@pytest.fixture
def location_repo():
    return InMemoryLocationRepository()


@pytest.fixture
def event_bus():
    return InMemoryEventBus()


@pytest.fixture
def service(repo, location_repo, event_bus):
    return InventoryService(repo, location_repo, event_bus)


async def test_receive_stock_creates_stock_item_and_transaction(service, repo):
    part = Part(name="FBS", ipn="REA-0001")
    await repo.create_part(part)

    stock_item = await service.receive_stock(
        part_id=part.id,
        quantity=10,
        lot_number="LOT123",
        location_id=None,
        performed_by="ada",
    )

    assert stock_item.quantity == 10
    assert stock_item.lot_number == "LOT123"
    assert stock_item.part_id == part.id
    txns = await repo.get_transactions(stock_item_id=stock_item.id)
    assert len(txns) == 1
    assert txns[0].transaction_type == "received"
    assert txns[0].quantity == 10


async def test_receive_stock_fails_for_nonexistent_part(service):
    with pytest.raises(PartNotFoundError):
        await service.receive_stock(
            part_id=uuid4(),
            quantity=10,
            lot_number=None,
            location_id=None,
            performed_by="ada",
        )


async def test_deduct_stock_reduces_quantity(service, repo):
    part = Part(name="FBS", ipn="REA-0001", reorder_threshold=0)
    await repo.create_part(part)
    stock_item = await service.receive_stock(
        part_id=part.id, quantity=10, lot_number=None,
        location_id=None, performed_by="ada",
    )

    await service.deduct_stock(
        stock_item_id=stock_item.id,
        quantity=3,
        reason="Used in experiment",
        performed_by="grace",
    )

    updated = await repo.get_stock_item(stock_item.id)
    assert updated.quantity == 7


async def test_deduct_stock_fails_when_insufficient(service, repo):
    part = Part(name="FBS", ipn="REA-0001")
    await repo.create_part(part)
    stock_item = await service.receive_stock(
        part_id=part.id, quantity=5, lot_number=None,
        location_id=None, performed_by="ada",
    )

    with pytest.raises(InsufficientStockError):
        await service.deduct_stock(
            stock_item_id=stock_item.id,
            quantity=10,
            reason="Too much",
            performed_by="grace",
        )


async def test_deduct_stock_fires_low_stock_alert_when_below_threshold(
    service, repo, event_bus
):
    part = Part(name="FBS", ipn="REA-0001", reorder_threshold=5)
    await repo.create_part(part)
    stock_item = await service.receive_stock(
        part_id=part.id, quantity=10, lot_number=None,
        location_id=None, performed_by="ada",
    )

    await service.deduct_stock(
        stock_item_id=stock_item.id,
        quantity=7,
        reason="Experiment",
        performed_by="grace",
    )

    assert len(event_bus.published) == 1
    assert isinstance(event_bus.published[0], LowStockAlert)
    assert event_bus.published[0].part_id == part.id


async def test_deduct_stock_does_not_fire_alert_when_above_threshold(
    service, repo, event_bus
):
    part = Part(name="FBS", ipn="REA-0001", reorder_threshold=2)
    await repo.create_part(part)
    stock_item = await service.receive_stock(
        part_id=part.id, quantity=10, lot_number=None,
        location_id=None, performed_by="ada",
    )

    await service.deduct_stock(
        stock_item_id=stock_item.id,
        quantity=3,
        reason="Experiment",
        performed_by="grace",
    )

    assert len(event_bus.published) == 0


async def test_move_stock_updates_location(service, repo, location_repo):
    part = Part(name="FBS", ipn="REA-0001")
    await repo.create_part(part)
    loc1 = Location(name="Fridge 1", location_type="freezer")
    loc2 = Location(name="Fridge 2", location_type="freezer")
    await location_repo.create_location(loc1)
    await location_repo.create_location(loc2)

    stock_item = await service.receive_stock(
        part_id=part.id, quantity=10, lot_number=None,
        location_id=loc1.id, performed_by="ada",
    )

    await service.move_stock(
        stock_item_id=stock_item.id,
        new_location_id=loc2.id,
        performed_by="grace",
    )

    updated = await repo.get_stock_item(stock_item.id)
    assert updated.location_id == loc2.id


async def test_adjust_stock_creates_adjustment_transaction(service, repo):
    part = Part(name="FBS", ipn="REA-0001")
    await repo.create_part(part)
    stock_item = await service.receive_stock(
        part_id=part.id, quantity=10, lot_number=None,
        location_id=None, performed_by="ada",
    )

    await service.adjust_stock(
        stock_item_id=stock_item.id,
        new_quantity=8,
        reason="Physical count correction",
        performed_by="ada",
    )

    updated = await repo.get_stock_item(stock_item.id)
    assert updated.quantity == 8
    txns = await repo.get_transactions(stock_item_id=stock_item.id)
    adjustment_txns = [t for t in txns if t.transaction_type == "adjusted"]
    assert len(adjustment_txns) == 1
    assert adjustment_txns[0].quantity == -2


async def test_archive_part_soft_deletes(service, repo):
    part = Part(name="Old Reagent", ipn="REA-0099")
    await repo.create_part(part)

    await service.archive_part(part_id=part.id, performed_by="ada")

    updated = await repo.get_part(part.id)
    assert updated.is_archived is True


async def test_get_reorder_suggestions_returns_low_stock_parts(service, repo):
    part1 = Part(name="FBS", ipn="REA-0001", reorder_threshold=5)
    part2 = Part(name="DMEM", ipn="REA-0002", reorder_threshold=3)
    await repo.create_part(part1)
    await repo.create_part(part2)

    # part1: 3 in stock (below threshold of 5)
    await service.receive_stock(
        part_id=part1.id, quantity=3, lot_number=None,
        location_id=None, performed_by="ada",
    )
    # part2: 10 in stock (above threshold of 3)
    await service.receive_stock(
        part_id=part2.id, quantity=10, lot_number=None,
        location_id=None, performed_by="ada",
    )

    suggestions = await service.get_reorder_suggestions()
    assert len(suggestions) == 1
    assert suggestions[0]["part"].id == part1.id
    assert suggestions[0]["current_stock"] == 3
    assert "burn_rate_per_day" in suggestions[0]


# ---------------------------------------------------------------------------
# Category management tests
# ---------------------------------------------------------------------------


async def test_update_category_renames_category(service, repo):
    cat = Category(name="Reagents", description="Lab reagents")
    await repo.create_category(cat)

    updated = await service.update_category(cat.id, name="Chemicals")
    assert updated.name == "Chemicals"
    assert updated.description == "Lab reagents"


async def test_update_category_fails_for_nonexistent(service):
    with pytest.raises(CategoryNotFoundError):
        await service.update_category(uuid4(), name="Nope")


async def test_delete_category_succeeds_when_empty(service, repo):
    cat = Category(name="Empty")
    await repo.create_category(cat)

    await service.delete_category(cat.id)
    assert await repo.get_category(cat.id) is None


async def test_delete_category_fails_when_parts_exist(service, repo):
    cat = Category(name="Has Parts")
    await repo.create_category(cat)
    part = Part(name="FBS", ipn="REA-0001", category_id=cat.id)
    await repo.create_part(part)

    with pytest.raises(CategoryNotEmptyError) as exc_info:
        await service.delete_category(cat.id)
    assert exc_info.value.part_count == 1


async def test_delete_nonexistent_category_fails(service):
    with pytest.raises(CategoryNotFoundError):
        await service.delete_category(uuid4())


async def test_merge_categories_moves_parts_and_deletes_source(service, repo):
    source = Category(name="Old")
    target = Category(name="New")
    await repo.create_category(source)
    await repo.create_category(target)
    p1 = Part(name="A", ipn="A-001", category_id=source.id)
    p2 = Part(name="B", ipn="B-001", category_id=source.id)
    await repo.create_part(p1)
    await repo.create_part(p2)

    count = await service.merge_categories(source.id, target.id)
    assert count == 2
    assert await repo.get_category(source.id) is None
    for p in [p1, p2]:
        updated = await repo.get_part(p.id)
        assert updated.category_id == target.id


async def test_merge_into_nonexistent_target_fails(service, repo):
    source = Category(name="Source")
    await repo.create_category(source)

    with pytest.raises(CategoryNotFoundError):
        await service.merge_categories(source.id, uuid4())


async def test_merge_nonexistent_source_fails(service, repo):
    target = Category(name="Target")
    await repo.create_category(target)

    with pytest.raises(CategoryNotFoundError):
        await service.merge_categories(uuid4(), target.id)


async def test_merge_category_into_itself_fails(service, repo):
    cat = Category(name="Self")
    await repo.create_category(cat)

    with pytest.raises(ValueError, match="Cannot merge a category into itself"):
        await service.merge_categories(cat.id, cat.id)


# ---------------------------------------------------------------------------
# F-08-03 — batch reorder suggestions
# ---------------------------------------------------------------------------


async def test_get_reorder_suggestions_batches_stock_queries(service, repo):
    """get_reorder_suggestions uses get_stock_summary_for_parts (one batch call)
    rather than per-part get_current_stock + get_burn_rate round-trips."""
    part1 = Part(name="FBS", ipn="REA-BATCH-01", reorder_threshold=5)
    part2 = Part(name="DMEM", ipn="REA-BATCH-02", reorder_threshold=3)
    part3 = Part(name="PBS", ipn="REA-BATCH-03", reorder_threshold=2)
    await repo.create_part(part1)
    await repo.create_part(part2)
    await repo.create_part(part3)

    # part1: 3 in stock (below threshold of 5) → included
    await service.receive_stock(
        part_id=part1.id, quantity=3, lot_number=None,
        location_id=None, performed_by="ada",
    )
    # part2: 10 in stock (above threshold of 3) → excluded
    await service.receive_stock(
        part_id=part2.id, quantity=10, lot_number=None,
        location_id=None, performed_by="ada",
    )
    # part3: 1 in stock (below threshold of 2) → included
    await service.receive_stock(
        part_id=part3.id, quantity=1, lot_number=None,
        location_id=None, performed_by="ada",
    )

    # Track calls to verify batching
    calls: list[list] = []
    original = repo.get_stock_summary_for_parts

    async def tracking_batch(part_ids, **kwargs):
        calls.append(list(part_ids))
        return await original(part_ids, **kwargs)

    repo.get_stock_summary_for_parts = tracking_batch

    suggestions = await service.get_reorder_suggestions()

    # Exactly one batch call regardless of number of threshold parts
    assert len(calls) == 1, f"Expected 1 batch call, got {len(calls)}"

    part_ids_in_suggestions = {s["part"].id for s in suggestions}
    assert part1.id in part_ids_in_suggestions
    assert part3.id in part_ids_in_suggestions
    assert part2.id not in part_ids_in_suggestions

    assert next(s for s in suggestions if s["part"].id == part1.id)["current_stock"] == 3
    assert next(s for s in suggestions if s["part"].id == part3.id)["current_stock"] == 1


async def test_get_reorder_suggestions_returns_empty_when_no_threshold_parts(service, repo):
    part = Part(name="NaCl", ipn="CHM-NOTHRESH-01", reorder_threshold=0)
    await repo.create_part(part)
    await service.receive_stock(
        part_id=part.id, quantity=1, lot_number=None,
        location_id=None, performed_by="ada",
    )

    suggestions = await service.get_reorder_suggestions()
    assert suggestions == []


async def test_get_stock_summary_for_parts_returns_correct_values(repo):
    """Direct fake test: stock summary returns correct current_stock and burn_rate."""
    part = Part(name="Trypsin", ipn="ENZ-0001", reorder_threshold=2)
    await repo.create_part(part)

    stock_item = StockItem(part_id=part.id, quantity=10)
    await repo.create_stock_item(stock_item)

    from src.domain.inventory.entities import StockTransaction
    from datetime import datetime, timezone

    # Record a "consumed" transaction of 9 units (negative quantity in transaction)
    txn = StockTransaction(
        stock_item_id=stock_item.id,
        transaction_type="consumed",
        quantity=-9,
        reason="experiment",
        performed_by="ada",
        created_at=datetime.now(timezone.utc),
    )
    await repo.add_transaction(txn)

    summary = await repo.get_stock_summary_for_parts([part.id])
    assert part.id in summary
    assert summary[part.id]["current_stock"] == 10
    # burn_rate = 9 consumed / 90 days = 0.1/day
    assert abs(summary[part.id]["burn_rate_per_day"] - 0.1) < 1e-6


async def test_get_part_count_by_category(service, repo):
    cat = Category(name="Reagents")
    await repo.create_category(cat)
    await repo.create_part(Part(name="A", ipn="A-001", category_id=cat.id))
    await repo.create_part(Part(name="B", ipn="B-001", category_id=cat.id))

    count = await service.get_part_count_by_category(cat.id)
    assert count == 2


async def test_merge_reparents_child_categories(service, repo):
    source = Category(name="Source")
    target = Category(name="Target")
    child = Category(name="Child", parent_id=source.id)
    await repo.create_category(source)
    await repo.create_category(target)
    await repo.create_category(child)

    await service.merge_categories(source.id, target.id)

    updated_child = await repo.get_category(child.id)
    assert updated_child.parent_id == target.id
    assert await repo.get_category(source.id) is None


# ---------------------------------------------------------------------------
# F-08-06 — Decimal quantity / reorder_threshold
# ---------------------------------------------------------------------------


async def test_receive_stock_quantity_is_decimal(service, repo):
    part = Part(name="FBS", ipn="DEC-0001")
    await repo.create_part(part)

    stock_item = await service.receive_stock(
        part_id=part.id,
        quantity=Decimal("18.5"),
        lot_number=None,
        location_id=None,
        performed_by="ada",
    )

    assert isinstance(stock_item.quantity, Decimal)
    assert stock_item.quantity == Decimal("18.5")


async def test_deduct_stock_uses_exact_decimal_arithmetic(service, repo):
    """Regression for the float bug: 0.3 - 0.1 - 0.1 as float != 0.1."""
    part = Part(name="FBS", ipn="DEC-0002")
    await repo.create_part(part)
    stock_item = await service.receive_stock(
        part_id=part.id, quantity=Decimal("0.3"), lot_number=None,
        location_id=None, performed_by="ada",
    )

    await service.deduct_stock(
        stock_item_id=stock_item.id, quantity=Decimal("0.1"),
        reason="x", performed_by="grace",
    )
    await service.deduct_stock(
        stock_item_id=stock_item.id, quantity=Decimal("0.1"),
        reason="x", performed_by="grace",
    )

    updated = await repo.get_stock_item(stock_item.id)
    assert updated.quantity == Decimal("0.1")
    assert isinstance(updated.quantity, Decimal)


async def test_deduct_more_than_available_raises_insufficient(service, repo):
    part = Part(name="FBS", ipn="DEC-0003")
    await repo.create_part(part)
    stock_item = await service.receive_stock(
        part_id=part.id, quantity=Decimal("3"), lot_number=None,
        location_id=None, performed_by="ada",
    )

    with pytest.raises(InsufficientStockError) as exc_info:
        await service.deduct_stock(
            stock_item_id=stock_item.id, quantity=Decimal("5"),
            reason="too much", performed_by="grace",
        )
    assert exc_info.value.available == Decimal("3")


async def test_deduct_to_zero_sets_status_depleted(service, repo):
    part = Part(name="FBS", ipn="DEC-0004")
    await repo.create_part(part)
    stock_item = await service.receive_stock(
        part_id=part.id, quantity=Decimal("2.5"), lot_number=None,
        location_id=None, performed_by="ada",
    )

    await service.deduct_stock(
        stock_item_id=stock_item.id, quantity=Decimal("2.5"),
        reason="all of it", performed_by="grace",
    )

    updated = await repo.get_stock_item(stock_item.id)
    assert updated.quantity == Decimal("0")
    assert updated.status == "depleted"


async def test_adjust_stock_records_decimal_delta(service, repo):
    part = Part(name="FBS", ipn="DEC-0005")
    await repo.create_part(part)
    stock_item = await service.receive_stock(
        part_id=part.id, quantity=Decimal("10"), lot_number=None,
        location_id=None, performed_by="ada",
    )

    await service.adjust_stock(
        stock_item_id=stock_item.id, new_quantity=Decimal("2.5"),
        reason="recount", performed_by="ada",
    )

    txns = await repo.get_transactions(stock_item_id=stock_item.id)
    adj = [t for t in txns if t.transaction_type == "adjusted"]
    assert len(adj) == 1
    assert adj[0].quantity == Decimal("-7.5")
    assert isinstance(adj[0].quantity, Decimal)


async def test_low_stock_alert_fires_with_decimal_threshold(service, repo, event_bus):
    part = Part(name="FBS", ipn="DEC-0006", reorder_threshold=Decimal("5"))
    await repo.create_part(part)
    stock_item = await service.receive_stock(
        part_id=part.id, quantity=Decimal("10"), lot_number=None,
        location_id=None, performed_by="ada",
    )

    await service.deduct_stock(
        stock_item_id=stock_item.id, quantity=Decimal("6"),
        reason="experiment", performed_by="grace",
    )

    assert len(event_bus.published) == 1
    alert = event_bus.published[0]
    assert isinstance(alert, LowStockAlert)
    assert alert.threshold == Decimal("5")
    assert isinstance(alert.current_stock, Decimal)


async def test_get_current_stock_returns_decimal(service, repo):
    part = Part(name="FBS", ipn="DEC-0007")
    await repo.create_part(part)
    await service.receive_stock(
        part_id=part.id, quantity=Decimal("1.5"), lot_number=None,
        location_id=None, performed_by="ada",
    )

    total = await service.get_current_stock(part.id)
    assert isinstance(total, Decimal)
    assert total == Decimal("1.5")


async def test_get_current_stock_empty_part_returns_decimal_zero(service, repo):
    part = Part(name="FBS", ipn="DEC-0008")
    await repo.create_part(part)

    total = await service.get_current_stock(part.id)
    assert total == Decimal("0")
    assert isinstance(total, Decimal)
