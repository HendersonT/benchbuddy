from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from src.domain.common.events import DomainEvent, EventBus
from src.domain.inventory.entities import Category, Location, Part, StockItem, StockTransaction
from src.domain.inventory.errors import (
    CategoryNotEmptyError,
    CategoryNotFoundError,
    InsufficientStockError,
    LocationNotFoundError,
    PartNotFoundError,
    StockItemNotFoundError,
)
from src.domain.inventory.ports import InventoryRepository, LocationRepository


@dataclass
class LowStockAlert(DomainEvent):
    part_id: UUID = None
    part_name: str = ""
    current_stock: Decimal = Decimal("0")
    threshold: Decimal = Decimal("0")


class InventoryService:
    def __init__(
        self,
        repo: InventoryRepository,
        location_repo: LocationRepository,
        event_bus: EventBus,
    ):
        self._repo = repo
        self._location_repo = location_repo
        self._event_bus = event_bus

    async def receive_stock(
        self,
        part_id: UUID,
        quantity: Decimal,
        lot_number: str | None,
        location_id: UUID | None,
        performed_by: str,
    ) -> StockItem:
        part = await self._repo.get_part(part_id)
        if part is None:
            raise PartNotFoundError(part_id)

        if location_id is not None:
            loc = await self._location_repo.get_location(location_id)
            if loc is None:
                raise LocationNotFoundError(location_id)

        stock_item = StockItem(
            part_id=part_id,
            quantity=quantity,
            lot_number=lot_number,
            location_id=location_id,
            status="in_stock",
            created_by=performed_by,
            updated_by=performed_by,
        )
        stock_item = await self._repo.create_stock_item(stock_item)

        txn = StockTransaction(
            stock_item_id=stock_item.id,
            transaction_type="received",
            quantity=quantity,
            reason="Stock received",
            performed_by=performed_by,
        )
        await self._repo.add_transaction(txn)

        return stock_item

    def _prepare_deduct_stock(
        self,
        stock_item: StockItem,
        quantity: Decimal,
        reason: str,
        performed_by: str,
        experiment_id: UUID | None = None,
    ) -> tuple[StockItem, StockTransaction]:
        """Build (updated_stock_item_copy, ledger_txn) in memory — no DB writes.

        Returns a SHALLOW COPY of stock_item with the new state applied so the
        caller's reference is untouched until a successful persist.  The caller
        is responsible for persisting both objects atomically.
        Raises InsufficientStockError if quantity > stock_item.quantity.
        """
        if stock_item.quantity < quantity:
            raise InsufficientStockError(
                part_id=stock_item.part_id,
                available=stock_item.quantity,
                requested=quantity,
            )
        updated = copy.copy(stock_item)
        updated.quantity -= quantity
        updated.updated_by = performed_by
        updated.updated_at = datetime.now(timezone.utc)
        if updated.quantity == 0:
            updated.status = "depleted"
        txn = StockTransaction(
            stock_item_id=updated.id,
            transaction_type="consumed",
            quantity=-quantity,
            reason=reason,
            experiment_id=experiment_id,
            performed_by=performed_by,
        )
        return updated, txn

    async def deduct_stock(
        self,
        stock_item_id: UUID,
        quantity: Decimal,
        reason: str,
        performed_by: str,
        experiment_id: UUID | None = None,
    ) -> StockTransaction:
        stock_item = await self._repo.get_stock_item(stock_item_id)
        if stock_item is None:
            raise StockItemNotFoundError(stock_item_id)

        stock_item, txn = self._prepare_deduct_stock(
            stock_item=stock_item,
            quantity=quantity,
            reason=reason,
            performed_by=performed_by,
            experiment_id=experiment_id,
        )
        _, txn = await self._repo.update_stock_item_with_transaction(stock_item, txn)

        # Check low stock threshold
        part = await self._repo.get_part(stock_item.part_id)
        if part and part.reorder_threshold > 0:
            total_stock = await self._repo.get_current_stock(part.id)
            if total_stock <= part.reorder_threshold:
                await self._event_bus.publish(
                    LowStockAlert(
                        part_id=part.id,
                        part_name=part.name,
                        current_stock=total_stock,
                        threshold=part.reorder_threshold,
                    )
                )

        return txn

    async def move_stock(
        self,
        stock_item_id: UUID,
        new_location_id: UUID,
        performed_by: str,
    ) -> StockItem:
        stock_item = await self._repo.get_stock_item(stock_item_id)
        if stock_item is None:
            raise StockItemNotFoundError(stock_item_id)

        loc = await self._location_repo.get_location(new_location_id)
        if loc is None:
            raise LocationNotFoundError(new_location_id)

        old_location_id = stock_item.location_id
        updated = copy.copy(stock_item)
        updated.location_id = new_location_id
        updated.updated_by = performed_by
        updated.updated_at = datetime.now(timezone.utc)

        txn = StockTransaction(
            stock_item_id=stock_item_id,
            transaction_type="moved",
            quantity=Decimal("0"),
            reason=f"Moved from {old_location_id} to {new_location_id}",
            performed_by=performed_by,
        )
        updated, _ = await self._repo.update_stock_item_with_transaction(updated, txn)

        return updated

    async def adjust_stock(
        self,
        stock_item_id: UUID,
        new_quantity: Decimal,
        reason: str,
        performed_by: str,
    ) -> StockItem:
        stock_item = await self._repo.get_stock_item(stock_item_id)
        if stock_item is None:
            raise StockItemNotFoundError(stock_item_id)

        delta = new_quantity - stock_item.quantity
        updated = copy.copy(stock_item)
        updated.quantity = new_quantity
        updated.updated_by = performed_by
        updated.updated_at = datetime.now(timezone.utc)
        if updated.quantity == 0:
            updated.status = "depleted"
        elif updated.status == "depleted" and new_quantity > 0:
            updated.status = "in_stock"

        txn = StockTransaction(
            stock_item_id=stock_item_id,
            transaction_type="adjusted",
            quantity=delta,
            reason=reason,
            performed_by=performed_by,
        )
        updated, _ = await self._repo.update_stock_item_with_transaction(updated, txn)

        return updated

    async def archive_part(self, part_id: UUID, performed_by: str) -> Part:
        part = await self._repo.get_part(part_id)
        if part is None:
            raise PartNotFoundError(part_id)

        part.is_archived = True
        part.updated_by = performed_by
        part.updated_at = datetime.now(timezone.utc)
        await self._repo.update_part(part)
        return part

    async def get_reorder_suggestions(self) -> list[dict]:
        """Return parts below reorder threshold with burn rate context.

        Uses a single batch query (get_stock_summary_for_parts) instead of
        per-part get_current_stock + get_burn_rate calls, reducing ~150
        round-trips to 2.
        """
        parts, _ = await self._repo.list_parts(include_archived=False, limit=10000)

        # Only consider parts that have a reorder threshold set
        threshold_parts = [p for p in parts if p.reorder_threshold > 0]
        if not threshold_parts:
            return []

        # Batch-fetch stock + burn rate for all threshold parts in 2 queries
        summaries = await self._repo.get_stock_summary_for_parts(
            [p.id for p in threshold_parts]
        )

        suggestions = []
        for part in threshold_parts:
            summary = summaries.get(part.id, {})
            current = summary.get("current_stock", Decimal("0"))
            if current <= part.reorder_threshold:
                suggestions.append({
                    "part": part,
                    "current_stock": current,
                    "burn_rate_per_day": summary.get("burn_rate_per_day", 0.0),
                    "projected_stockout_date": summary.get("projected_stockout_date"),
                })
        return suggestions

    async def get_burn_rate(
        self, part_id: UUID, trailing_days: int = 90
    ) -> dict:
        """Calculate consumption rate from trailing stock transactions."""
        since = datetime.now(timezone.utc) - timedelta(days=trailing_days)
        txns = await self._repo.get_consumption_transactions(part_id, since=since)

        total_consumed = sum(
            (abs(t.quantity) for t in txns if t.quantity < 0), Decimal("0")
        )
        # burn_rate / projected_stockout are derived float estimates (feed charts);
        # convert the exact Decimal quantities to float at this single boundary.
        burn_rate = float(total_consumed) / trailing_days if trailing_days > 0 else 0.0

        current_stock = await self._repo.get_current_stock(part_id)
        projected_stockout: datetime | None = None
        if burn_rate > 0 and current_stock > 0:
            days_remaining = float(current_stock) / burn_rate
            projected_stockout = datetime.now(timezone.utc) + timedelta(days=days_remaining)

        # This dict is a display/API payload (burn-rate is a float estimate);
        # cast the exact Decimal quantities to float here so the JSON envelope
        # emits numbers rather than Decimal-as-string.
        return {
            "part_id": part_id,
            "trailing_days": trailing_days,
            "total_consumed": float(total_consumed),
            "burn_rate_per_day": round(burn_rate, 4),
            "current_stock": float(current_stock),
            "projected_stockout_date": projected_stockout,
        }

    async def get_expiring_items(self, within_days: int = 30) -> list[StockItem]:
        """Return stock items expiring within the given number of days."""
        return await self._repo.get_expiring_stock_items(within_days)

    # ------------------------------------------------------------------
    # Read operations — delegate to repos
    # ------------------------------------------------------------------

    async def get_part(self, part_id: UUID) -> Part | None:
        return await self._repo.get_part(part_id)

    async def list_parts(
        self,
        category_id: UUID | None = None,
        search: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Part], str | None]:
        return await self._repo.list_parts(
            category_id=category_id,
            search=search,
            include_archived=include_archived,
            cursor=cursor,
            limit=limit,
        )

    async def create_part(self, part: Part) -> Part:
        return await self._repo.create_part(part)

    async def update_part(self, part: Part) -> Part:
        return await self._repo.update_part(part)

    async def get_stock_items(self, part_id: UUID) -> list[StockItem]:
        return await self._repo.get_stock_items(part_id)

    async def get_stock_item(self, stock_id: UUID) -> StockItem | None:
        return await self._repo.get_stock_item(stock_id)

    async def get_transactions(
        self,
        stock_item_id: UUID | None = None,
        part_id: UUID | None = None,
        limit: int = 50,
    ) -> list[StockTransaction]:
        return await self._repo.get_transactions(
            stock_item_id=stock_item_id, part_id=part_id, limit=limit,
        )

    async def get_current_stock(self, part_id: UUID) -> Decimal:
        return await self._repo.get_current_stock(part_id)

    async def search_parts(self, query: str, limit: int = 20) -> list[Part]:
        return await self._repo.search_parts(query, limit)

    async def list_categories(
        self, parent_id: UUID | None = None, include_all: bool = False,
    ) -> list[Category]:
        return await self._repo.list_categories(
            parent_id=parent_id, include_all=include_all,
        )

    async def create_category(self, category: Category) -> Category:
        return await self._repo.create_category(category)

    async def get_category(self, category_id: UUID) -> Category | None:
        return await self._repo.get_category(category_id)

    async def update_category(
        self,
        category_id: UUID,
        name: str | None = None,
        description: str | None = None,
    ) -> Category:
        cat = await self._repo.get_category(category_id)
        if cat is None:
            raise CategoryNotFoundError(category_id)
        if name is not None:
            cat.name = name
        if description is not None:
            cat.description = description
        cat.updated_at = datetime.now(timezone.utc)
        return await self._repo.update_category(cat)

    async def delete_category(self, category_id: UUID) -> None:
        cat = await self._repo.get_category(category_id)
        if cat is None:
            raise CategoryNotFoundError(category_id)
        count = await self._repo.get_part_count_by_category(category_id)
        if count > 0:
            raise CategoryNotEmptyError(category_id, count)
        await self._repo.delete_category(category_id)

    async def merge_categories(self, source_id: UUID, target_id: UUID) -> int:
        if source_id == target_id:
            raise ValueError("Cannot merge a category into itself")
        source = await self._repo.get_category(source_id)
        if source is None:
            raise CategoryNotFoundError(source_id)
        target = await self._repo.get_category(target_id)
        if target is None:
            raise CategoryNotFoundError(target_id)
        count = await self._repo.reassign_parts_category(source_id, target_id)
        # Reparent child categories of source to target
        children = await self._repo.list_categories(parent_id=source_id)
        for child in children:
            child.parent_id = target_id
            await self._repo.update_category(child)
        await self._repo.delete_category(source_id)
        return count

    async def get_part_count_by_category(self, category_id: UUID) -> int:
        return await self._repo.get_part_count_by_category(category_id)

    # ------------------------------------------------------------------
    # Location operations — delegate to location_repo
    # ------------------------------------------------------------------

    async def list_locations(
        self, parent_id: UUID | None = None,
    ) -> list[Location]:
        return await self._location_repo.list_locations(parent_id=parent_id)

    async def get_location(self, location_id: UUID) -> Location | None:
        return await self._location_repo.get_location(location_id)

    async def create_location(self, location: Location) -> Location:
        return await self._location_repo.create_location(location)

    async def update_location(self, location: Location) -> Location:
        return await self._location_repo.update_location(location)

    async def get_location_contents(self, location_id: UUID) -> list[StockItem]:
        return await self._location_repo.get_location_contents(location_id)

    async def get_location_tree(self) -> list[Location]:
        return await self._location_repo.get_location_tree()

    async def get_location_grid(self, location_id: UUID) -> list[list[StockItem | None]]:
        return await self._location_repo.get_grid(location_id)

    async def update_stock_item(self, item: StockItem) -> StockItem:
        return await self._repo.update_stock_item(item)
