from __future__ import annotations

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from src.domain.common.events import DomainEvent, EventBus
from src.domain.inventory.entities import Part, StockItem, StockTransaction
from src.domain.inventory.services import InventoryService
from tests.fakes.inventory import InMemoryInventoryRepository, InMemoryLocationRepository


class NoOpEventBus(EventBus):
    async def publish(self, event: DomainEvent) -> None:
        pass


@pytest.fixture
def repo():
    return InMemoryInventoryRepository()


@pytest.fixture
def location_repo():
    return InMemoryLocationRepository()


@pytest.fixture
def service(repo, location_repo):
    return InventoryService(repo, location_repo, NoOpEventBus())


@pytest.mark.asyncio
async def test_get_burn_rate_with_consumption(repo, service):
    part = Part(name="PEI", reorder_threshold=5)
    await repo.create_part(part)

    stock = StockItem(part_id=part.id, quantity=100)
    await repo.create_stock_item(stock)

    # Add consumption transactions
    for i in range(10):
        txn = StockTransaction(
            stock_item_id=stock.id,
            transaction_type="consumed",
            quantity=-5,
            reason="experiment",
            created_at=datetime.now(timezone.utc) - timedelta(days=i),
        )
        repo.transactions.append(txn)

    result = await service.get_burn_rate(part.id, trailing_days=90)
    assert result["part_id"] == part.id
    assert result["total_consumed"] == 50
    assert result["burn_rate_per_day"] > 0
    assert result["projected_stockout_date"] is not None


@pytest.mark.asyncio
async def test_get_burn_rate_no_consumption(repo, service):
    part = Part(name="Unused Reagent")
    await repo.create_part(part)

    stock = StockItem(part_id=part.id, quantity=50)
    await repo.create_stock_item(stock)

    result = await service.get_burn_rate(part.id)
    assert result["total_consumed"] == 0
    assert result["burn_rate_per_day"] == 0
    assert result["projected_stockout_date"] is None


@pytest.mark.asyncio
async def test_get_expiring_items(repo, service):
    part = Part(name="FBS")
    await repo.create_part(part)

    # Expiring soon
    expiring = StockItem(
        part_id=part.id,
        quantity=10,
        expiry_date=datetime.now(timezone.utc) + timedelta(days=10),
    )
    await repo.create_stock_item(expiring)

    # Not expiring
    good = StockItem(
        part_id=part.id,
        quantity=10,
        expiry_date=datetime.now(timezone.utc) + timedelta(days=60),
    )
    await repo.create_stock_item(good)

    # No expiry date
    no_date = StockItem(part_id=part.id, quantity=10)
    await repo.create_stock_item(no_date)

    items = await service.get_expiring_items(within_days=30)
    assert len(items) == 1
    assert items[0].id == expiring.id


@pytest.mark.asyncio
async def test_get_expiring_items_excludes_depleted(repo, service):
    part = Part(name="Buffer")
    await repo.create_part(part)

    depleted = StockItem(
        part_id=part.id,
        quantity=0,
        status="depleted",
        expiry_date=datetime.now(timezone.utc) + timedelta(days=5),
    )
    await repo.create_stock_item(depleted)

    items = await service.get_expiring_items(within_days=30)
    assert len(items) == 0


@pytest.mark.asyncio
async def test_get_reorder_suggestions_includes_burn_rate(repo, service):
    part = Part(name="PEI", reorder_threshold=20)
    await repo.create_part(part)

    stock = StockItem(part_id=part.id, quantity=10)
    await repo.create_stock_item(stock)

    # Add some consumption
    txn = StockTransaction(
        stock_item_id=stock.id,
        transaction_type="consumed",
        quantity=-5,
        reason="experiment",
    )
    repo.transactions.append(txn)

    suggestions = await service.get_reorder_suggestions()
    assert len(suggestions) == 1
    assert suggestions[0]["part"].id == part.id
    assert suggestions[0]["current_stock"] == 10
    assert "burn_rate_per_day" in suggestions[0]
