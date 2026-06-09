from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from uuid import UUID

from src.domain.journal.entities import JournalEntry, JournalEntryLink


class JournalRepository(ABC):
    @abstractmethod
    async def create(self, entry: JournalEntry) -> JournalEntry: ...

    @abstractmethod
    async def get(self, entry_id: UUID) -> JournalEntry | None: ...

    @abstractmethod
    async def list(
        self,
        author_id: UUID | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        project_id: UUID | None = None,
        status: str | None = None,
        search: str | None = None,
        tags: list[str] | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[JournalEntry], str | None]: ...

    @abstractmethod
    async def update(self, entry: JournalEntry) -> JournalEntry: ...

    @abstractmethod
    async def create_link(self, link: JournalEntryLink) -> JournalEntryLink: ...

    @abstractmethod
    async def delete_link(self, link_id: UUID) -> None: ...

    @abstractmethod
    async def get_links(self, entry_id: UUID) -> list[JournalEntryLink]: ...

    @abstractmethod
    async def get_daily_chore_completions(self, author_name: str, date: date) -> list[dict]: ...

    @abstractmethod
    async def get_daily_experiments(self, author_name: str, date: date) -> list[dict]: ...
