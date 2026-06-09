from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.domain.common.events import DomainEvent


@dataclass
class TaskCreatedEvent(DomainEvent):
    task_id: UUID = None


@dataclass
class TaskStatusChangedEvent(DomainEvent):
    task_id: UUID = None
    old_status: str = ""
    new_status: str = ""


@dataclass
class TaskAssignedEvent(DomainEvent):
    task_id: UUID = None
    user_id: UUID = None
    assigned_by: UUID | None = None


@dataclass
class TaskUnassignedEvent(DomainEvent):
    task_id: UUID = None
    user_id: UUID = None


@dataclass
class TaskDueSoonEvent(DomainEvent):
    task_id: UUID = None


@dataclass
class TaskOverdueEvent(DomainEvent):
    task_id: UUID = None


@dataclass
class TaskCommentAddedEvent(DomainEvent):
    task_id: UUID = None
    comment_id: UUID = None
    author_id: UUID = None


@dataclass
class TaskCommentMentionEvent(DomainEvent):
    task_id: UUID = None
    comment_id: UUID = None
    mentioned_user_id: UUID = None
    author_id: UUID = None
