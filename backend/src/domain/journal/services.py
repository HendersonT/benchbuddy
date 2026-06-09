from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import UUID

from src.domain.journal.entities import (
    DailyActivity,
    JournalEntry,
    JournalEntryLink,
)
from src.domain.journal.errors import (
    DuplicateJournalLinkError,
    JournalEntryNotFoundError,
    JournalLinkNotFoundError,
)
from src.domain.journal.ports import JournalRepository


class JournalService:
    def __init__(self, repo: JournalRepository) -> None:
        self._repo = repo

    # ------------------------------------------------------------------
    # Entry CRUD
    # ------------------------------------------------------------------

    async def create_entry(
        self,
        author_id: UUID,
        title: str,
        content: str = "",
        entry_date: date | None = None,
        project_id: UUID | None = None,
        tags: list[str] | None = None,
        status: str = "draft",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> JournalEntry:
        entry = JournalEntry(
            author_id=author_id,
            date=entry_date or date.today(),
            title=title,
            content=content,
            tags=tags or [],
            status=status,
            project_id=project_id,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._repo.create(entry)

    async def get_entry(self, entry_id: UUID) -> JournalEntry | None:
        return await self._repo.get(entry_id)

    async def list_entries(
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
    ) -> tuple[list[JournalEntry], str | None]:
        return await self._repo.list(
            author_id=author_id,
            date_from=date_from,
            date_to=date_to,
            project_id=project_id,
            status=status,
            search=search,
            tags=tags,
            cursor=cursor,
            limit=limit,
        )

    async def update_entry(
        self,
        entry_id: UUID,
        title: str | None = None,
        content: str | None = None,
        entry_date: date | None = None,
        project_id: UUID | None = None,
        tags: list[str] | None = None,
        status: str | None = None,
        updated_by: str | None = None,
    ) -> JournalEntry:
        entry = await self._repo.get(entry_id)
        if entry is None:
            raise JournalEntryNotFoundError(entry_id)

        if title is not None:
            entry.title = title
        if content is not None:
            entry.content = content
        if entry_date is not None:
            entry.date = entry_date
        if project_id is not None:
            entry.project_id = project_id
        if tags is not None:
            entry.tags = tags
        if status is not None:
            entry.status = status
        if updated_by is not None:
            entry.updated_by = updated_by
        entry.updated_at = datetime.now(timezone.utc)

        return await self._repo.update(entry)

    async def archive_entry(
        self, entry_id: UUID, updated_by: str | None = None
    ) -> JournalEntry:
        entry = await self._repo.get(entry_id)
        if entry is None:
            raise JournalEntryNotFoundError(entry_id)

        entry.is_archived = True
        if updated_by is not None:
            entry.updated_by = updated_by
        entry.updated_at = datetime.now(timezone.utc)
        return await self._repo.update(entry)

    # ------------------------------------------------------------------
    # Links
    # ------------------------------------------------------------------

    async def add_link(
        self,
        entry_id: UUID,
        entity_type: str,
        entity_id: UUID,
        label: str = "",
    ) -> JournalEntryLink:
        entry = await self._repo.get(entry_id)
        if entry is None:
            raise JournalEntryNotFoundError(entry_id)

        # Check for duplicates
        existing = await self._repo.get_links(entry_id)
        for link in existing:
            if link.entity_type == entity_type and link.entity_id == entity_id:
                raise DuplicateJournalLinkError(entry_id, entity_type, entity_id)

        new_link = JournalEntryLink(
            journal_entry_id=entry_id,
            entity_type=entity_type,
            entity_id=entity_id,
            label=label,
        )
        return await self._repo.create_link(new_link)

    async def remove_link(self, link_id: UUID) -> None:
        await self._repo.delete_link(link_id)

    async def get_links(self, entry_id: UUID) -> list[JournalEntryLink]:
        return await self._repo.get_links(entry_id)

    # ------------------------------------------------------------------
    # Daily activity
    # ------------------------------------------------------------------

    async def get_daily_activity(
        self, author_name: str, activity_date: date
    ) -> DailyActivity:
        chores = await self._repo.get_daily_chore_completions(author_name, activity_date)
        experiments = await self._repo.get_daily_experiments(author_name, activity_date)
        return DailyActivity(chore_completions=chores, experiments=experiments)
