from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    CollectionCreate,
    CollectionDetailResponse,
    CollectionResponse,
    CollectionUpdate,
    Meta,
    ReferenceCreate,
    ReferenceResponse,
    ReferenceUpdate,
)
from src.dependencies import get_reference_service, get_wiki_service
from src.domain.references.entities import Collection, Reference
from src.domain.references.errors import CollectionNotFoundError, ReferenceNotFoundError
from src.domain.references.services import ReferenceService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["references"])


def _reference_link_text(ref) -> str:
    parts = [ref.abstract or "", ref.notes or ""]
    return "\n\n".join(p for p in parts if p)


# ---------------------------------------------------------------------------
# References
# ---------------------------------------------------------------------------


@router.get("/references/tags")
async def list_reference_tags(
    service: ReferenceService = Depends(get_reference_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[str]]:
    tags = await service.get_all_tags()
    return ApiResponse(data=tags)


@router.get("/references")
async def list_references(
    search: str | None = None,
    reference_type: str | None = None,
    collection_id: UUID | None = None,
    tag: str | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    service: ReferenceService = Depends(get_reference_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ReferenceResponse]]:
    refs, total = await service.list_references(
        search=search,
        reference_type=reference_type,
        collection_id=collection_id,
        tag=tag,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(
        data=[ReferenceResponse.model_validate(r, from_attributes=True) for r in refs],
        meta=Meta(total=total, has_more=(offset + limit) < total),
    )


@router.get("/references/{ref_id}")
async def get_reference(
    ref_id: UUID,
    service: ReferenceService = Depends(get_reference_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[ReferenceResponse]:
    ref = await service.get_reference(ref_id)
    if ref is None:
        raise HTTPException(status_code=404, detail="Reference not found")
    return ApiResponse(
        data=ReferenceResponse.model_validate(ref, from_attributes=True),
    )


@router.post("/references", status_code=201)
async def create_reference(
    body: ReferenceCreate,
    service: ReferenceService = Depends(get_reference_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ReferenceResponse]:
    ref = Reference(
        title=body.title,
        authors=body.authors,
        year=body.year,
        journal=body.journal,
        doi=body.doi,
        pubmed_id=body.pubmed_id,
        abstract=body.abstract,
        reference_type=body.reference_type,
        url=body.url,
        notes=body.notes,
        tags=body.tags,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    ref = await service.create_reference(ref)
    await wiki.sync_links_from_markdown(
        "reference", ref.id, _reference_link_text(ref)
    )
    return ApiResponse(
        data=ReferenceResponse.model_validate(ref, from_attributes=True),
    )


@router.patch("/references/{ref_id}")
async def update_reference(
    ref_id: UUID,
    body: ReferenceUpdate,
    service: ReferenceService = Depends(get_reference_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ReferenceResponse]:
    updates = body.model_dump(exclude_unset=True)
    try:
        ref = await service.update_reference(
            ref_id,
            updated_by=str(user.id),
            **updates,
        )
    except ReferenceNotFoundError:
        raise HTTPException(status_code=404, detail="Reference not found")
    if "abstract" in updates or "notes" in updates:
        await wiki.sync_links_from_markdown(
            "reference", ref.id, _reference_link_text(ref)
        )
    return ApiResponse(
        data=ReferenceResponse.model_validate(ref, from_attributes=True),
    )


@router.delete("/references/{ref_id}")
async def delete_reference(
    ref_id: UUID,
    service: ReferenceService = Depends(get_reference_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    try:
        await service.delete_reference(ref_id)
    except ReferenceNotFoundError:
        raise HTTPException(status_code=404, detail="Reference not found")
    return ApiResponse(data={"archived": True})


# ---------------------------------------------------------------------------
# Collections
# ---------------------------------------------------------------------------


@router.get("/collections")
async def list_collections(
    limit: int = Query(default=50, le=200),
    service: ReferenceService = Depends(get_reference_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[CollectionResponse]]:
    cols = await service.list_collections(limit=limit)
    return ApiResponse(
        data=[
            CollectionResponse.model_validate(c, from_attributes=True)
            for c in cols
        ],
    )


@router.get("/collections/{col_id}")
async def get_collection(
    col_id: UUID,
    service: ReferenceService = Depends(get_reference_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[CollectionDetailResponse]:
    col = await service.get_collection(col_id)
    if col is None:
        raise HTTPException(status_code=404, detail="Collection not found")
    try:
        refs = await service.get_collection_references(col_id)
    except CollectionNotFoundError:
        raise HTTPException(status_code=404, detail="Collection not found")
    col_resp = CollectionResponse.model_validate(col, from_attributes=True)
    col_resp.reference_count = len(refs)
    return ApiResponse(
        data=CollectionDetailResponse(
            collection=col_resp,
            references=[
                ReferenceResponse.model_validate(r, from_attributes=True)
                for r in refs
            ],
        ),
    )


@router.post("/collections", status_code=201)
async def create_collection(
    body: CollectionCreate,
    service: ReferenceService = Depends(get_reference_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[CollectionResponse]:
    col = Collection(
        name=body.name,
        description=body.description,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    col = await service.create_collection(col)
    await wiki.sync_links_from_markdown(
        "collection", col.id, col.description or ""
    )
    return ApiResponse(
        data=CollectionResponse.model_validate(col, from_attributes=True),
    )


@router.patch("/collections/{col_id}")
async def update_collection(
    col_id: UUID,
    body: CollectionUpdate,
    service: ReferenceService = Depends(get_reference_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[CollectionResponse]:
    updates = body.model_dump(exclude_unset=True)
    try:
        col = await service.update_collection(
            col_id,
            updated_by=str(user.id),
            **updates,
        )
    except CollectionNotFoundError:
        raise HTTPException(status_code=404, detail="Collection not found")
    if "description" in updates:
        await wiki.sync_links_from_markdown(
            "collection", col.id, col.description or ""
        )
    return ApiResponse(
        data=CollectionResponse.model_validate(col, from_attributes=True),
    )


@router.delete("/collections/{col_id}")
async def delete_collection(
    col_id: UUID,
    service: ReferenceService = Depends(get_reference_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    try:
        await service.delete_collection(col_id)
    except CollectionNotFoundError:
        raise HTTPException(status_code=404, detail="Collection not found")
    return ApiResponse(data={"archived": True})


@router.post("/collections/{col_id}/references", status_code=201)
async def add_reference_to_collection(
    col_id: UUID,
    ref_id: UUID = Query(...),
    service: ReferenceService = Depends(get_reference_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    try:
        await service.add_to_collection(ref_id, col_id)
    except ReferenceNotFoundError:
        raise HTTPException(status_code=404, detail="Reference not found")
    except CollectionNotFoundError:
        raise HTTPException(status_code=404, detail="Collection not found")
    return ApiResponse(data={"added": True})


@router.delete("/collections/{col_id}/references/{ref_id}")
async def remove_reference_from_collection(
    col_id: UUID,
    ref_id: UUID,
    service: ReferenceService = Depends(get_reference_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    await service.remove_from_collection(ref_id, col_id)
    return ApiResponse(data={"removed": True})
