from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from src.adapters.barcode.generator import BarcodeGenerator, VALID_TYPES
from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import ApiResponse
from src.dependencies import get_purchasing_service
from src.domain.purchasing.services import PurchasingService

router = APIRouter(prefix="/api/v1/barcode", tags=["barcode"])

_generator = BarcodeGenerator()


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------


class ResolveRequest(BaseModel):
    data: str  # Raw scanned string (BB:{type}:{uuid} or a commercial UPC/SKU)


class ResolveResponse(BaseModel):
    type: str  # "stock", "part", "equipment", "location", "supplier_part"
    id: str  # UUID string


class LabelItem(BaseModel):
    id: str  # Entity UUID
    name: str
    details: str = ""


class LabelSheetRequest(BaseModel):
    items: list[LabelItem]
    page_size: str = "letter"


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("/resolve")
async def resolve_barcode(
    body: ResolveRequest,
    service: PurchasingService = Depends(get_purchasing_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ResolveResponse]:
    """Resolve a scanned barcode or QR code to a BenchBuddy entity.

    The endpoint first attempts to parse the BenchBuddy ``BB:{type}:{uuid}``
    format.  If that fails it falls back to a SupplierPart SKU lookup
    (useful for commercial UPC/EAN barcodes printed on reagent packaging).
    """
    # 1. Try the BenchBuddy QR format
    result = _generator.resolve(body.data)
    if result is not None:
        return ApiResponse(
            data=ResolveResponse(type=result["type"], id=result["id"]),
        )

    # 2. Fall back to SupplierPart SKU lookup
    supplier_part = await service.get_supplier_part_by_sku(body.data.strip())
    if supplier_part is not None:
        return ApiResponse(
            data=ResolveResponse(
                type="part",
                id=str(supplier_part.part_id),
            ),
        )

    # 3. Not found
    return JSONResponse(
        status_code=404,
        content={
            "data": None,
            "meta": {},
            "errors": [
                {
                    "code": "BARCODE_NOT_FOUND",
                    "message": f"Could not resolve barcode data: {body.data}",
                }
            ],
        },
    )


@router.get("/generate/{entity_type}/{entity_id}")
async def generate_qr(
    entity_type: str,
    entity_id: UUID,
    user: AuthUser = Depends(get_current_user),
) -> Response:
    """Generate a QR code PNG for a given entity.

    ``entity_type`` must be one of: ``stock``, ``part``, ``equipment``,
    ``location``.
    """
    if entity_type not in VALID_TYPES:
        return JSONResponse(
            status_code=400,
            content={
                "data": None,
                "meta": {},
                "errors": [
                    {
                        "code": "INVALID_ENTITY_TYPE",
                        "message": (
                            f"Invalid entity type '{entity_type}'. "
                            f"Must be one of: {', '.join(sorted(VALID_TYPES))}."
                        ),
                    }
                ],
            },
        )

    qr_data = f"BB:{entity_type}:{entity_id}"
    png_bytes = _generator.generate_qr(qr_data)
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="{entity_type}_{entity_id}.png"'},
    )


@router.post("/labels")
async def generate_label_sheet(
    body: LabelSheetRequest,
    user: AuthUser = Depends(require_writer),
) -> Response:
    """Generate a printable PDF sheet of QR code labels."""
    items_dicts = [item.model_dump() for item in body.items]
    pdf_bytes = _generator.generate_label_sheet(items_dicts, page_size=body.page_size)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="labels.pdf"'},
    )
