from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, UploadFile, File

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    Meta,
    POLineResponse,
    PurchaseOrderResponse,
    SupplierCreate,
    SupplierPartResponse,
    SupplierResponse,
    SupplierUpdate,
)
from src.dependencies import get_purchasing_service, get_po_csv_importer, get_wiki_service
from src.domain.purchasing.errors import PurchaseOrderNotFoundError, SupplierNotFoundError
from src.domain.purchasing.services import PurchasingService
from src.domain.purchasing.po_csv_import import (
    PoCsvImporter,
    decode_csv_bytes,
    is_po_csv_format,
)
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["purchasing"])


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------


@router.get("/suppliers")
async def list_suppliers(
    service: PurchasingService = Depends(get_purchasing_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[SupplierResponse]]:
    suppliers = await service.list_suppliers(include_archived=False)
    return ApiResponse(
        data=[SupplierResponse.model_validate(s, from_attributes=True) for s in suppliers],
    )


@router.get("/suppliers/{supplier_id}")
async def get_supplier(
    supplier_id: UUID,
    service: PurchasingService = Depends(get_purchasing_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[dict]:
    supplier = await service.get_supplier(supplier_id)
    if supplier is None:
        raise SupplierNotFoundError(supplier_id)

    supplier_parts = await service.get_supplier_parts(supplier_id)
    return ApiResponse(
        data={
            "supplier": SupplierResponse.model_validate(supplier, from_attributes=True).model_dump(mode="json"),
            "supplier_parts": [
                SupplierPartResponse.model_validate(sp, from_attributes=True).model_dump(mode="json")
                for sp in supplier_parts
            ],
        },
    )


@router.patch("/suppliers/{supplier_id}")
async def update_supplier(
    supplier_id: UUID,
    body: SupplierUpdate,
    service: PurchasingService = Depends(get_purchasing_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[SupplierResponse]:
    supplier = await service.get_supplier(supplier_id)
    if supplier is None:
        raise SupplierNotFoundError(supplier_id)
    updates = body.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(supplier, field_name, value)
    supplier.updated_by = str(user.id)
    supplier = await service.update_supplier(supplier)
    if "description" in updates:
        await wiki.sync_links_from_markdown(
            "supplier", supplier.id, supplier.description or ""
        )
    return ApiResponse(
        data=SupplierResponse.model_validate(supplier, from_attributes=True),
    )


@router.post("/suppliers", status_code=201)
async def create_supplier(
    body: SupplierCreate,
    service: PurchasingService = Depends(get_purchasing_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[SupplierResponse]:
    supplier = await service.create_supplier(
        name=body.name,
        description=body.description,
        website=body.website,
        phone=body.phone,
        address=body.address,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown(
        "supplier", supplier.id, supplier.description or ""
    )
    return ApiResponse(
        data=SupplierResponse.model_validate(supplier, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Purchase Orders
# ---------------------------------------------------------------------------


@router.get("/purchase-orders")
async def list_purchase_orders(
    supplier_id: UUID | None = None,
    status: str | None = None,
    search: str | None = None,
    cursor: str | None = None,
    limit: int = Query(default=50, le=200),
    service: PurchasingService = Depends(get_purchasing_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[PurchaseOrderResponse]]:
    orders, next_cursor = await service.list_purchase_orders(
        supplier_id=supplier_id,
        status=status,
        search=search,
        cursor=cursor,
        limit=limit,
    )
    # Batch-aggregate line totals/counts in one query (no per-PO round-trips).
    aggregates = await service.get_po_aggregates([o.id for o in orders])
    responses = []
    for o in orders:
        resp = PurchaseOrderResponse.model_validate(o, from_attributes=True)
        agg = aggregates.get(o.id)
        if agg is not None:
            resp.total = agg["total"]
            resp.line_count = agg["line_count"]
        responses.append(resp)
    return ApiResponse(
        data=responses,
        meta=Meta(cursor=next_cursor, has_more=next_cursor is not None),
    )


@router.post("/purchase-orders/import", status_code=201)
async def import_purchase_orders(
    file: UploadFile = File(...),
    service: PurchasingService = Depends(get_purchasing_service),
    importer: PoCsvImporter = Depends(get_po_csv_importer),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    content = await file.read()
    csv_content = decode_csv_bytes(content)

    # Peek at the header to decide which importer to dispatch to.
    import csv as _csv
    import io as _io

    sniff_reader = _csv.reader(_io.StringIO(csv_content))
    try:
        header = next(sniff_reader)
    except StopIteration:
        header = []

    if is_po_csv_format(header):
        result = await importer.run(csv_content)
        return ApiResponse(data={"format": "po_csv", **result.to_dict()})

    result = await service.import_csv(csv_content)
    return ApiResponse(data={"format": "legacy", **result})


@router.get("/purchase-orders/{po_id}")
async def get_purchase_order(
    po_id: UUID,
    service: PurchasingService = Depends(get_purchasing_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[dict]:
    po = await service.get_purchase_order(po_id)
    if po is None:
        raise PurchaseOrderNotFoundError(po_id)

    lines = await service.get_po_lines(po_id)
    # Batch-fetch part name/ipn for all lines (no N+1).
    part_ids = list({line.part_id for line in lines if line.part_id is not None})
    part_info = await service.get_part_info_for_lines(part_ids)

    line_responses = []
    for line in lines:
        resp = POLineResponse.model_validate(line, from_attributes=True)
        info = part_info.get(line.part_id)
        if info is not None:
            resp.part_name = info["name"]
            resp.part_ipn = info["ipn"]
        line_responses.append(resp.model_dump(mode="json"))

    return ApiResponse(
        data={
            "purchase_order": PurchaseOrderResponse.model_validate(po, from_attributes=True).model_dump(mode="json"),
            "lines": line_responses,
        },
    )


# ---------------------------------------------------------------------------
# Price History (scoped to a part)
# ---------------------------------------------------------------------------


@router.get("/parts/{part_id}/price-history")
async def get_price_history(
    part_id: UUID,
    service: PurchasingService = Depends(get_purchasing_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[POLineResponse]]:
    lines = await service.get_price_history(part_id)
    return ApiResponse(
        data=[POLineResponse.model_validate(line, from_attributes=True) for line in lines],
    )
