from __future__ import annotations

from uuid import UUID


class InsufficientStockError(Exception):
    def __init__(self, part_id: UUID, available: float, requested: float):
        self.part_id = part_id
        self.available = available
        self.requested = requested
        super().__init__(
            f"Insufficient stock for part {part_id}: "
            f"available={available}, requested={requested}"
        )


class PartNotFoundError(Exception):
    def __init__(self, part_id: UUID):
        self.part_id = part_id
        super().__init__(f"Part not found: {part_id}")


class StockItemNotFoundError(Exception):
    def __init__(self, stock_item_id: UUID):
        self.stock_item_id = stock_item_id
        super().__init__(f"Stock item not found: {stock_item_id}")


class LocationNotFoundError(Exception):
    def __init__(self, location_id: UUID):
        self.location_id = location_id
        super().__init__(f"Location not found: {location_id}")


class CategoryNotFoundError(Exception):
    def __init__(self, category_id: UUID):
        self.category_id = category_id
        super().__init__(f"Category not found: {category_id}")


class CategoryNotEmptyError(Exception):
    def __init__(self, category_id: UUID, part_count: int):
        self.category_id = category_id
        self.part_count = part_count
        super().__init__(
            f"Category {category_id} still contains {part_count} part(s)"
        )
