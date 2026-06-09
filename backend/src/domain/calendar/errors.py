from __future__ import annotations

from uuid import UUID


class CalendarEventNotFoundError(Exception):
    def __init__(self, event_id: UUID):
        self.event_id = event_id
        super().__init__(f"Calendar event not found: {event_id}")


class InvalidCalendarRangeError(Exception):
    """end_at must not precede start_at."""
