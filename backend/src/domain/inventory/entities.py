from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity


@dataclass
class Category(BaseEntity):
    name: str = ""
    parent_id: UUID | None = None
    description: str = ""


@dataclass
class Part(BaseEntity):
    ipn: str = ""
    name: str = ""
    description: str = ""
    category_id: UUID | None = None
    units: str = "each"
    cas_number: str | None = None
    reorder_threshold: Decimal = Decimal("0")
    notes: str = ""
    is_archived: bool = False


@dataclass
class StockItem(BaseEntity):
    part_id: UUID = field(default_factory=uuid4)
    quantity: Decimal = Decimal("0")
    lot_number: str | None = None
    expiry_date: datetime | None = None
    location_id: UUID | None = None
    status: str = "in_stock"  # in_stock, low, expired, depleted
    notes: str = ""


@dataclass
class StockTransaction(BaseEntity):
    stock_item_id: UUID = field(default_factory=uuid4)
    transaction_type: str = ""  # received, consumed, adjusted, moved, expired
    quantity: Decimal = Decimal("0")  # Positive = add, Negative = remove
    reason: str = ""
    experiment_id: UUID | None = None
    performed_by: str = ""


@dataclass
class Location(BaseEntity):
    name: str = ""
    location_type: str = ""  # room, freezer, shelf, rack, box, position
    parent_id: UUID | None = None
    row: int | None = None
    col: int | None = None
    temperature: str | None = None  # "RT", "4C", "-20C", "-80C", "LN2"
    description: str = ""
