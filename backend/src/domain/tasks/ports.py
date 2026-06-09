from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from src.domain.tasks.entities import (
    Board,
    BoardColumn,
    Task,
    TaskAssignee,
    TaskAttachment,
    TaskComment,
)


class TaskRepository(ABC):
    # ----- Tasks -----
    @abstractmethod
    async def get(self, task_id: UUID) -> Task | None: ...

    @abstractmethod
    async def create(self, task: Task) -> Task: ...

    @abstractmethod
    async def update(self, task: Task) -> Task: ...

    @abstractmethod
    async def list_all(
        self,
        *,
        status: list[str] | None = None,
        assignee_id: UUID | None = None,
        attached_to: tuple[str, UUID] | None = None,
        tags_any: list[str] | None = None,
        priority_min: int | None = None,
        due_before: datetime | None = None,
        due_after: datetime | None = None,
        search: str | None = None,
        parent_id: UUID | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Task], str | None]: ...

    @abstractmethod
    async def ancestors(self, task_id: UUID) -> list[Task]: ...

    @abstractmethod
    async def descendants(self, task_id: UUID) -> list[Task]: ...

    @abstractmethod
    async def children(self, parent_id: UUID) -> list[Task]: ...

    @abstractmethod
    async def has_incomplete_children(self, task_id: UUID) -> bool: ...

    # ----- Assignees -----
    @abstractmethod
    async def add_assignee(self, a: TaskAssignee) -> TaskAssignee: ...

    @abstractmethod
    async def remove_assignee(self, task_id: UUID, user_id: UUID) -> None: ...

    @abstractmethod
    async def list_assignees(self, task_id: UUID) -> list[TaskAssignee]: ...

    @abstractmethod
    async def list_tasks_for_user(
        self, user_id: UUID, *, include_completed: bool = False
    ) -> list[Task]: ...

    # ----- Attachments -----
    @abstractmethod
    async def add_attachment(self, a: TaskAttachment) -> TaskAttachment: ...

    @abstractmethod
    async def remove_attachment(self, attachment_id: UUID) -> None: ...

    @abstractmethod
    async def list_attachments(self, task_id: UUID) -> list[TaskAttachment]: ...

    @abstractmethod
    async def list_tasks_attached_to(
        self, entity_type: str, entity_id: UUID
    ) -> list[Task]: ...

    # ----- Comments -----
    @abstractmethod
    async def add_comment(self, c: TaskComment) -> TaskComment: ...

    @abstractmethod
    async def update_comment(self, c: TaskComment) -> TaskComment: ...

    @abstractmethod
    async def delete_comment(self, comment_id: UUID) -> None: ...

    @abstractmethod
    async def get_comment(self, comment_id: UUID) -> TaskComment | None: ...

    @abstractmethod
    async def list_comments(
        self, task_id: UUID, cursor: str | None = None, limit: int = 50
    ) -> tuple[list[TaskComment], str | None]: ...

    # ----- Scheduler support -----
    @abstractmethod
    async def find_due_soon_candidates(
        self, now: datetime, window_hours: int = 24
    ) -> list[Task]: ...

    @abstractmethod
    async def find_overdue_candidates(self, now: datetime) -> list[Task]: ...

    @abstractmethod
    async def stamp_due_soon_emitted(self, task_id: UUID, at: datetime) -> None: ...

    @abstractmethod
    async def stamp_overdue_emitted(self, task_id: UUID, at: datetime) -> None: ...

    @abstractmethod
    async def claim_due_soon_tasks(self, now: datetime, window_hours: int = 24) -> list[Task]:
        """Atomically find tasks due within *window_hours* that have not yet been
        emitted, stamp them ``due_soon_emitted_at = now``, and return them.

        Implementations MUST perform the SELECT and UPDATE in a single
        transaction using ``FOR UPDATE SKIP LOCKED`` so that concurrent
        scheduler instances each claim a disjoint set (no double-emit).

        The stamp is cleared only when ``due_date`` is moved to a later time —
        never by unrelated field updates such as description changes.
        """
        ...

    @abstractmethod
    async def claim_overdue_tasks(self, now: datetime) -> list[Task]:
        """Atomically find overdue tasks that have not yet been emitted,
        stamp them ``overdue_emitted_at = now``, and return them.

        Same concurrency guarantee as ``claim_due_soon_tasks``.
        """
        ...


class BoardRepository(ABC):
    @abstractmethod
    async def get(self, board_id: UUID) -> Board | None: ...

    @abstractmethod
    async def get_by_slug(self, slug: str) -> Board | None: ...

    @abstractmethod
    async def list(
        self, *, owner_id: UUID | None = None, include_archived: bool = False
    ) -> list[Board]: ...

    @abstractmethod
    async def create(self, board: Board) -> Board: ...

    @abstractmethod
    async def update(self, board: Board) -> Board: ...

    @abstractmethod
    async def list_columns(self, board_id: UUID) -> list[BoardColumn]: ...

    @abstractmethod
    async def add_column(self, column: BoardColumn) -> BoardColumn: ...

    @abstractmethod
    async def update_column(self, column: BoardColumn) -> BoardColumn: ...

    @abstractmethod
    async def remove_column(self, column_id: UUID) -> None: ...

    @abstractmethod
    async def get_column(self, column_id: UUID) -> BoardColumn | None: ...
