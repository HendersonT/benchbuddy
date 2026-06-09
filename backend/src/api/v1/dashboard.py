from __future__ import annotations

from fastapi import APIRouter, Depends

from src.api.auth import AuthUser, get_current_user
from src.api.schemas import (
    ApiResponse,
    DashboardSummary,
    LowStockPart,
    RecentTransaction,
)
from src.dependencies import get_dashboard_query
from src.domain.common.dashboard import DashboardQuery

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.get("/dashboard/summary")
async def get_dashboard_summary(
    query: DashboardQuery = Depends(get_dashboard_query),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[DashboardSummary]:
    """Return aggregated dashboard data in a single request."""
    data = await query.get_summary()

    recent_transactions = [
        RecentTransaction(
            id=t.id,
            stock_item_id=t.stock_item_id,
            transaction_type=t.transaction_type,
            quantity=t.quantity,
            reason=t.reason,
            performed_by=t.performed_by,
            created_at=t.created_at,
            part_name=t.part_name,
            part_ipn=t.part_ipn,
        )
        for t in data.recent_transactions
    ]

    low_stock_parts = [
        LowStockPart(
            id=p.id,
            ipn=p.ipn,
            name=p.name,
            units=p.units,
            reorder_threshold=p.reorder_threshold,
            current_stock=p.current_stock,
        )
        for p in data.low_stock_parts
    ]

    return ApiResponse(
        data=DashboardSummary(
            total_parts=data.total_parts,
            total_stock_items=data.total_stock_items,
            pending_po_count=data.pending_po_count,
            recent_transactions=recent_transactions,
            low_stock_parts=low_stock_parts,
        )
    )
