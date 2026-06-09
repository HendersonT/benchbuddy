from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity


@dataclass
class Supplier(BaseEntity):
    name: str = ""
    description: str = ""
    website: str = ""
    phone: str = ""
    address: str = ""
    is_archived: bool = False


@dataclass
class SupplierPart(BaseEntity):
    part_id: UUID = field(default_factory=uuid4)
    supplier_id: UUID = field(default_factory=uuid4)
    sku: str = ""
    manufacturer: str = ""
    mpn: str = ""
    price: Decimal = Decimal("0")
    pack_size: str = "each"
    note: str = ""


@dataclass
class PurchaseOrder(BaseEntity):
    supplier_id: UUID = field(default_factory=uuid4)
    reference: str = ""
    order_date: datetime | None = None
    status: str = "pending"  # pending, complete, cancelled
    notes: str = ""
    is_archived: bool = False


@dataclass
class POLine(BaseEntity):
    purchase_order_id: UUID = field(default_factory=uuid4)
    part_id: UUID = field(default_factory=uuid4)
    quantity: int = 0
    price: Decimal = Decimal("0")
    received: int = 0
    notes: str = ""


@dataclass
class FundingSource(BaseEntity):
    name: str = ""
    total_amount: Decimal = Decimal("0")
    start_date: datetime | None = None
    end_date: datetime | None = None
    status: str = "active"
    notes: str = ""


@dataclass
class BudgetAllocation(BaseEntity):
    funding_source_id: UUID = field(default_factory=uuid4)
    category: str = ""
    amount: Decimal = Decimal("0")
    period: str = ""


@dataclass
class OrderRequest(BaseEntity):
    requester_id: UUID = field(default_factory=uuid4)
    part_id: UUID | None = None
    supplier_part_id: UUID | None = None
    description: str = ""
    quantity: float = 0
    justification: str = ""
    urgency: str = "routine"  # routine, urgent, critical
    funding_source_id: UUID | None = None
    status: str = "submitted"  # submitted, ordered, received, cancelled, deferred
    purchase_order_id: UUID | None = None


@dataclass
class OrderComment(BaseEntity):
    request_id: UUID = field(default_factory=uuid4)
    user_id: UUID = field(default_factory=uuid4)
    comment: str = ""
