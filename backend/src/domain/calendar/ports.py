from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from src.domain.calendar.entities import CalendarEvent


class CalendarRepository(ABC):
    @abstractmethod
    async def get(self, event_id: UUID) -> CalendarEvent | None: ...

    @abstractmethod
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
    ) -> list[CalendarEvent]: ...

    @abstractmethod
    async def create(self, event: CalendarEvent) -> CalendarEvent: ...

    @abstractmethod
    async def update(self, event: CalendarEvent) -> CalendarEvent: ...

    @abstractmethod
    async def delete(self, event_id: UUID) -> None: ...

    @abstractmethod
    async def list_tags(self) -> list[str]: ...
