from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity, _utcnow


@dataclass
class JournalEntry(BaseEntity):
    author_id: UUID = field(default_factory=uuid4)
    date: date = field(default_factory=date.today)
    title: str = ""
    content: str = ""
    tags: list[str] = field(default_factory=list)
    status: str = "draft"  # draft | published
    project_id: UUID | None = None
    is_archived: bool = False


@dataclass
class JournalEntryLink:
    id: UUID = field(default_factory=uuid4)
    journal_entry_id: UUID = field(default_factory=uuid4)
    entity_type: str = ""  # experiment | project | protocol | chore_completion | reference | file
    entity_id: UUID = field(default_factory=uuid4)
    label: str = ""
    created_at: datetime = field(default_factory=_utcnow)


@dataclass
class DailyActivity:
    chore_completions: list[dict] = field(default_factory=list)
    experiments: list[dict] = field(default_factory=list)
