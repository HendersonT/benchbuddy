from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import calendar_events
from src.domain.calendar.entities import CalendarEvent
from src.domain.calendar.ports import CalendarRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PostgresCalendarRepository(CalendarRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_event(row) -> CalendarEvent:
        return CalendarEvent(
            id=row.id,
            title=row.title,
            description=row.description or "",
            notes=row.notes or "",
            start_at=row.start_at,
            end_at=row.end_at,
            all_day=row.all_day,
            event_type=row.event_type or "general",
            tags=list(row.tags or []),
            owner=row.owner or "",
            attendees=list(row.attendees or []),
            project_id=row.project_id,
            experiment_id=row.experiment_id,
            milestone_id=row.milestone_id,
            location_id=row.location_id,
            is_cancelled=row.is_cancelled,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get(self, event_id: UUID) -> CalendarEvent | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(calendar_events).where(calendar_events.c.id == event_id)
            )
            row = result.first()
            return self._row_to_event(row) if row else None

    async def list(
        self,
        start: datetime | None = None,
        end: datetime | None = None,
        event_types: list[str] | None = None,
        tags: list[str] | None = None,
        owners: list[str] | None = None,
        project_id: UUID | None = None,
        include_cancelled: bool = False,
        limit: int = 500,
    ) -> list[CalendarEvent]:
        query = sa.select(calendar_events)

        if not include_cancelled:
            query = query.where(calendar_events.c.is_cancelled == sa.false())
        if event_types:
            query = query.where(calendar_events.c.event_type.in_(event_types))
        if project_id:
            query = query.where(calendar_events.c.project_id == project_id)
        # Window overlap: keep events whose [start_at, end_at|start_at] crosses [start, end].
        if start is not None:
            effective_end = sa.func.coalesce(
                calendar_events.c.end_at, calendar_events.c.start_at
            )
            query = query.where(effective_end >= start)
        if end is not None:
            query = query.where(calendar_events.c.start_at <= end)

        query = query.order_by(calendar_events.c.start_at).limit(limit)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            events = [self._row_to_event(r) for r in result.fetchall()]

        # Tags + owners filtering is done in Python — JSON containment on a JSON
        # (not JSONB) column is awkward, and the lab scale (<10k events) makes
        # this trivially fast.
        if tags:
            wanted = {t.lower() for t in tags}
            events = [e for e in events if {t.lower() for t in e.tags} & wanted]
        if owners:
            wanted = {o.lower() for o in owners}
            events = [
                e for e in events
                if e.owner.lower() in wanted
                or any(a.lower() in wanted for a in e.attendees)
            ]
        return events

    async def create(self, event: CalendarEvent) -> CalendarEvent:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(calendar_events).values(
                    id=event.id,
                    title=event.title,
                    description=event.description,
                    notes=event.notes,
                    start_at=event.start_at,
                    end_at=event.end_at,
                    all_day=event.all_day,
                    event_type=event.event_type,
                    tags=event.tags,
                    owner=event.owner,
                    attendees=event.attendees,
                    project_id=event.project_id,
                    experiment_id=event.experiment_id,
                    milestone_id=event.milestone_id,
                    location_id=event.location_id,
                    is_cancelled=event.is_cancelled,
                    created_at=now,
                    updated_at=now,
                    created_by=event.created_by,
                    updated_by=event.updated_by,
                )
            )
        event.created_at = now
        event.updated_at = now
        return event

    async def update(self, event: CalendarEvent) -> CalendarEvent:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(calendar_events)
                .where(calendar_events.c.id == event.id)
                .values(
                    title=event.title,
                    description=event.description,
                    notes=event.notes,
                    start_at=event.start_at,
                    end_at=event.end_at,
                    all_day=event.all_day,
                    event_type=event.event_type,
                    tags=event.tags,
                    owner=event.owner,
                    attendees=event.attendees,
                    project_id=event.project_id,
                    experiment_id=event.experiment_id,
                    milestone_id=event.milestone_id,
                    location_id=event.location_id,
                    is_cancelled=event.is_cancelled,
                    updated_at=now,
                    updated_by=event.updated_by,
                )
            )
        event.updated_at = now
        return event

    async def delete(self, event_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(calendar_events).where(calendar_events.c.id == event_id)
            )

    async def list_tags(self) -> list[str]:
        async with self._engine.connect() as conn:
            result = await conn.execute(sa.select(calendar_events.c.tags))
            rows = result.fetchall()
        seen: set[str] = set()
        for row in rows:
            for tag in row.tags or []:
                if tag:
                    seen.add(tag)
        return sorted(seen)
