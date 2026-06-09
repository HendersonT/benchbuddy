from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    PrimerCreate,
    PrimerResponse,
    PrimerUpdate,
)
from src.dependencies import get_plasmid_service, get_wiki_service
from src.domain.plasmids.errors import PrimerNotFoundError
from src.domain.plasmids.services import PlasmidService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["primers"])


@router.get("/primers")
async def list_primers(
    search: str | None = None,
    plasmid_id: UUID | None = None,
    limit: int = Query(default=50, le=200),
    service: PlasmidService = Depends(get_plasmid_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[PrimerResponse]]:
    primers = await service.list_primers(search=search, plasmid_id=plasmid_id, limit=limit)
    return ApiResponse(
        data=[PrimerResponse.model_validate(p, from_attributes=True) for p in primers],
    )


@router.get("/primers/{primer_id}")
async def get_primer(
    primer_id: UUID,
    service: PlasmidService = Depends(get_plasmid_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[PrimerResponse]:
    primer = await service.get_primer(primer_id)
    if primer is None:
        raise PrimerNotFoundError(primer_id)
    return ApiResponse(
        data=PrimerResponse.model_validate(primer, from_attributes=True),
    )


@router.patch("/primers/{primer_id}")
async def update_primer(
    primer_id: UUID,
    body: PrimerUpdate,
    service: PlasmidService = Depends(get_plasmid_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[PrimerResponse]:
    primer = await service.get_primer(primer_id)
    if primer is None:
        raise PrimerNotFoundError(primer_id)
    updates = body.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(primer, field_name, value)
    primer.updated_by = str(user.id)
    updated = await service.update_primer(primer)
    if "description" in updates:
        await wiki.sync_links_from_markdown(
            "primer", updated.id, updated.description or ""
        )
    return ApiResponse(
        data=PrimerResponse.model_validate(updated, from_attributes=True),
    )


@router.post("/primers", status_code=201)
async def create_primer(
    body: PrimerCreate,
    service: PlasmidService = Depends(get_plasmid_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[PrimerResponse]:
    primer = await service.create_primer(
        name=body.name,
        sequence=body.sequence,
        description=body.description,
        melting_temp=body.melting_temp,
        plasmid_id=body.plasmid_id,
        direction=body.direction,
        purpose=body.purpose,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown(
        "primer", primer.id, primer.description or ""
    )
    return ApiResponse(
        data=PrimerResponse.model_validate(primer, from_attributes=True),
    )
