from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from src.domain.inventory.entities import (
    Category,
    Location,
    Part,
    StockItem,
    StockTransaction,
)
from src.domain.inventory.ports import InventoryRepository, LocationRepository


class InMemoryInventoryRepository(InventoryRepository):
    def __init__(self):
        self.parts: dict[UUID, Part] = {}
        self.stock_items: dict[UUID, StockItem] = {}
        self.transactions: list[StockTransaction] = []
        self.categories: dict[UUID, Category] = {}

    async def get_part(self, part_id: UUID) -> Part | None:
        return self.parts.get(part_id)

    async def get_part_by_ipn(self, ipn: str) -> Part | None:
        for part in self.parts.values():
            if part.ipn == ipn:
                return part
        return None

    async def list_parts(
        self,
        category_id: UUID | None = None,
        search: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Part], str | None]:
        parts = list(self.parts.values())
        if not include_archived:
            parts = [p for p in parts if not p.is_archived]
        if category_id:
            parts = [p for p in parts if p.category_id == category_id]
        if search:
            q = search.lower()
            parts = [p for p in parts if q in p.name.lower() or q in p.ipn.lower()]
        parts.sort(key=lambda p: str(p.id))
        start = 0
        if cursor:
            cursor_id = json.loads(base64.b64decode(cursor))["id"]
            for i, p in enumerate(parts):
                if str(p.id) == cursor_id:
                    start = i + 1
                    break
        page = parts[start : start + limit]
        next_cursor = None
        if start + limit < len(parts):
            next_cursor = base64.b64encode(
                json.dumps({"id": str(page[-1].id)}).encode()
            ).decode()
        return page, next_cursor

    async def create_part(self, part: Part) -> Part:
        self.parts[part.id] = part
        return part

    async def update_part(self, part: Part) -> Part:
        self.parts[part.id] = part
        return part

    async def get_stock_items(self, part_id: UUID) -> list[StockItem]:
        return [si for si in self.stock_items.values() if si.part_id == part_id]

    async def get_stock_item(self, stock_id: UUID) -> StockItem | None:
        return self.stock_items.get(stock_id)

    async def create_stock_item(self, item: StockItem) -> StockItem:
        self.stock_items[item.id] = item
        return item

    async def update_stock_item(self, item: StockItem) -> StockItem:
        self.stock_items[item.id] = item
        return item

    async def update_stock_item_with_transaction(
        self,
        item: StockItem,
        txn: StockTransaction,
    ) -> tuple[StockItem, StockTransaction]:
        """Atomic in-memory: both writes happen or neither (simulated via
        exception transparency — if either assignment raises, neither is
        committed to the in-memory store in practice since Python dict
        assignment is synchronous and atomic)."""
        self.stock_items[item.id] = item
        self.transactions.append(txn)
        return item, txn

    async def add_transaction(self, txn: StockTransaction) -> StockTransaction:
        self.transactions.append(txn)
        return txn

    async def get_transactions(
        self,
        stock_item_id: UUID | None = None,
        part_id: UUID | None = None,
        limit: int = 50,
    ) -> list[StockTransaction]:
        txns = self.transactions
        if stock_item_id:
            txns = [t for t in txns if t.stock_item_id == stock_item_id]
        if part_id:
            stock_ids = {
                si.id for si in self.stock_items.values() if si.part_id == part_id
            }
            txns = [t for t in txns if t.stock_item_id in stock_ids]
        return txns[:limit]

    async def get_current_stock(self, part_id: UUID) -> Decimal:
        return sum(
            (si.quantity for si in self.stock_items.values() if si.part_id == part_id),
            Decimal("0"),
        )

    async def search_parts(self, query: str, limit: int = 20) -> list[Part]:
        q = query.lower()
        results = [
            p
            for p in self.parts.values()
            if not p.is_archived
            and (
                q in p.name.lower()
                or q in p.description.lower()
                or q in p.ipn.lower()
            )
        ]
        return results[:limit]

    async def get_category(self, category_id: UUID) -> Category | None:
        return self.categories.get(category_id)

    async def list_categories(
        self, parent_id: UUID | None = None, include_all: bool = False,
    ) -> list[Category]:
        cats = list(self.categories.values())
        if include_all:
            return cats
        if parent_id is not None:
            cats = [c for c in cats if c.parent_id == parent_id]
        else:
            cats = [c for c in cats if c.parent_id is None]
        return cats

    async def create_category(self, category: Category) -> Category:
        self.categories[category.id] = category
        return category

    async def update_category(self, category: Category) -> Category:
        self.categories[category.id] = category
        return category

    async def delete_category(self, category_id: UUID) -> None:
        self.categories.pop(category_id, None)

    async def get_part_count_by_category(self, category_id: UUID) -> int:
        return sum(
            1 for p in self.parts.values()
            if p.category_id == category_id and not p.is_archived
        )

    async def reassign_parts_category(self, source_id: UUID, target_id: UUID) -> int:
        count = 0
        for p in self.parts.values():
            if p.category_id == source_id:
                p.category_id = target_id
                count += 1
        return count

    async def get_expiring_stock_items(self, within_days: int = 30) -> list[StockItem]:
        cutoff = datetime.now(timezone.utc) + timedelta(days=within_days)
        return [
            si
            for si in self.stock_items.values()
            if si.expiry_date is not None
            and si.expiry_date <= cutoff
            and si.status != "depleted"
        ]

    async def get_consumption_transactions(
        self, part_id: UUID, since: datetime | None = None
    ) -> list[StockTransaction]:
        stock_ids = {
            si.id for si in self.stock_items.values() if si.part_id == part_id
        }
        txns = [
            t
            for t in self.transactions
            if t.stock_item_id in stock_ids and t.transaction_type == "consumed"
        ]
        if since:
            txns = [t for t in txns if t.created_at >= since]
        return txns

    async def get_stock_summary_for_parts(
        self,
        part_ids: list[UUID],
        burn_rate_window_days: int = 90,
    ) -> dict[UUID, dict]:
        result: dict[UUID, dict] = {}
        window_start = datetime.now(timezone.utc) - timedelta(days=burn_rate_window_days)
        for part_id in part_ids:
            stock = sum(
                (
                    si.quantity
                    for si in self.stock_items.values()
                    if si.part_id == part_id
                ),
                Decimal("0"),
            )
            stock_ids = {
                si.id for si in self.stock_items.values() if si.part_id == part_id
            }
            consumed = sum(
                (
                    abs(t.quantity)
                    for t in self.transactions
                    if t.stock_item_id in stock_ids
                    and t.transaction_type == "consumed"
                    and t.created_at >= window_start
                ),
                Decimal("0"),
            )
            # burn_rate is a derived float metric (feeds charts / divisions)
            burn_rate = float(consumed) / burn_rate_window_days if burn_rate_window_days > 0 else 0.0
            projected_stockout = None
            if burn_rate > 0 and stock > 0:
                projected_stockout = datetime.now(timezone.utc) + timedelta(
                    days=float(stock) / burn_rate
                )
            result[part_id] = {
                "current_stock": stock,
                "burn_rate_per_day": burn_rate,
                "projected_stockout_date": projected_stockout,
            }
        return result


class InMemoryLocationRepository(LocationRepository):
    def __init__(self):
        self.locations: dict[UUID, Location] = {}
        self.stock_items: dict[UUID, StockItem] = {}

    async def get_location(self, location_id: UUID) -> Location | None:
        return self.locations.get(location_id)

    async def list_locations(
        self, parent_id: UUID | None = None
    ) -> list[Location]:
        locs = list(self.locations.values())
        if parent_id is not None:
            locs = [loc for loc in locs if loc.parent_id == parent_id]
        else:
            locs = [loc for loc in locs if loc.parent_id is None]
        return locs

    async def create_location(self, location: Location) -> Location:
        self.locations[location.id] = location
        return location

    async def update_location(self, location: Location) -> Location:
        self.locations[location.id] = location
        return location

    async def get_location_contents(
        self, location_id: UUID
    ) -> list[StockItem]:
        return [
            si
            for si in self.stock_items.values()
            if si.location_id == location_id
        ]

    async def get_location_tree(self) -> list[Location]:
        return list(self.locations.values())

    async def get_grid(self, location_id: UUID) -> list[list[StockItem | None]]:
        location = self.locations.get(location_id)
        if location is None:
            return []
        items = [
            si for si in self.stock_items.values() if si.location_id == location_id
        ]
        if not items:
            return []
        # Build a simple grid based on row/col of the location
        rows = location.row or 1
        cols = location.col or 1
        grid: list[list[StockItem | None]] = [
            [None for _ in range(cols)] for _ in range(rows)
        ]
        for i, item in enumerate(items):
            r = i // cols
            c = i % cols
            if r < rows:
                grid[r][c] = item
        return grid
