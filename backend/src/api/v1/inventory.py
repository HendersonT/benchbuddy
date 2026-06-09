from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    AdjustStockRequest,
    ApiResponse,
    CategoryCreate,
    CategoryMergeRequest,
    CategoryResponse,
    CategoryUpdate,
    CategoryWithCount,
    DeductStockRequest,
    LocationCreate,
    LocationResponse,
    LocationUpdate,
    Meta,
    MoveStockRequest,
    PartCreate,
    PartResponse,
    PartUpdate,
    ReceiveStockRequest,
    StockItemResponse,
    StockItemUpdate,
    TransactionResponse,
)
from src.dependencies import get_inventory_service, get_wiki_service
from src.domain.inventory.entities import Category, Location, Part
from src.domain.inventory.errors import (
    CategoryNotFoundError,
    InsufficientStockError,
    LocationNotFoundError,
    PartNotFoundError,
    StockItemNotFoundError,
)
from src.domain.inventory.services import InventoryService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["inventory"])


def _part_link_text(part) -> str:
    parts = [part.description or "", part.notes or ""]
    return "\n\n".join(p for p in parts if p)


def _location_link_text(loc) -> str:
    return loc.description or ""


# ---------------------------------------------------------------------------
# Parts
# ---------------------------------------------------------------------------


@router.get("/parts")
async def list_parts(
    category_id: UUID | None = None,
    search: str | None = None,
    include_archived: bool = False,
    cursor: str | None = None,
    limit: int = Query(default=50, le=200),
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[PartResponse]]:
    parts_list, next_cursor = await service.list_parts(
        category_id=category_id,
        search=search,
        include_archived=include_archived,
        cursor=cursor,
        limit=limit,
    )
    return ApiResponse(
        data=[PartResponse.model_validate(p, from_attributes=True) for p in parts_list],
        meta=Meta(cursor=next_cursor, has_more=next_cursor is not None),
    )


@router.get("/parts/{part_id}")
async def get_part(
    part_id: UUID,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[PartResponse]:
    part = await service.get_part(part_id)
    if part is None:
        raise PartNotFoundError(part_id)
    return ApiResponse(
        data=PartResponse.model_validate(part, from_attributes=True),
    )


@router.post("/parts", status_code=201)
async def create_part(
    body: PartCreate,
    service: InventoryService = Depends(get_inventory_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[PartResponse]:
    part = Part(
        ipn=body.ipn,
        name=body.name,
        description=body.description,
        category_id=body.category_id,
        units=body.units,
        cas_number=body.cas_number,
        reorder_threshold=body.reorder_threshold,
        notes=body.notes,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    part = await service.create_part(part)
    await wiki.sync_links_from_markdown("part", part.id, _part_link_text(part))
    return ApiResponse(
        data=PartResponse.model_validate(part, from_attributes=True),
    )


@router.patch("/parts/{part_id}")
async def update_part(
    part_id: UUID,
    body: PartUpdate,
    service: InventoryService = Depends(get_inventory_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[PartResponse]:
    part = await service.get_part(part_id)
    if part is None:
        raise PartNotFoundError(part_id)

    updates = body.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(part, field_name, value)
    part.updated_by = str(user.id)

    part = await service.update_part(part)
    if "description" in updates or "notes" in updates:
        await wiki.sync_links_from_markdown("part", part.id, _part_link_text(part))
    return ApiResponse(
        data=PartResponse.model_validate(part, from_attributes=True),
    )


@router.delete("/parts/{part_id}", status_code=200)
async def archive_part(
    part_id: UUID,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[PartResponse]:
    part = await service.archive_part(part_id, performed_by=str(user.id))
    return ApiResponse(
        data=PartResponse.model_validate(part, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Stock Items (scoped to a part)
# ---------------------------------------------------------------------------


@router.get("/parts/{part_id}/stock")
async def list_stock_for_part(
    part_id: UUID,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[StockItemResponse]]:
    part = await service.get_part(part_id)
    if part is None:
        raise PartNotFoundError(part_id)
    items = await service.get_stock_items(part_id)
    return ApiResponse(
        data=[StockItemResponse.model_validate(i, from_attributes=True) for i in items],
    )


@router.post("/parts/{part_id}/stock/receive", status_code=201)
async def receive_stock(
    part_id: UUID,
    body: ReceiveStockRequest,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[StockItemResponse]:
    stock_item = await service.receive_stock(
        part_id=part_id,
        quantity=body.quantity,
        lot_number=body.lot_number,
        location_id=body.location_id,
        performed_by=str(user.id),
    )
    return ApiResponse(
        data=StockItemResponse.model_validate(stock_item, from_attributes=True),
    )


@router.post("/parts/{part_id}/stock/deduct")
async def deduct_stock(
    part_id: UUID,
    body: DeductStockRequest,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[TransactionResponse]:
    # Find the first stock item with sufficient quantity
    part = await service.get_part(part_id)
    if part is None:
        raise PartNotFoundError(part_id)

    items = await service.get_stock_items(part_id)
    target = None
    for item in items:
        if item.quantity >= body.quantity and item.status != "depleted":
            target = item
            break

    if target is None:
        total = sum((i.quantity for i in items), Decimal("0"))
        raise InsufficientStockError(
            part_id=part_id,
            available=total,
            requested=body.quantity,
        )

    txn = await service.deduct_stock(
        stock_item_id=target.id,
        quantity=body.quantity,
        reason=body.reason,
        performed_by=str(user.id),
        experiment_id=body.experiment_id,
    )
    return ApiResponse(
        data=TransactionResponse.model_validate(txn, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------


@router.get("/parts/{part_id}/transactions")
async def list_transactions(
    part_id: UUID,
    limit: int = Query(default=50, le=200),
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[TransactionResponse]]:
    part = await service.get_part(part_id)
    if part is None:
        raise PartNotFoundError(part_id)
    txns = await service.get_transactions(part_id=part_id, limit=limit)
    return ApiResponse(
        data=[TransactionResponse.model_validate(t, from_attributes=True) for t in txns],
    )


# ---------------------------------------------------------------------------
# Stock Item (direct access)
# ---------------------------------------------------------------------------


@router.get("/stock/{stock_id}")
async def get_stock_item(
    stock_id: UUID,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[StockItemResponse]:
    item = await service.get_stock_item(stock_id)
    if item is None:
        raise StockItemNotFoundError(stock_id)
    return ApiResponse(
        data=StockItemResponse.model_validate(item, from_attributes=True),
    )


@router.patch("/stock/{stock_id}")
async def update_stock_item(
    stock_id: UUID,
    body: StockItemUpdate,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[StockItemResponse]:
    item = await service.get_stock_item(stock_id)
    if item is None:
        raise StockItemNotFoundError(stock_id)
    updates = body.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(item, field_name, value)
    item.updated_by = str(user.id)
    item = await service.update_stock_item(item)
    return ApiResponse(
        data=StockItemResponse.model_validate(item, from_attributes=True),
    )


@router.post("/stock/{stock_id}/move")
async def move_stock(
    stock_id: UUID,
    body: MoveStockRequest,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[StockItemResponse]:
    item = await service.move_stock(
        stock_item_id=stock_id,
        new_location_id=body.new_location_id,
        performed_by=str(user.id),
    )
    return ApiResponse(
        data=StockItemResponse.model_validate(item, from_attributes=True),
    )


@router.post("/stock/{stock_id}/adjust")
async def adjust_stock(
    stock_id: UUID,
    body: AdjustStockRequest,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[StockItemResponse]:
    item = await service.adjust_stock(
        stock_item_id=stock_id,
        new_quantity=body.new_quantity,
        reason=body.reason,
        performed_by=str(user.id),
    )
    return ApiResponse(
        data=StockItemResponse.model_validate(item, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------


@router.get("/categories")
async def list_categories(
    parent_id: UUID | None = None,
    include_all: bool = False,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[CategoryResponse]]:
    cats = await service.list_categories(parent_id=parent_id, include_all=include_all)
    return ApiResponse(
        data=[CategoryResponse.model_validate(c, from_attributes=True) for c in cats],
    )


@router.get("/categories/with-counts")
async def list_categories_with_counts(
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[CategoryWithCount]]:
    cats = await service.list_categories(include_all=True)
    result: list[CategoryWithCount] = []
    for c in cats:
        count = await service.get_part_count_by_category(c.id)
        result.append(
            CategoryWithCount(
                id=c.id,
                name=c.name,
                parent_id=c.parent_id,
                description=c.description,
                part_count=count,
            )
        )
    return ApiResponse(data=result)


@router.get("/categories/{category_id}")
async def get_category(
    category_id: UUID,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[CategoryResponse]:
    cat = await service.get_category(category_id)
    if cat is None:
        raise CategoryNotFoundError(category_id)
    return ApiResponse(
        data=CategoryResponse.model_validate(cat, from_attributes=True),
    )


@router.post("/categories", status_code=201)
async def create_category(
    body: CategoryCreate,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[CategoryResponse]:
    category = Category(
        name=body.name,
        parent_id=body.parent_id,
        description=body.description,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    category = await service.create_category(category)
    return ApiResponse(
        data=CategoryResponse.model_validate(category, from_attributes=True),
    )


@router.patch("/categories/{category_id}")
async def update_category(
    category_id: UUID,
    body: CategoryUpdate,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[CategoryResponse]:
    updates = body.model_dump(exclude_unset=True)
    cat = await service.update_category(category_id, **updates)
    return ApiResponse(
        data=CategoryResponse.model_validate(cat, from_attributes=True),
    )


@router.delete("/categories/{category_id}", status_code=200)
async def delete_category(
    category_id: UUID,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[None]:
    await service.delete_category(category_id)
    return ApiResponse(data=None)


@router.post("/categories/{category_id}/merge")
async def merge_category(
    category_id: UUID,
    body: CategoryMergeRequest,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    count = await service.merge_categories(category_id, body.target_category_id)
    return ApiResponse(data={"merged_part_count": count})


@router.get("/categories/{category_id}/parts")
async def list_parts_in_category(
    category_id: UUID,
    cursor: str | None = None,
    limit: int = Query(default=50, le=200),
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[PartResponse]]:
    cat = await service.get_category(category_id)
    if cat is None:
        raise CategoryNotFoundError(category_id)
    parts_list, next_cursor = await service.list_parts(
        category_id=category_id, cursor=cursor, limit=limit,
    )
    return ApiResponse(
        data=[PartResponse.model_validate(p, from_attributes=True) for p in parts_list],
        meta=Meta(cursor=next_cursor, has_more=next_cursor is not None),
    )


# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------


@router.get("/locations")
async def list_locations(
    parent_id: UUID | None = None,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[LocationResponse]]:
    locs = await service.list_locations(parent_id=parent_id)
    return ApiResponse(
        data=[LocationResponse.model_validate(loc, from_attributes=True) for loc in locs],
    )


@router.get("/locations/{location_id}")
async def get_location(
    location_id: UUID,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[LocationResponse]:
    loc = await service.get_location(location_id)
    if loc is None:
        raise LocationNotFoundError(location_id)
    return ApiResponse(
        data=LocationResponse.model_validate(loc, from_attributes=True),
    )


@router.patch("/locations/{location_id}")
async def update_location(
    location_id: UUID,
    body: LocationUpdate,
    service: InventoryService = Depends(get_inventory_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[LocationResponse]:
    loc = await service.get_location(location_id)
    if loc is None:
        raise LocationNotFoundError(location_id)
    updates = body.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(loc, field_name, value)
    loc.updated_by = str(user.id)
    loc = await service.update_location(loc)
    if "description" in updates:
        await wiki.sync_links_from_markdown(
            "location", loc.id, _location_link_text(loc)
        )
    return ApiResponse(
        data=LocationResponse.model_validate(loc, from_attributes=True),
    )


@router.post("/locations", status_code=201)
async def create_location(
    body: LocationCreate,
    service: InventoryService = Depends(get_inventory_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[LocationResponse]:
    location = Location(
        name=body.name,
        location_type=body.location_type,
        parent_id=body.parent_id,
        row=body.row,
        col=body.col,
        temperature=body.temperature,
        description=body.description,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    location = await service.create_location(location)
    await wiki.sync_links_from_markdown(
        "location", location.id, _location_link_text(location)
    )
    return ApiResponse(
        data=LocationResponse.model_validate(location, from_attributes=True),
    )


@router.get("/locations/{location_id}/grid")
async def get_location_grid(
    location_id: UUID,
    service: InventoryService = Depends(get_inventory_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[list[StockItemResponse | None]]]:
    loc = await service.get_location(location_id)
    if loc is None:
        raise LocationNotFoundError(location_id)
    grid = await service.get_location_grid(location_id)
    response_grid: list[list[StockItemResponse | None]] = []
    for row in grid:
        response_row: list[StockItemResponse | None] = []
        for cell in row:
            if cell is not None:
                response_row.append(
                    StockItemResponse.model_validate(cell, from_attributes=True)
                )
            else:
                response_row.append(None)
        response_grid.append(response_row)
    return ApiResponse(data=response_grid)
