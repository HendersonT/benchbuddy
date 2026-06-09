from __future__ import annotations

import base64
import json
from datetime import datetime
from uuid import UUID, uuid4

from src.domain.tasks.entities import (
    STATUS_CANCELLED,
    STATUS_DONE,
    Board,
    BoardColumn,
    Task,
    TaskAssignee,
    TaskAttachment,
    TaskComment,
)
from src.domain.tasks.ports import BoardRepository, TaskRepository


class InMemoryTaskRepository(TaskRepository):
    def __init__(self) -> None:
        self.tasks: dict[UUID, Task] = {}
        self.assignees: list[TaskAssignee] = []
        self.attachments: dict[UUID, TaskAttachment] = {}
        self.comments: dict[UUID, TaskComment] = {}

    # ----- Tasks -----
    async def get(self, task_id: UUID) -> Task | None:
        return self.tasks.get(task_id)

    async def create(self, task: Task) -> Task:
        self.tasks[task.id] = task
        return task

    async def update(self, task: Task) -> Task:
        if task.id not in self.tasks:
            raise KeyError(task.id)
        self.tasks[task.id] = task
        return task

    async def list_all(
        self, *, status=None, assignee_id=None, attached_to=None, tags_any=None,
        priority_min=None, due_before=None, due_after=None, search=None,
        parent_id=None, include_archived=False, cursor=None, limit=50,
    ) -> tuple[list[Task], str | None]:
        rows = list(self.tasks.values())
        if not include_archived:
            rows = [t for t in rows if not t.is_archived]
        if status:
            rows = [t for t in rows if t.status in status]
        if assignee_id is not None:
            user_ids_per_task = {
                a.task_id for a in self.assignees if a.user_id == assignee_id
            }
            rows = [t for t in rows if t.id in user_ids_per_task]
        if attached_to is not None:
            et, eid = attached_to
            task_ids = {
                a.task_id for a in self.attachments.values()
                if a.entity_type == et and a.entity_id == eid
            }
            rows = [t for t in rows if t.id in task_ids]
        if tags_any:
            rows = [t for t in rows if any(tag in t.tags for tag in tags_any)]
        if priority_min is not None:
            rows = [t for t in rows if t.priority >= priority_min]
        if due_before is not None:
            rows = [t for t in rows if t.due_date and t.due_date <= due_before]
        if due_after is not None:
            rows = [t for t in rows if t.due_date and t.due_date >= due_after]
        if search:
            q = search.lower()
            rows = [t for t in rows if q in t.title.lower() or q in t.description.lower()]
        if parent_id is not None:
            rows = [t for t in rows if t.parent_task_id == parent_id]
        rows.sort(key=lambda t: (t.sort_order, t.created_at))
        start = 0
        if cursor:
            start = int(base64.b64decode(cursor).decode())
        end = start + limit
        page = rows[start:end]
        next_cursor = (
            base64.b64encode(str(end).encode()).decode() if end < len(rows) else None
        )
        return page, next_cursor

    async def ancestors(self, task_id: UUID) -> list[Task]:
        result: list[Task] = []
        cur = self.tasks.get(task_id)
        while cur and cur.parent_task_id is not None:
            parent = self.tasks.get(cur.parent_task_id)
            if parent is None:
                break
            result.append(parent)
            cur = parent
        return result

    async def descendants(self, task_id: UUID) -> list[Task]:
        result: list[Task] = []
        stack = [task_id]
        while stack:
            current = stack.pop()
            for t in self.tasks.values():
                if t.parent_task_id == current:
                    result.append(t)
                    stack.append(t.id)
        return result

    async def children(self, parent_id: UUID) -> list[Task]:
        return [t for t in self.tasks.values() if t.parent_task_id == parent_id]

    async def has_incomplete_children(self, task_id: UUID) -> bool:
        return any(
            t.parent_task_id == task_id and t.status not in {STATUS_DONE, STATUS_CANCELLED}
            for t in self.tasks.values()
        )

    # ----- Assignees -----
    async def add_assignee(self, a: TaskAssignee) -> TaskAssignee:
        # idempotent
        for existing in self.assignees:
            if existing.task_id == a.task_id and existing.user_id == a.user_id:
                return existing
        self.assignees.append(a)
        return a

    async def remove_assignee(self, task_id: UUID, user_id: UUID) -> None:
        self.assignees = [
            a for a in self.assignees
            if not (a.task_id == task_id and a.user_id == user_id)
        ]

    async def list_assignees(self, task_id: UUID) -> list[TaskAssignee]:
        return [a for a in self.assignees if a.task_id == task_id]

    async def list_tasks_for_user(
        self, user_id: UUID, *, include_completed: bool = False
    ) -> list[Task]:
        ids = {a.task_id for a in self.assignees if a.user_id == user_id}
        result = [t for t in self.tasks.values() if t.id in ids]
        if not include_completed:
            result = [t for t in result if t.status not in {STATUS_DONE, STATUS_CANCELLED}]
        return result

    # ----- Attachments -----
    async def add_attachment(self, a: TaskAttachment) -> TaskAttachment:
        for existing in self.attachments.values():
            if (
                existing.task_id == a.task_id
                and existing.entity_type == a.entity_type
                and existing.entity_id == a.entity_id
            ):
                return existing
        self.attachments[a.id] = a
        return a

    async def remove_attachment(self, attachment_id: UUID) -> None:
        self.attachments.pop(attachment_id, None)

    async def list_attachments(self, task_id: UUID) -> list[TaskAttachment]:
        return [a for a in self.attachments.values() if a.task_id == task_id]

    async def list_tasks_attached_to(
        self, entity_type: str, entity_id: UUID
    ) -> list[Task]:
        ids = {
            a.task_id for a in self.attachments.values()
            if a.entity_type == entity_type and a.entity_id == entity_id
        }
        return [t for t in self.tasks.values() if t.id in ids]

    # ----- Comments -----
    async def add_comment(self, c: TaskComment) -> TaskComment:
        self.comments[c.id] = c
        return c

    async def update_comment(self, c: TaskComment) -> TaskComment:
        self.comments[c.id] = c
        return c

    async def delete_comment(self, comment_id: UUID) -> None:
        self.comments.pop(comment_id, None)

    async def get_comment(self, comment_id: UUID) -> TaskComment | None:
        return self.comments.get(comment_id)

    async def list_comments(
        self, task_id: UUID, cursor: str | None = None, limit: int = 50
    ) -> tuple[list[TaskComment], str | None]:
        rows = sorted(
            [c for c in self.comments.values() if c.task_id == task_id],
            key=lambda c: c.created_at,
        )
        start = int(base64.b64decode(cursor).decode()) if cursor else 0
        end = start + limit
        page = rows[start:end]
        nc = base64.b64encode(str(end).encode()).decode() if end < len(rows) else None
        return page, nc

    # ----- Scheduler -----
    async def find_due_soon_candidates(
        self, now: datetime, window_hours: int = 24
    ) -> list[Task]:
        from datetime import timedelta
        lo = now + timedelta(hours=window_hours - 1)
        hi = now + timedelta(hours=window_hours + 1)
        return [
            t for t in self.tasks.values()
            if t.due_date
            and lo <= t.due_date <= hi
            and t.status not in {STATUS_DONE, STATUS_CANCELLED}
            and t.due_soon_emitted_at is None
            and not t.is_archived
        ]

    async def find_overdue_candidates(self, now: datetime) -> list[Task]:
        return [
            t for t in self.tasks.values()
            if t.due_date
            and t.due_date < now
            and t.status not in {STATUS_DONE, STATUS_CANCELLED}
            and t.overdue_emitted_at is None
            and not t.is_archived
        ]

    async def stamp_due_soon_emitted(self, task_id: UUID, at: datetime) -> None:
        t = self.tasks[task_id]
        t.due_soon_emitted_at = at

    async def stamp_overdue_emitted(self, task_id: UUID, at: datetime) -> None:
        t = self.tasks[task_id]
        t.overdue_emitted_at = at

    async def claim_due_soon_tasks(
        self, now: datetime, window_hours: int = 24
    ) -> list[Task]:
        """In-memory equivalent: find + stamp atomically (no real locking needed)."""
        from datetime import timedelta
        lo = now
        hi = now + timedelta(hours=window_hours)
        candidates = [
            t for t in self.tasks.values()
            if t.due_date
            and lo < t.due_date <= hi
            and t.status not in {STATUS_DONE, STATUS_CANCELLED}
            and t.due_soon_emitted_at is None
            and not t.is_archived
        ]
        for t in candidates:
            t.due_soon_emitted_at = now
        return candidates

    async def claim_overdue_tasks(self, now: datetime) -> list[Task]:
        """In-memory equivalent: find + stamp atomically (no real locking needed)."""
        candidates = [
            t for t in self.tasks.values()
            if t.due_date
            and t.due_date < now
            and t.status not in {STATUS_DONE, STATUS_CANCELLED}
            and t.overdue_emitted_at is None
            and not t.is_archived
        ]
        for t in candidates:
            t.overdue_emitted_at = now
        return candidates


class InMemoryBoardRepository(BoardRepository):
    def __init__(self) -> None:
        self.boards: dict[UUID, Board] = {}
        self.columns: dict[UUID, BoardColumn] = {}

    async def get(self, board_id: UUID) -> Board | None:
        return self.boards.get(board_id)

    async def get_by_slug(self, slug: str) -> Board | None:
        for b in self.boards.values():
            if b.slug == slug:
                return b
        return None

    async def list(
        self, *, owner_id: UUID | None = None, include_archived: bool = False
    ) -> list[Board]:
        rows = list(self.boards.values())
        if not include_archived:
            rows = [b for b in rows if not b.is_archived]
        if owner_id is not None:
            rows = [b for b in rows if b.owner_id == owner_id or b.owner_id is None]
        return rows

    async def create(self, board: Board) -> Board:
        self.boards[board.id] = board
        return board

    async def update(self, board: Board) -> Board:
        self.boards[board.id] = board
        return board

    async def list_columns(self, board_id: UUID) -> list[BoardColumn]:
        rows = [c for c in self.columns.values() if c.board_id == board_id]
        rows.sort(key=lambda c: c.sort_order)
        return rows

    async def add_column(self, column: BoardColumn) -> BoardColumn:
        # unique-per-semantic enforcement happens in the service; fake stays dumb
        self.columns[column.id] = column
        return column

    async def update_column(self, column: BoardColumn) -> BoardColumn:
        self.columns[column.id] = column
        return column

    async def remove_column(self, column_id: UUID) -> None:
        self.columns.pop(column_id, None)

    async def get_column(self, column_id: UUID) -> BoardColumn | None:
        return self.columns.get(column_id)
