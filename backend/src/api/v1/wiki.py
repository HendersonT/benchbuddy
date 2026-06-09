from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from src.api.auth import AuthUser, get_current_user
from src.api.schemas import ApiResponse, Meta
from src.dependencies import get_wiki_service
from src.domain.wiki.entities import KNOWN_ENTITY_TYPES
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1/wiki", tags=["wiki"])


class WikiSuggestionResponse(BaseModel):
    type: str
    id: UUID
    name: str
    subtitle: str = ""


class WikiBacklinkResponse(BaseModel):
    source_type: str
    source_id: UUID
    source_name: str
    target_text: str


@router.get("/suggestions", response_model=ApiResponse[list[WikiSuggestionResponse]])
async def suggest(
    q: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(10, ge=1, le=50),
    _: AuthUser = Depends(get_current_user),
    svc: WikiService = Depends(get_wiki_service),
) -> ApiResponse[list[WikiSuggestionResponse]]:
    hits = await svc.suggest(q, limit=limit)
    data = [
        WikiSuggestionResponse(type=h.type, id=h.id, name=h.name, subtitle=h.subtitle)
        for h in hits
    ]
    return ApiResponse(data=data, meta=Meta(total=len(data)))


@router.get("/resolve", response_model=ApiResponse[WikiSuggestionResponse | None])
async def resolve(
    text: str = Query(..., min_length=1, max_length=200),
    _: AuthUser = Depends(get_current_user),
    svc: WikiService = Depends(get_wiki_service),
) -> ApiResponse[WikiSuggestionResponse | None]:
    hit = await svc.resolve(text)
    if hit is None:
        return ApiResponse(data=None)
    return ApiResponse(
        data=WikiSuggestionResponse(
            type=hit.type, id=hit.id, name=hit.name, subtitle=hit.subtitle
        )
    )


@router.get(
    "/backlinks/{type}/{id}",
    response_model=ApiResponse[list[WikiBacklinkResponse]],
)
async def backlinks(
    type: str,
    id: UUID,
    _: AuthUser = Depends(get_current_user),
    svc: WikiService = Depends(get_wiki_service),
) -> ApiResponse[list[WikiBacklinkResponse]]:
    if type not in KNOWN_ENTITY_TYPES:
        raise HTTPException(status_code=400, detail=f"unknown entity type: {type}")
    rows = await svc.backlinks(type, id)
    data = [
        WikiBacklinkResponse(
            source_type=r.source_type,
            source_id=r.source_id,
            source_name=r.source_name,
            target_text=r.target_text,
        )
        for r in rows
    ]
    return ApiResponse(data=data, meta=Meta(total=len(data)))
