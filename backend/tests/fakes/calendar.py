from __future__ import annotations

from datetime import datetime
from uuid import UUID

from src.domain.calendar.entities import CalendarEvent
from src.domain.calendar.ports import CalendarRepository


class InMemoryCalendarRepository(CalendarRepository):
    def __init__(self):
        self.events: dict[UUID, CalendarEvent] = {}

    async def get(self, event_id: UUID) -> CalendarEvent | None:
        return self.events.get(event_id)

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
        items = list(self.events.values())
        if not include_cancelled:
            items = [e for e in items if not e.is_cancelled]
        if event_types:
            items = [e for e in items if e.event_type in event_types]
        if project_id:
            items = [e for e in items if e.project_id == project_id]
        # Window filter: an event overlaps the window if its [start_at, end_at_or_start]
        # intersects [start, end]. None bounds mean "open".
        if start is not None:
            items = [e for e in items if (e.end_at or e.start_at) >= start]
        if end is not None:
            items = [e for e in items if e.start_at <= end]
        if tags:
            wanted = {t.lower() for t in tags}
            items = [e for e in items if {t.lower() for t in e.tags} & wanted]
        if owners:
            wanted = {o.lower() for o in owners}
            items = [
                e for e in items
                if e.owner.lower() in wanted
                or any(a.lower() in wanted for a in e.attendees)
            ]
        items.sort(key=lambda e: e.start_at)
        return items[:limit]

    async def create(self, event: CalendarEvent) -> CalendarEvent:
        self.events[event.id] = event
        return event

    async def update(self, event: CalendarEvent) -> CalendarEvent:
        self.events[event.id] = event
        return event

    async def delete(self, event_id: UUID) -> None:
        self.events.pop(event_id, None)

    async def list_tags(self) -> list[str]:
        seen: set[str] = set()
        for e in self.events.values():
            for t in e.tags:
                seen.add(t)
        return sorted(seen)
