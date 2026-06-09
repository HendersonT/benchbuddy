from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    CalendarEventCreate,
    CalendarEventResponse,
    CalendarEventUpdate,
    CalendarOccurrenceResponse,
    Meta,
)
from src.dependencies import get_calendar_service, get_wiki_service
from src.domain.calendar.errors import CalendarEventNotFoundError
from src.domain.calendar.services import CalendarService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["calendar"])


def _event_link_text(event) -> str:
    parts = [event.description or "", event.notes or ""]
    return "\n\n".join(p for p in parts if p)


def _parse_csv(value: str | None) -> list[str] | None:
    if not value:
        return None
    items = [v.strip() for v in value.split(",") if v.strip()]
    return items or None


@router.get("/calendar/events")
async def list_calendar_events(
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    types: str | None = Query(default=None, description="Comma-separated event types"),
    sources: str | None = Query(default=None, description="Comma-separated sources"),
    tags: str | None = Query(default=None, description="Comma-separated tags"),
    owners: str | None = Query(default=None, description="Comma-separated owners/attendees"),
    include_cancelled: bool = False,
    service: CalendarService = Depends(get_calendar_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[CalendarOccurrenceResponse]]:
    occurrences = await service.list_occurrences(
        start=start,
        end=end,
        event_types=_parse_csv(types),
        sources=_parse_csv(sources),
        tags=_parse_csv(tags),
        owners=_parse_csv(owners),
        include_cancelled=include_cancelled,
    )
    return ApiResponse(
        data=[
            CalendarOccurrenceResponse(
                id=o.id,
                title=o.title,
                start_at=o.start_at,
                end_at=o.end_at,
                all_day=o.all_day,
                event_type=o.event_type,
                source=o.source,
                source_id=o.source_id,
                tags=list(o.tags),
                owner=o.owner,
                attendees=list(o.attendees),
                description=o.description,
                project_id=o.project_id,
                experiment_id=o.experiment_id,
                milestone_id=o.milestone_id,
                location_id=o.location_id,
                is_cancelled=o.is_cancelled,
            )
            for o in occurrences
        ],
        meta=Meta(total=len(occurrences)),
    )


@router.get("/calendar/tags")
async def list_calendar_tags(
    service: CalendarService = Depends(get_calendar_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[str]]:
    tags = await service.list_tags()
    return ApiResponse(data=tags, meta=Meta(total=len(tags)))


@router.post("/calendar/events", status_code=201)
async def create_calendar_event(
    body: CalendarEventCreate,
    service: CalendarService = Depends(get_calendar_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[CalendarEventResponse]:
    event = await service.create_event(
        title=body.title,
        start_at=body.start_at,
        end_at=body.end_at,
        all_day=body.all_day,
        event_type=body.event_type,
        description=body.description,
        notes=body.notes,
        tags=body.tags,
        owner=body.owner or (user.name or user.email),
        attendees=body.attendees,
        project_id=body.project_id,
        experiment_id=body.experiment_id,
        milestone_id=body.milestone_id,
        location_id=body.location_id,
        created_by=(user.name or user.email),
    )
    await wiki.sync_links_from_markdown(
        "calendar_event", event.id, _event_link_text(event)
    )
    return ApiResponse(
        data=CalendarEventResponse.model_validate(event, from_attributes=True),
    )


@router.get("/calendar/events/{event_id}")
async def get_calendar_event(
    event_id: UUID,
    service: CalendarService = Depends(get_calendar_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[CalendarEventResponse]:
    event = await service.get_event(event_id)
    if event is None:
        raise CalendarEventNotFoundError(event_id)
    return ApiResponse(
        data=CalendarEventResponse.model_validate(event, from_attributes=True),
    )


@router.patch("/calendar/events/{event_id}")
async def update_calendar_event(
    event_id: UUID,
    body: CalendarEventUpdate,
    service: CalendarService = Depends(get_calendar_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[CalendarEventResponse]:
    updates = body.model_dump(exclude_unset=True)
    event = await service.update_event(
        event_id=event_id, updated_by=(user.name or user.email), **updates
    )
    if "description" in updates or "notes" in updates:
        await wiki.sync_links_from_markdown(
            "calendar_event", event.id, _event_link_text(event)
        )
    return ApiResponse(
        data=CalendarEventResponse.model_validate(event, from_attributes=True),
    )


@router.delete("/calendar/events/{event_id}", status_code=204)
async def delete_calendar_event(
    event_id: UUID,
    service: CalendarService = Depends(get_calendar_service),
    user: AuthUser = Depends(require_writer),
) -> None:
    await service.delete_event(event_id)
