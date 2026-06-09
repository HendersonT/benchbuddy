from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    DailyActivityResponse,
    JournalEntryCreate,
    JournalEntryDetailResponse,
    JournalEntryResponse,
    JournalEntryUpdate,
    JournalLinkCreate,
    JournalLinkResponse,
    Meta,
)
from src.dependencies import get_journal_service, get_user_repository, get_wiki_service
from src.domain.journal.entities import JournalEntry
from src.domain.journal.errors import JournalEntryNotFoundError
from src.domain.journal.services import JournalService
from src.domain.people.ports import UserRepository
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["journal"])


async def _resolve_author_names(
    entries: list[JournalEntry], user_repo: UserRepository
) -> dict[UUID, str]:
    unique_ids = {e.author_id for e in entries if e.author_id is not None}
    name_map: dict[UUID, str] = {}
    for uid in unique_ids:
        record = await user_repo.get_by_id(uid)
        if record is not None:
            name_map[uid] = record.name
    return name_map


def _entry_to_response(
    entry: JournalEntry, name_map: dict[UUID, str]
) -> JournalEntryResponse:
    response = JournalEntryResponse.model_validate(entry, from_attributes=True)
    response.author_name = name_map.get(entry.author_id)
    return response


# ---------------------------------------------------------------------------
# Journal Entries
# ---------------------------------------------------------------------------


@router.post("/journal", status_code=201)
async def create_journal_entry(
    body: JournalEntryCreate,
    service: JournalService = Depends(get_journal_service),
    user_repo: UserRepository = Depends(get_user_repository),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[JournalEntryResponse]:
    entry = await service.create_entry(
        author_id=body.author_id or user.id,
        title=body.title,
        content=body.content,
        entry_date=body.date,
        project_id=body.project_id,
        tags=body.tags,
        status=body.status,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown("journal", entry.id, entry.content)
    name_map = await _resolve_author_names([entry], user_repo)
    return ApiResponse(data=_entry_to_response(entry, name_map))


@router.get("/journal")
async def list_journal_entries(
    author_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    project_id: UUID | None = None,
    status: str | None = None,
    search: str | None = None,
    tags: str | None = None,
    cursor: str | None = None,
    limit: int = Query(default=50, le=2000),
    service: JournalService = Depends(get_journal_service),
    user_repo: UserRepository = Depends(get_user_repository),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[JournalEntryResponse]]:
    tag_list = [t.strip() for t in tags.split(",")] if tags else None
    entries, next_cursor = await service.list_entries(
        author_id=author_id,
        date_from=date_from,
        date_to=date_to,
        project_id=project_id,
        status=status,
        search=search,
        tags=tag_list,
        cursor=cursor,
        limit=limit,
    )
    name_map = await _resolve_author_names(entries, user_repo)
    return ApiResponse(
        data=[_entry_to_response(e, name_map) for e in entries],
        meta=Meta(cursor=next_cursor, has_more=next_cursor is not None),
    )


@router.get("/journal/daily-activity")
async def daily_activity(
    date: date,
    author_id: UUID,
    service: JournalService = Depends(get_journal_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[DailyActivityResponse]:
    # We need the author name for querying — use the user's name if author_id matches,
    # otherwise pass the name from a user lookup. For now, accept an author_name param
    # or derive from current user.
    activity = await service.get_daily_activity(
        author_name=user.name,
        activity_date=date,
    )
    return ApiResponse(
        data=DailyActivityResponse(
            chore_completions=activity.chore_completions,
            experiments=activity.experiments,
        ),
    )


@router.get("/journal/{entry_id}")
async def get_journal_entry(
    entry_id: UUID,
    service: JournalService = Depends(get_journal_service),
    user_repo: UserRepository = Depends(get_user_repository),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[JournalEntryDetailResponse]:
    entry = await service.get_entry(entry_id)
    if entry is None:
        raise JournalEntryNotFoundError(entry_id)

    links = await service.get_links(entry_id)
    activity = await service.get_daily_activity(
        author_name=user.name,
        activity_date=entry.date,
    )

    name_map = await _resolve_author_names([entry], user_repo)
    base_response = _entry_to_response(entry, name_map)
    return ApiResponse(
        data=JournalEntryDetailResponse(
            **base_response.model_dump(),
            links=[JournalLinkResponse.model_validate(lk, from_attributes=True) for lk in links],
            auto_activity=DailyActivityResponse(
                chore_completions=activity.chore_completions,
                experiments=activity.experiments,
            ),
        ),
    )


@router.patch("/journal/{entry_id}")
async def update_journal_entry(
    entry_id: UUID,
    body: JournalEntryUpdate,
    service: JournalService = Depends(get_journal_service),
    user_repo: UserRepository = Depends(get_user_repository),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[JournalEntryResponse]:
    updates = body.model_dump(exclude_unset=True)
    if "date" in updates:
        updates["entry_date"] = updates.pop("date")
    entry = await service.update_entry(
        entry_id=entry_id, updated_by=str(user.id), **updates
    )
    if "content" in updates:
        await wiki.sync_links_from_markdown("journal", entry.id, entry.content)
    name_map = await _resolve_author_names([entry], user_repo)
    return ApiResponse(data=_entry_to_response(entry, name_map))


@router.delete("/journal/{entry_id}")
async def archive_journal_entry(
    entry_id: UUID,
    service: JournalService = Depends(get_journal_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[JournalEntryResponse]:
    entry = await service.get_entry(entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Journal entry not found")
    if entry.author_id != user.id and user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only the author or an admin can archive this entry",
        )
    entry = await service.archive_entry(entry_id, updated_by=str(user.id))
    return ApiResponse(
        data=JournalEntryResponse.model_validate(entry, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Links
# ---------------------------------------------------------------------------


@router.post("/journal/{entry_id}/links", status_code=201)
async def add_journal_link(
    entry_id: UUID,
    body: JournalLinkCreate,
    service: JournalService = Depends(get_journal_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[JournalLinkResponse]:
    link = await service.add_link(
        entry_id=entry_id,
        entity_type=body.entity_type,
        entity_id=body.entity_id,
        label=body.label,
    )
    return ApiResponse(
        data=JournalLinkResponse.model_validate(link, from_attributes=True),
    )


@router.delete("/journal/{entry_id}/links/{link_id}", status_code=204)
async def remove_journal_link(
    entry_id: UUID,
    link_id: UUID,
    service: JournalService = Depends(get_journal_service),
    user: AuthUser = Depends(require_writer),
) -> None:
    await service.remove_link(link_id)
