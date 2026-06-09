from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from src.domain.inventory.entities import (
    Category,
    Location,
    Part,
    StockItem,
    StockTransaction,
)


class InventoryRepository(ABC):
    @abstractmethod
    async def get_part(self, part_id: UUID) -> Part | None: ...

    @abstractmethod
    async def get_part_by_ipn(self, ipn: str) -> Part | None: ...

    @abstractmethod
    async def list_parts(
        self,
        category_id: UUID | None = None,
        search: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Part], str | None]: ...

    @abstractmethod
    async def create_part(self, part: Part) -> Part: ...

    @abstractmethod
    async def update_part(self, part: Part) -> Part: ...

    @abstractmethod
    async def get_stock_items(self, part_id: UUID) -> list[StockItem]: ...

    @abstractmethod
    async def get_stock_item(self, stock_id: UUID) -> StockItem | None: ...

    @abstractmethod
    async def create_stock_item(self, item: StockItem) -> StockItem: ...

    @abstractmethod
    async def update_stock_item(self, item: StockItem) -> StockItem: ...
    """Deprecated: prefer update_stock_item_with_transaction for write paths."""

    @abstractmethod
    async def add_transaction(self, txn: StockTransaction) -> StockTransaction: ...
    """Deprecated: prefer update_stock_item_with_transaction for write paths."""

    @abstractmethod
    async def update_stock_item_with_transaction(
        self,
        item: StockItem,
        txn: StockTransaction,
    ) -> tuple[StockItem, StockTransaction]:
        """Atomic: update stock_item and insert the ledger transaction in one DB
        transaction.  Both succeed or both roll back."""

    @abstractmethod
    async def get_transactions(
        self,
        stock_item_id: UUID | None = None,
        part_id: UUID | None = None,
        limit: int = 50,
    ) -> list[StockTransaction]: ...

    @abstractmethod
    async def get_current_stock(self, part_id: UUID) -> Decimal: ...

    @abstractmethod
    async def search_parts(self, query: str, limit: int = 20) -> list[Part]: ...

    @abstractmethod
    async def get_category(self, category_id: UUID) -> Category | None: ...

    @abstractmethod
    async def list_categories(
        self, parent_id: UUID | None = None, include_all: bool = False,
    ) -> list[Category]: ...

    @abstractmethod
    async def create_category(self, category: Category) -> Category: ...

    @abstractmethod
    async def update_category(self, category: Category) -> Category: ...

    @abstractmethod
    async def delete_category(self, category_id: UUID) -> None: ...

    @abstractmethod
    async def get_part_count_by_category(self, category_id: UUID) -> int: ...

    @abstractmethod
    async def reassign_parts_category(self, source_id: UUID, target_id: UUID) -> int: ...

    @abstractmethod
    async def get_expiring_stock_items(self, within_days: int = 30) -> list[StockItem]: ...

    @abstractmethod
    async def get_consumption_transactions(
        self, part_id: "UUID", since: "datetime | None" = None
    ) -> list[StockTransaction]: ...

    @abstractmethod
    async def get_stock_summary_for_parts(
        self,
        part_ids: list[UUID],
        burn_rate_window_days: int = 90,
    ) -> dict[UUID, dict]: ...
    """Returns {part_id: {"current_stock": Decimal, "burn_rate_per_day": float}}
    in one or two GROUP BY queries instead of N per-part round-trips."""


class LocationRepository(ABC):
    @abstractmethod
    async def get_location(self, location_id: UUID) -> Location | None: ...

    @abstractmethod
    async def list_locations(self, parent_id: UUID | None = None) -> list[Location]: ...

    @abstractmethod
    async def create_location(self, location: Location) -> Location: ...

    @abstractmethod
    async def update_location(self, location: Location) -> Location: ...

    @abstractmethod
    async def get_location_contents(self, location_id: UUID) -> list[StockItem]: ...

    @abstractmethod
    async def get_location_tree(self) -> list[Location]: ...

    @abstractmethod
    async def get_grid(self, location_id: UUID) -> list[list[StockItem | None]]: ...
