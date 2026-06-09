from __future__ import annotations

import base64
import json
from datetime import date
from uuid import UUID

from src.domain.journal.entities import JournalEntry, JournalEntryLink
from src.domain.journal.ports import JournalRepository


class InMemoryJournalRepository(JournalRepository):
    def __init__(self):
        self.entries: dict[UUID, JournalEntry] = {}
        self.links: dict[UUID, JournalEntryLink] = {}
        # Pre-loaded activity data for testing
        self._chore_completions: list[dict] = []
        self._experiments: list[dict] = []

    async def create(self, entry: JournalEntry) -> JournalEntry:
        self.entries[entry.id] = entry
        return entry

    async def get(self, entry_id: UUID) -> JournalEntry | None:
        return self.entries.get(entry_id)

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
        items = [e for e in self.entries.values() if not e.is_archived]
        if author_id is not None:
            items = [e for e in items if e.author_id == author_id]
        if date_from is not None:
            items = [e for e in items if e.date >= date_from]
        if date_to is not None:
            items = [e for e in items if e.date <= date_to]
        if project_id is not None:
            items = [e for e in items if e.project_id == project_id]
        if status:
            items = [e for e in items if e.status == status]
        if search:
            q = search.lower()
            items = [
                e for e in items
                if q in e.title.lower() or q in e.content.lower()
            ]
        if tags:
            for tag in tags:
                items = [e for e in items if tag in e.tags]
        items.sort(key=lambda e: str(e.id))
        start = 0
        if cursor:
            cursor_id = json.loads(base64.b64decode(cursor))["id"]
            for i, e in enumerate(items):
                if str(e.id) == cursor_id:
                    start = i + 1
                    break
        page = items[start : start + limit]
        next_cursor = None
        if start + limit < len(items):
            next_cursor = base64.b64encode(
                json.dumps({"id": str(page[-1].id)}).encode()
            ).decode()
        return page, next_cursor

    async def update(self, entry: JournalEntry) -> JournalEntry:
        self.entries[entry.id] = entry
        return entry

    async def create_link(self, link: JournalEntryLink) -> JournalEntryLink:
        self.links[link.id] = link
        return link

    async def delete_link(self, link_id: UUID) -> None:
        self.links.pop(link_id, None)

    async def get_links(self, entry_id: UUID) -> list[JournalEntryLink]:
        return [
            lk for lk in self.links.values()
            if lk.journal_entry_id == entry_id
        ]

    async def get_daily_chore_completions(
        self, author_name: str, activity_date: date
    ) -> list[dict]:
        return [
            c for c in self._chore_completions
            if c.get("completed_by") == author_name
        ]

    async def get_daily_experiments(
        self, author_name: str, activity_date: date
    ) -> list[dict]:
        return [
            e for e in self._experiments
            if e.get("experimenter") == author_name
        ]
