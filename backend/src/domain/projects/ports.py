from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from src.domain.projects.entities import Milestone, Project


class ProjectRepository(ABC):
    @abstractmethod
    async def get(self, project_id: UUID) -> Project | None: ...

    @abstractmethod
    async def list(
        self,
        status: str | None = None,
        search: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Project], str | None]: ...

    @abstractmethod
    async def create(self, project: Project) -> Project: ...

    @abstractmethod
    async def update(self, project: Project) -> Project: ...

    @abstractmethod
    async def get_milestones(self, project_id: UUID) -> list[Milestone]: ...

    @abstractmethod
    async def get_milestone(self, milestone_id: UUID) -> Milestone | None: ...

    @abstractmethod
    async def create_milestone(self, milestone: Milestone) -> Milestone: ...

    @abstractmethod
    async def update_milestone(self, milestone: Milestone) -> Milestone: ...

    @abstractmethod
    async def delete_milestone(self, milestone_id: UUID) -> None: ...


class CalendarAdapter(ABC):
    @abstractmethod
    async def create_event(
        self, title: str, start: datetime, end: datetime, description: str = ""
    ) -> str: ...

    @abstractmethod
    async def update_event(
        self, event_id: str, title: str, start: datetime, end: datetime
    ) -> None: ...

    @abstractmethod
    async def delete_event(self, event_id: str) -> None: ...

    @abstractmethod
    async def list_events(self, start: datetime, end: datetime) -> list[dict]: ...
