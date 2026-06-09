from __future__ import annotations

import base64
import json
from datetime import date, datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    chore_completions,
    chores,
    experiments,
    journal_entries,
    journal_entry_links,
)
from src.domain.journal.entities import JournalEntry, JournalEntryLink
from src.domain.journal.ports import JournalRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _encode_cursor(row_id: UUID) -> str:
    return base64.b64encode(json.dumps({"id": str(row_id)}).encode()).decode()


def _decode_cursor(cursor: str) -> str:
    return json.loads(base64.b64decode(cursor))["id"]


class PostgresJournalRepository(JournalRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    # -- row → entity helpers ------------------------------------------------

    @staticmethod
    def _row_to_entry(row) -> JournalEntry:
        return JournalEntry(
            id=row.id,
            author_id=row.author_id,
            date=row.date,
            title=row.title,
            content=row.content or "",
            tags=row.tags or [],
            status=row.status or "draft",
            project_id=row.project_id,
            is_archived=row.is_archived,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_link(row) -> JournalEntryLink:
        return JournalEntryLink(
            id=row.id,
            journal_entry_id=row.journal_entry_id,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            label=row.label or "",
            created_at=row.created_at,
        )

    # -- Entry methods -------------------------------------------------------

    async def create(self, entry: JournalEntry) -> JournalEntry:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(journal_entries).values(
                    id=entry.id,
                    author_id=entry.author_id,
                    date=entry.date,
                    title=entry.title,
                    content=entry.content,
                    tags=entry.tags,
                    status=entry.status,
                    project_id=entry.project_id,
                    is_archived=entry.is_archived,
                    created_at=now,
                    updated_at=now,
                    created_by=entry.created_by,
                    updated_by=entry.updated_by,
                )
            )
        entry.created_at = now
        entry.updated_at = now
        return entry

    async def get(self, entry_id: UUID) -> JournalEntry | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(journal_entries).where(journal_entries.c.id == entry_id)
            )
            row = result.first()
            return self._row_to_entry(row) if row else None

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
    ) -> tuple[list[JournalEntry], str | None]:
        query = sa.select(journal_entries).where(
            journal_entries.c.is_archived == False  # noqa: E712
        )

        if author_id is not None:
            query = query.where(journal_entries.c.author_id == author_id)
        if date_from is not None:
            query = query.where(journal_entries.c.date >= date_from)
        if date_to is not None:
            query = query.where(journal_entries.c.date <= date_to)
        if project_id is not None:
            query = query.where(journal_entries.c.project_id == project_id)
        if status:
            query = query.where(journal_entries.c.status == status)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                sa.or_(
                    journal_entries.c.title.ilike(pattern),
                    journal_entries.c.content.ilike(pattern),
                )
            )
        if tags:
            # Filter entries that contain ALL specified tags
            for tag in tags:
                query = query.where(
                    journal_entries.c.tags.op("@>")(
                        sa.cast([tag], JSONB)
                    )
                )
        if cursor:
            cursor_id = _decode_cursor(cursor)
            query = query.where(journal_entries.c.id > cursor_id)

        query = query.order_by(journal_entries.c.id).limit(limit + 1)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        items = [self._row_to_entry(r) for r in rows[:limit]]
        next_cursor = None
        if len(rows) > limit:
            next_cursor = _encode_cursor(items[-1].id)
        return items, next_cursor

    async def update(self, entry: JournalEntry) -> JournalEntry:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(journal_entries)
                .where(journal_entries.c.id == entry.id)
                .values(
                    title=entry.title,
                    content=entry.content,
                    date=entry.date,
                    tags=entry.tags,
                    status=entry.status,
                    project_id=entry.project_id,
                    is_archived=entry.is_archived,
                    updated_at=now,
                    updated_by=entry.updated_by,
                )
            )
        entry.updated_at = now
        return entry

    # -- Link methods --------------------------------------------------------

    async def create_link(self, link: JournalEntryLink) -> JournalEntryLink:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(journal_entry_links).values(
                    id=link.id,
                    journal_entry_id=link.journal_entry_id,
                    entity_type=link.entity_type,
                    entity_id=link.entity_id,
                    label=link.label,
                    created_at=now,
                )
            )
        link.created_at = now
        return link

    async def delete_link(self, link_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(journal_entry_links).where(
                    journal_entry_links.c.id == link_id
                )
            )

    async def get_links(self, entry_id: UUID) -> list[JournalEntryLink]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(journal_entry_links).where(
                    journal_entry_links.c.journal_entry_id == entry_id
                )
            )
            return [self._row_to_link(r) for r in result.fetchall()]

    # -- Daily activity queries ----------------------------------------------

    async def get_daily_chore_completions(
        self, author_name: str, activity_date: date
    ) -> list[dict]:
        query = (
            sa.select(
                chore_completions.c.id,
                chore_completions.c.chore_id,
                chores.c.name.label("chore_name"),
                chores.c.category.label("chore_category"),
                chore_completions.c.completed_by,
                chore_completions.c.completed_at,
                chore_completions.c.notes,
            )
            .join(chores, chore_completions.c.chore_id == chores.c.id)
            .where(chore_completions.c.completed_by == author_name)
            .where(sa.cast(chore_completions.c.completed_at, sa.Date) == activity_date)
            .order_by(chore_completions.c.completed_at)
        )

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        return [
            {
                "id": str(row.id),
                "chore_id": str(row.chore_id),
                "chore_name": row.chore_name,
                "chore_category": row.chore_category,
                "completed_by": row.completed_by,
                "completed_at": row.completed_at.isoformat() if row.completed_at else None,
                "notes": row.notes or "",
            }
            for row in rows
        ]

    async def get_daily_experiments(
        self, author_name: str, activity_date: date
    ) -> list[dict]:
        query = (
            sa.select(
                experiments.c.id,
                experiments.c.title,
                experiments.c.experimenter,
                experiments.c.status,
                experiments.c.date,
                experiments.c.notes,
            )
            .where(experiments.c.experimenter == author_name)
            .where(sa.cast(experiments.c.date, sa.Date) == activity_date)
            .order_by(experiments.c.date)
        )

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        return [
            {
                "id": str(row.id),
                "title": row.title,
                "experimenter": row.experimenter,
                "status": row.status,
                "date": row.date.isoformat() if row.date else None,
                "notes": row.notes or "",
            }
            for row in rows
        ]
