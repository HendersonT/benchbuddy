from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity, _utcnow


@dataclass
class OnboardingChecklist(BaseEntity):
    name: str = ""
    role: str = ""
    description: str = ""


@dataclass
class ChecklistItem(BaseEntity):
    checklist_id: UUID = field(default_factory=uuid4)
    title: str = ""
    description: str = ""
    category: str = "general"  # safety, equipment, protocols, access, admin
    order_index: int = 0
    estimated_minutes: int = 30
    required: bool = True


@dataclass
class OnboardingAssignment(BaseEntity):
    checklist_id: UUID = field(default_factory=uuid4)
    user_id: UUID = field(default_factory=uuid4)
    assigned_by: str = ""
    assigned_at: datetime = field(default_factory=_utcnow)
    due_date: datetime | None = None
    completed_at: datetime | None = None
    status: str = "in_progress"  # in_progress, completed, overdue


@dataclass
class AssignmentProgress(BaseEntity):
    assignment_id: UUID = field(default_factory=uuid4)
    item_id: UUID = field(default_factory=uuid4)
    completed_at: datetime | None = None
    completed_by: str = ""
    notes: str = ""
    verified_by: str | None = None
