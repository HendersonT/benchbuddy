from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, UploadFile, File

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.utils.http import content_disposition
from src.config import settings
from src.api.schemas import (
    ApiResponse,
    Meta,
    PlasmidCreate,
    PlasmidResponse,
    PlasmidUpdate,
    PrimerResponse,
)
from src.dependencies import get_plasmid_service, get_wiki_service
from src.domain.plasmids.errors import PlasmidNotFoundError
from src.domain.plasmids.services import PlasmidService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["plasmids"])


def _plasmid_link_text(plasmid) -> str:
    """Concatenate the markdown surfaces we want to extract wiki-links from."""
    parts = [plasmid.description or "", plasmid.insert_description or ""]
    return "\n\n".join(p for p in parts if p)


@router.post("/plasmids/ingest", status_code=200)
async def ingest_genbank_files(
    files: list[UploadFile] = File(...),
    service: PlasmidService = Depends(get_plasmid_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    """Bulk ingest GenBank files — creates/updates/skips plasmids as appropriate."""
    results: dict[str, list[str]] = {"created": [], "updated": [], "unchanged": [], "errors": []}
    for f in files:
        content = (await f.read()).decode("utf-8")
        result = await service.ingest_genbank(
            content, filename=f.filename or "", actor=str(user.id)
        )
        status = result.get("status", "error")
        name = result.get("name", f.filename or "unknown")
        if status in results:
            results[status].append(name)
        else:
            results["errors"].append(f"{name}: {result.get('detail', 'unknown error')}")
    return ApiResponse(data=results)


@router.post("/plasmids", status_code=201)
async def create_plasmid(
    body: PlasmidCreate,
    service: PlasmidService = Depends(get_plasmid_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[PlasmidResponse]:
    plasmid = await service.create_plasmid(
        name=body.name,
        description=body.description,
        backbone=body.backbone,
        resistance=body.resistance,
        insert_description=body.insert_description,
        creator=body.creator,
        size_bp=body.size_bp,
        location_id=body.location_id,
        tags=body.tags,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown("plasmid", plasmid.id, _plasmid_link_text(plasmid))
    return ApiResponse(
        data=PlasmidResponse.model_validate(plasmid, from_attributes=True),
    )


@router.get("/plasmids")
async def list_plasmids(
    search: str | None = None,
    resistance: str | None = None,
    status: str | None = None,
    include_archived: bool = False,
    exclude_tag: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, le=200),
    sort_by: str = Query(default="lab_id"),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    service: PlasmidService = Depends(get_plasmid_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[PlasmidResponse]]:
    plasmids, total = await service.list_plasmids(
        search=search, resistance=resistance, status=status,
        include_archived=include_archived, limit=page_size,
        page=page, sort_by=sort_by, sort_dir=sort_dir,
        exclude_tag=exclude_tag,
    )
    return ApiResponse(
        data=[PlasmidResponse.model_validate(p, from_attributes=True) for p in plasmids],
        meta=Meta(total=total, page=page, page_size=page_size),
    )


@router.get("/plasmids/{plasmid_id}")
async def get_plasmid(
    plasmid_id: UUID,
    service: PlasmidService = Depends(get_plasmid_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[PlasmidResponse]:
    plasmid = await service.get_plasmid(plasmid_id)
    if plasmid is None:
        raise PlasmidNotFoundError(plasmid_id)
    return ApiResponse(
        data=PlasmidResponse.model_validate(plasmid, from_attributes=True),
    )


@router.patch("/plasmids/{plasmid_id}")
async def update_plasmid(
    plasmid_id: UUID,
    body: PlasmidUpdate,
    service: PlasmidService = Depends(get_plasmid_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[PlasmidResponse]:
    plasmid = await service.get_plasmid(plasmid_id)
    if plasmid is None:
        raise PlasmidNotFoundError(plasmid_id)

    updates = body.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(plasmid, field_name, value)
    plasmid.updated_by = str(user.id)

    updated = await service.update_plasmid(plasmid)
    if "description" in updates or "insert_description" in updates:
        await wiki.sync_links_from_markdown(
            "plasmid", updated.id, _plasmid_link_text(updated)
        )
    return ApiResponse(
        data=PlasmidResponse.model_validate(updated, from_attributes=True),
    )


@router.delete("/plasmids/{plasmid_id}", status_code=200)
async def archive_plasmid(
    plasmid_id: UUID,
    service: PlasmidService = Depends(get_plasmid_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[PlasmidResponse]:
    plasmid = await service.archive_plasmid(plasmid_id)
    return ApiResponse(
        data=PlasmidResponse.model_validate(plasmid, from_attributes=True),
    )


@router.post("/plasmids/{plasmid_id}/genbank", status_code=201)
async def upload_genbank(
    plasmid_id: UUID,
    request: Request,
    service: PlasmidService = Depends(get_plasmid_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[PlasmidResponse]:
    # Whole-plasmid GenBank files are typically <100 KB; cap the body at the
    # same MAX_UPLOAD_SIZE the file-upload endpoint uses so a misbehaving
    # client can't push gigabytes of UTF-8 into the API process memory.
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit():
        if int(content_length) > settings.max_upload_size:
            raise HTTPException(
                status_code=413, detail="GenBank payload exceeds maximum upload size"
            )
    body = await request.body()
    if len(body) > settings.max_upload_size:
        raise HTTPException(
            status_code=413, detail="GenBank payload exceeds maximum upload size"
        )
    content = body.decode("utf-8")
    try:
        plasmid = await service.upload_genbank(plasmid_id, content, updated_by=str(user.id))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return ApiResponse(
        data=PlasmidResponse.model_validate(plasmid, from_attributes=True),
    )


@router.get("/plasmids/{plasmid_id}/genbank")
async def get_genbank(
    plasmid_id: UUID,
    service: PlasmidService = Depends(get_plasmid_service),
    user: AuthUser = Depends(get_current_user),
) -> Response:
    plasmid, sequence = await service.get_plasmid_with_sequence(plasmid_id)
    if sequence is None:
        return Response(status_code=404, content="No GenBank file uploaded")
    return Response(
        content=sequence,
        media_type="text/plain",
        headers={"Content-Disposition": content_disposition(f"{plasmid.name}.gb")},
    )


@router.get("/plasmids/{plasmid_id}/primers")
async def get_plasmid_primers(
    plasmid_id: UUID,
    service: PlasmidService = Depends(get_plasmid_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[PrimerResponse]]:
    primers = await service.get_primers_for_plasmid(plasmid_id)
    return ApiResponse(
        data=[PrimerResponse.model_validate(p, from_attributes=True) for p in primers],
        meta=Meta(total=len(primers)),
    )
