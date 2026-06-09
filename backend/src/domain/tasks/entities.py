from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity, _utcnow

STATUS_BACKLOG = "backlog"
STATUS_TODO = "todo"
STATUS_IN_PROGRESS = "in_progress"
STATUS_BLOCKED = "blocked"
STATUS_DONE = "done"
STATUS_CANCELLED = "cancelled"

CANONICAL_STATUSES: tuple[str, ...] = (
    STATUS_BACKLOG, STATUS_TODO, STATUS_IN_PROGRESS,
    STATUS_BLOCKED, STATUS_DONE, STATUS_CANCELLED,
)

TERMINAL_STATUSES: frozenset[str] = frozenset({STATUS_DONE, STATUS_CANCELLED})

RECURRENCE_NONE = "none"
RECURRENCE_DAILY = "daily"
RECURRENCE_WEEKLY = "weekly"
RECURRENCE_BIWEEKLY = "biweekly"
RECURRENCE_MONTHLY = "monthly"
RECURRENCE_CUSTOM_DAYS = "custom_days"

RECURRENCE_KINDS: tuple[str, ...] = (
    RECURRENCE_NONE, RECURRENCE_DAILY, RECURRENCE_WEEKLY,
    RECURRENCE_BIWEEKLY, RECURRENCE_MONTHLY, RECURRENCE_CUSTOM_DAYS,
)


@dataclass
class Task(BaseEntity):
    title: str = ""
    description: str = ""
    status: str = STATUS_TODO
    priority: int = 3  # 1-5
    due_date: datetime | None = None
    start_date: datetime | None = None
    completed_at: datetime | None = None
    parent_task_id: UUID | None = None
    sort_order: int = 0
    recurrence_kind: str = RECURRENCE_NONE
    recurrence_interval_days: int | None = None
    recurrence_until: datetime | None = None
    rotation_user_ids: list[UUID] = field(default_factory=list)
    current_rotation_index: int = 0
    last_completed_at: datetime | None = None
    last_completed_by: str | None = None
    spawned_from_task_id: UUID | None = None
    tags: list[str] = field(default_factory=list)
    is_archived: bool = False
    due_soon_emitted_at: datetime | None = None
    overdue_emitted_at: datetime | None = None


@dataclass
class TaskAssignee:
    task_id: UUID
    user_id: UUID
    assigned_at: datetime = field(default_factory=_utcnow)
    assigned_by: UUID | None = None


@dataclass
class TaskAttachment:
    task_id: UUID
    entity_type: str
    entity_id: UUID
    id: UUID = field(default_factory=uuid4)
    attached_at: datetime = field(default_factory=_utcnow)
    attached_by: UUID | None = None


@dataclass
class TaskComment(BaseEntity):
    task_id: UUID = field(default_factory=uuid4)
    author_id: UUID = field(default_factory=uuid4)
    body: str = ""


@dataclass
class Board(BaseEntity):
    name: str = ""
    slug: str | None = None
    description: str = ""
    owner_id: UUID | None = None
    filter_json: dict = field(default_factory=dict)
    is_archived: bool = False


@dataclass
class BoardColumn(BaseEntity):
    board_id: UUID = field(default_factory=uuid4)
    name: str = ""
    semantic_status: str = STATUS_TODO
    sort_order: int = 0
    wip_limit: int | None = None
