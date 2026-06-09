from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class DashboardData:
    total_parts: int = 0
    total_stock_items: int = 0
    pending_po_count: int = 0
    recent_transactions: list = field(default_factory=list)
    low_stock_parts: list = field(default_factory=list)


@dataclass
class RecentTransactionData:
    id: object = None
    stock_item_id: object = None
    transaction_type: str = ""
    quantity: float = 0
    reason: str = ""
    performed_by: str = ""
    created_at: object = None
    part_name: str = ""
    part_ipn: str = ""


@dataclass
class LowStockPartData:
    id: object = None
    ipn: str = ""
    name: str = ""
    units: str = ""
    reorder_threshold: float = 0
    current_stock: float = 0


class DashboardQuery(ABC):
    @abstractmethod
    async def get_summary(self) -> DashboardData: ...
