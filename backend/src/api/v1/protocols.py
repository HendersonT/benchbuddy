from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    Meta,
    ProtocolCreate,
    ProtocolDetailResponse,
    ProtocolResponse,
    ProtocolStepResponse,
    ProtocolUpdateRequest,
    ProtocolVersionResponse,
)
from src.dependencies import get_protocol_service, get_wiki_service
from src.domain.protocols.errors import ProtocolNotFoundError
from src.domain.protocols.services import ProtocolService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["protocols"])


# ---------------------------------------------------------------------------
# Protocols
# ---------------------------------------------------------------------------


@router.get("/protocols")
async def list_protocols(
    category: str | None = None,
    search: str | None = None,
    author: str | None = None,
    include_archived: bool = False,
    cursor: str | None = None,
    limit: int = Query(default=50, le=200),
    service: ProtocolService = Depends(get_protocol_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ProtocolResponse]]:
    protos, next_cursor = await service.list_protocols(
        category=category,
        search=search,
        author=author,
        include_archived=include_archived,
        cursor=cursor,
        limit=limit,
    )
    return ApiResponse(
        data=[ProtocolResponse.model_validate(p, from_attributes=True) for p in protos],
        meta=Meta(cursor=next_cursor, has_more=next_cursor is not None),
    )


@router.get("/protocols/{protocol_id}")
async def get_protocol(
    protocol_id: UUID,
    service: ProtocolService = Depends(get_protocol_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[ProtocolDetailResponse]:
    proto, version, steps = await service.get_protocol_with_steps(protocol_id)
    return ApiResponse(
        data=ProtocolDetailResponse(
            protocol=ProtocolResponse.model_validate(proto, from_attributes=True),
            version=ProtocolVersionResponse.model_validate(version, from_attributes=True),
            steps=[ProtocolStepResponse.model_validate(s, from_attributes=True) for s in steps],
        ),
    )


@router.get("/protocols/{protocol_id}/versions")
async def list_versions(
    protocol_id: UUID,
    service: ProtocolService = Depends(get_protocol_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ProtocolVersionResponse]]:
    proto = await service.get_protocol(protocol_id)
    if proto is None:
        raise ProtocolNotFoundError(protocol_id)
    versions = await service.get_versions(protocol_id)
    return ApiResponse(
        data=[ProtocolVersionResponse.model_validate(v, from_attributes=True) for v in versions],
    )


@router.get("/protocols/{protocol_id}/versions/{version_id}")
async def get_version_detail(
    protocol_id: UUID,
    version_id: UUID,
    service: ProtocolService = Depends(get_protocol_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[ProtocolDetailResponse]:
    proto, version, steps = await service.get_protocol_with_steps(
        protocol_id, version_id=version_id,
    )
    return ApiResponse(
        data=ProtocolDetailResponse(
            protocol=ProtocolResponse.model_validate(proto, from_attributes=True),
            version=ProtocolVersionResponse.model_validate(version, from_attributes=True),
            steps=[ProtocolStepResponse.model_validate(s, from_attributes=True) for s in steps],
        ),
    )


def _protocol_link_text(proto, steps: list | None = None) -> str:
    """Concatenate the markdown surfaces we want to extract wiki-links from."""
    parts: list[str] = [proto.description or ""]
    for s in steps or []:
        if isinstance(s, dict):
            parts.append(s.get("description") or "")
            parts.append(s.get("warnings") or "")
        else:
            parts.append(getattr(s, "description", "") or "")
            parts.append(getattr(s, "warnings", "") or "")
    return "\n\n".join(p for p in parts if p)


@router.post("/protocols", status_code=201)
async def create_protocol(
    body: ProtocolCreate,
    service: ProtocolService = Depends(get_protocol_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ProtocolResponse]:
    proto = await service.create_protocol(
        name=body.name,
        description=body.description,
        category=body.category,
        author=user.name or str(user.id),
        steps=[s.model_dump() for s in body.steps],
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown(
        "protocol", proto.id, _protocol_link_text(proto, [s.model_dump() for s in body.steps])
    )
    return ApiResponse(
        data=ProtocolResponse.model_validate(proto, from_attributes=True),
    )


@router.put("/protocols/{protocol_id}")
async def update_protocol(
    protocol_id: UUID,
    body: ProtocolUpdateRequest,
    service: ProtocolService = Depends(get_protocol_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ProtocolResponse]:
    proto = await service.update_protocol(
        protocol_id=protocol_id,
        changelog=body.changelog,
        steps=[s.model_dump() for s in body.steps],
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown(
        "protocol", proto.id, _protocol_link_text(proto, [s.model_dump() for s in body.steps])
    )
    return ApiResponse(
        data=ProtocolResponse.model_validate(proto, from_attributes=True),
    )


@router.delete("/protocols/{protocol_id}")
async def archive_protocol(
    protocol_id: UUID,
    service: ProtocolService = Depends(get_protocol_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ProtocolResponse]:
    proto = await service.archive_protocol(protocol_id, updated_by=str(user.id))
    return ApiResponse(
        data=ProtocolResponse.model_validate(proto, from_attributes=True),
    )
