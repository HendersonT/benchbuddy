from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from src.domain.projects.ports import CalendarAdapter


class StubCalendarAdapter(CalendarAdapter):
    """In-memory stub for the calendar port.

    Stores events in a plain dictionary so the rest of the application can
    be developed and tested without a real Google Calendar integration.
    Replace with a ``GoogleCalendarAdapter`` once OAuth credentials are
    available.
    """

    def __init__(self) -> None:
        self._events: dict[str, dict] = {}

    async def create_event(
        self,
        title: str,
        start: datetime,
        end: datetime,
        description: str = "",
    ) -> str:
        event_id = str(uuid4())
        self._events[event_id] = {
            "id": event_id,
            "title": title,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "description": description,
        }
        return event_id

    async def update_event(
        self,
        event_id: str,
        title: str,
        start: datetime,
        end: datetime,
    ) -> None:
        if event_id not in self._events:
            return
        self._events[event_id].update(
            {
                "title": title,
                "start": start.isoformat(),
                "end": end.isoformat(),
            }
        )

    async def delete_event(self, event_id: str) -> None:
        self._events.pop(event_id, None)

    async def list_events(
        self, start: datetime, end: datetime
    ) -> list[dict]:
        results: list[dict] = []
        for event in self._events.values():
            event_start = datetime.fromisoformat(event["start"])
            event_end = datetime.fromisoformat(event["end"])
            # Include if the event overlaps the requested window
            if event_end >= start and event_start <= end:
                results.append(event)
        return results
