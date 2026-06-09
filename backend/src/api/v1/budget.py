from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    BudgetAllocationCreate,
    BudgetAllocationResponse,
    FundingSourceCreate,
    FundingSourceResponse,
    FundingSourceUpdate,
    Meta,
)
from src.dependencies import get_budget_service, get_inventory_service
from src.domain.inventory.services import InventoryService
from src.domain.purchasing.services import BudgetService

router = APIRouter(prefix="/api/v1", tags=["budget"])


# ---------------------------------------------------------------------------
# Spending
# ---------------------------------------------------------------------------


@router.get("/spending/summary")
async def spending_summary(
    period_start: datetime | None = None,
    period_end: datetime | None = None,
    group_by: str = Query(default="category", pattern="^(category|supplier|month|funding_source)$"),
    service: BudgetService = Depends(get_budget_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[dict]]:
    if group_by == "month":
        data = await service.get_spending_by_month(
            period_start=period_start,
            period_end=period_end,
        )
    else:
        data = await service.get_spending_summary(
            period_start=period_start,
            period_end=period_end,
            group_by=group_by,
        )
    return ApiResponse(
        data=data,
        meta=Meta(total=len(data)),
    )


@router.get("/spending/burn-rate/{part_id}")
async def burn_rate(
    part_id: UUID,
    trailing_days: int = Query(default=90, le=365),
    inventory_service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[dict]:
    data = await inventory_service.get_burn_rate(part_id, trailing_days=trailing_days)
    return ApiResponse(data=data)


@router.get("/reorder-suggestions")
async def reorder_suggestions(
    inventory_service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[dict]]:
    suggestions = await inventory_service.get_reorder_suggestions()
    # Serialize the Part dataclass within each suggestion for JSON output
    serialized = []
    for s in suggestions:
        part = s["part"]
        serialized.append({
            "part_id": str(part.id),
            "ipn": part.ipn,
            "name": part.name,
            "units": part.units,
            # Cast Decimal → float so the JSON envelope emits numbers (a raw
            # Decimal in a dict serializes as a string and breaks FE numerics).
            "reorder_threshold": float(part.reorder_threshold),
            "current_stock": float(s["current_stock"]),
            "burn_rate_per_day": s["burn_rate_per_day"],
            "projected_stockout_date": (
                s["projected_stockout_date"].isoformat()
                if s["projected_stockout_date"] is not None
                else None
            ),
        })
    return ApiResponse(
        data=serialized,
        meta=Meta(total=len(serialized)),
    )


# ---------------------------------------------------------------------------
# Funding Sources
# ---------------------------------------------------------------------------


@router.get("/funding-sources")
async def list_funding_sources(
    status: str | None = None,
    service: BudgetService = Depends(get_budget_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[FundingSourceResponse]]:
    sources = await service.list_funding_sources(status=status)
    return ApiResponse(
        data=[FundingSourceResponse.model_validate(s, from_attributes=True) for s in sources],
        meta=Meta(total=len(sources)),
    )


@router.post("/funding-sources", status_code=201)
async def create_funding_source(
    body: FundingSourceCreate,
    service: BudgetService = Depends(get_budget_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[FundingSourceResponse]:
    source = await service.create_funding_source(
        name=body.name,
        total_amount=body.total_amount,
        start_date=body.start_date,
        end_date=body.end_date,
        notes=body.notes,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=FundingSourceResponse.model_validate(source, from_attributes=True),
    )


@router.patch("/funding-sources/{source_id}")
async def update_funding_source(
    source_id: UUID,
    body: FundingSourceUpdate,
    service: BudgetService = Depends(get_budget_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[FundingSourceResponse]:
    updates = body.model_dump(exclude_unset=True)
    source = await service.update_funding_source(
        source_id=source_id, updated_by=str(user.id), **updates
    )
    return ApiResponse(
        data=FundingSourceResponse.model_validate(source, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Budget Allocations
# ---------------------------------------------------------------------------


@router.get("/funding-sources/{source_id}/allocations")
async def list_allocations(
    source_id: UUID,
    service: BudgetService = Depends(get_budget_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[BudgetAllocationResponse]]:
    allocations = await service.get_allocations(source_id)
    return ApiResponse(
        data=[BudgetAllocationResponse.model_validate(a, from_attributes=True) for a in allocations],
        meta=Meta(total=len(allocations)),
    )


@router.post("/funding-sources/{source_id}/allocations", status_code=201)
async def create_allocation(
    source_id: UUID,
    body: BudgetAllocationCreate,
    service: BudgetService = Depends(get_budget_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[BudgetAllocationResponse]:
    allocation = await service.create_allocation(
        funding_source_id=source_id,
        category=body.category,
        amount=body.amount,
        period=body.period,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=BudgetAllocationResponse.model_validate(allocation, from_attributes=True),
    )
