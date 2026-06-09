from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity, _utcnow


@dataclass
class Project(BaseEntity):
    name: str = ""
    description: str = ""
    status: str = "active"  # active, on_hold, completed, archived
    pi: str = ""  # Principal investigator
    start_date: datetime | None = None
    target_end_date: datetime | None = None
    actual_end_date: datetime | None = None
    notes: str = ""
    is_archived: bool = False


@dataclass
class Milestone(BaseEntity):
    project_id: UUID = field(default_factory=uuid4)
    title: str = ""
    description: str = ""
    status: str = "pending"  # pending, in_progress, completed, blocked
    due_date: datetime | None = None
    completed_date: datetime | None = None
    sort_order: int = 0
    dependencies: list[str] = field(default_factory=list)  # milestone IDs as strings
    assigned_to: str = ""
    notes: str = ""
