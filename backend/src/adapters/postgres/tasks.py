from __future__ import annotations

import base64
from datetime import datetime, timedelta
from uuid import UUID

import sqlalchemy as sa
import sqlalchemy.dialects.postgresql
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    task_assignees as t_assignees,
    task_attachments as t_attachments,
    task_comments as t_comments,
    tasks as t_tasks,
)
from src.domain.tasks.entities import (
    Task,
    TaskAssignee,
    TaskAttachment,
    TaskComment,
)
from src.domain.tasks.ports import TaskRepository


def _row_to_task(row) -> Task:
    return Task(
        id=row.id,
        title=row.title,
        description=row.description,
        status=row.status,
        priority=row.priority,
        due_date=row.due_date,
        start_date=row.start_date,
        completed_at=row.completed_at,
        parent_task_id=row.parent_task_id,
        sort_order=row.sort_order,
        recurrence_kind=row.recurrence_kind,
        recurrence_interval_days=row.recurrence_interval_days,
        recurrence_until=row.recurrence_until,
        rotation_user_ids=[UUID(x) for x in (row.rotation_user_ids or [])],
        current_rotation_index=row.current_rotation_index,
        last_completed_at=row.last_completed_at,
        last_completed_by=row.last_completed_by,
        spawned_from_task_id=row.spawned_from_task_id,
        tags=list(row.tags or []),
        is_archived=row.is_archived,
        due_soon_emitted_at=row.due_soon_emitted_at,
        overdue_emitted_at=row.overdue_emitted_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
        created_by=row.created_by,
        updated_by=row.updated_by,
    )


def _task_values(task: Task) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "due_date": task.due_date,
        "start_date": task.start_date,
        "completed_at": task.completed_at,
        "parent_task_id": task.parent_task_id,
        "sort_order": task.sort_order,
        "recurrence_kind": task.recurrence_kind,
        "recurrence_interval_days": task.recurrence_interval_days,
        "recurrence_until": task.recurrence_until,
        "rotation_user_ids": [str(u) for u in task.rotation_user_ids],
        "current_rotation_index": task.current_rotation_index,
        "last_completed_at": task.last_completed_at,
        "last_completed_by": task.last_completed_by,
        "spawned_from_task_id": task.spawned_from_task_id,
        "tags": list(task.tags),
        "is_archived": task.is_archived,
        "due_soon_emitted_at": task.due_soon_emitted_at,
        "overdue_emitted_at": task.overdue_emitted_at,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "created_by": task.created_by,
        "updated_by": task.updated_by,
    }


class PostgresTaskRepository(TaskRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    # ---- Tasks ----

    async def get(self, task_id: UUID) -> Task | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(sa.select(t_tasks).where(t_tasks.c.id == task_id))
            ).first()
        return _row_to_task(row) if row else None

    async def create(self, task: Task) -> Task:
        async with self._engine.begin() as conn:
            await conn.execute(sa.insert(t_tasks).values(_task_values(task)))
        return task

    async def update(self, task: Task) -> Task:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(t_tasks)
                .where(t_tasks.c.id == task.id)
                .values(_task_values(task))
            )
        return task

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
    ) -> tuple[list[Task], str | None]:
        stmt = sa.select(t_tasks)
        if not include_archived:
            stmt = stmt.where(t_tasks.c.is_archived.is_(False))
        if status:
            stmt = stmt.where(t_tasks.c.status.in_(status))
        if priority_min is not None:
            stmt = stmt.where(t_tasks.c.priority >= priority_min)
        if due_before is not None:
            stmt = stmt.where(t_tasks.c.due_date <= due_before)
        if due_after is not None:
            stmt = stmt.where(t_tasks.c.due_date >= due_after)
        if parent_id is not None:
            stmt = stmt.where(t_tasks.c.parent_task_id == parent_id)
        if search:
            like = f"%{search}%"
            stmt = stmt.where(
                sa.or_(t_tasks.c.title.ilike(like), t_tasks.c.description.ilike(like))
            )
        if tags_any:
            stmt = stmt.where(
                sa.text("tasks.tags::jsonb ?| :tag_list")
            ).params(tag_list=list(tags_any))
        if assignee_id is not None:
            stmt = stmt.where(
                t_tasks.c.id.in_(
                    sa.select(t_assignees.c.task_id).where(
                        t_assignees.c.user_id == assignee_id
                    )
                )
            )
        if attached_to is not None:
            et, eid = attached_to
            stmt = stmt.where(
                t_tasks.c.id.in_(
                    sa.select(t_attachments.c.task_id).where(
                        sa.and_(
                            t_attachments.c.entity_type == et,
                            t_attachments.c.entity_id == eid,
                        )
                    )
                )
            )
        stmt = stmt.order_by(t_tasks.c.sort_order, t_tasks.c.created_at)
        offset = int(base64.b64decode(cursor).decode()) if cursor else 0
        stmt = stmt.offset(offset).limit(limit + 1)
        async with self._engine.connect() as conn:
            rows = list((await conn.execute(stmt)).all())
        has_more = len(rows) > limit
        page = rows[:limit]
        next_cursor = (
            base64.b64encode(str(offset + limit).encode()).decode() if has_more else None
        )
        return [_row_to_task(r) for r in page], next_cursor

    async def ancestors(self, task_id: UUID) -> list[Task]:
        """Recursive CTE walking up parent_task_id to collect all ancestors."""
        async with self._engine.connect() as conn:
            sql = sa.text(
                """
                WITH RECURSIVE chain AS (
                    SELECT * FROM tasks WHERE id = :id
                    UNION ALL
                    SELECT t.* FROM tasks t
                    JOIN chain c ON c.parent_task_id = t.id
                )
                SELECT * FROM chain WHERE id != :id ORDER BY created_at
                """
            )
            result = await conn.execute(sql, {"id": task_id})
            return [_row_to_task(r) for r in result]

    async def descendants(self, task_id: UUID) -> list[Task]:
        """Recursive CTE collecting all descendants of task_id."""
        async with self._engine.connect() as conn:
            sql = sa.text(
                """
                WITH RECURSIVE tree AS (
                    SELECT * FROM tasks WHERE parent_task_id = :id
                    UNION ALL
                    SELECT t.* FROM tasks t
                    JOIN tree ON t.parent_task_id = tree.id
                )
                SELECT * FROM tree ORDER BY sort_order, created_at
                """
            )
            result = await conn.execute(sql, {"id": task_id})
            return [_row_to_task(r) for r in result]

    async def children(self, parent_id: UUID) -> list[Task]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(
                sa.select(t_tasks)
                .where(t_tasks.c.parent_task_id == parent_id)
                .order_by(t_tasks.c.sort_order, t_tasks.c.created_at)
            )
            return [_row_to_task(r) for r in rows]

    async def has_incomplete_children(self, task_id: UUID) -> bool:
        async with self._engine.connect() as conn:
            count = (
                await conn.execute(
                    sa.select(sa.func.count())
                    .select_from(t_tasks)
                    .where(t_tasks.c.parent_task_id == task_id)
                    .where(t_tasks.c.status.notin_(["done", "cancelled"]))
                )
            ).scalar_one()
        return count > 0

    # ---- Assignees ----

    async def add_assignee(self, a: TaskAssignee) -> TaskAssignee:
        async with self._engine.begin() as conn:
            await conn.execute(
                sqlalchemy.dialects.postgresql.insert(t_assignees)
                .values(
                    task_id=a.task_id,
                    user_id=a.user_id,
                    assigned_at=a.assigned_at,
                    assigned_by=a.assigned_by,
                )
                .on_conflict_do_nothing()
            )
        return a

    async def remove_assignee(self, task_id: UUID, user_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(t_assignees).where(
                    sa.and_(
                        t_assignees.c.task_id == task_id,
                        t_assignees.c.user_id == user_id,
                    )
                )
            )

    async def list_assignees(self, task_id: UUID) -> list[TaskAssignee]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(
                sa.select(t_assignees).where(t_assignees.c.task_id == task_id)
            )
            return [
                TaskAssignee(
                    task_id=r.task_id,
                    user_id=r.user_id,
                    assigned_at=r.assigned_at,
                    assigned_by=r.assigned_by,
                )
                for r in rows
            ]

    async def list_tasks_for_user(
        self, user_id: UUID, *, include_completed: bool = False
    ) -> list[Task]:
        stmt = (
            sa.select(t_tasks)
            .join(t_assignees, t_assignees.c.task_id == t_tasks.c.id)
            .where(t_assignees.c.user_id == user_id)
            .where(t_tasks.c.is_archived.is_(False))
        )
        if not include_completed:
            stmt = stmt.where(t_tasks.c.status.notin_(["done", "cancelled"]))
        stmt = stmt.order_by(t_tasks.c.due_date.asc().nullslast())
        async with self._engine.connect() as conn:
            rows = await conn.execute(stmt)
            return [_row_to_task(r) for r in rows]

    # ---- Attachments ----

    async def add_attachment(self, a: TaskAttachment) -> TaskAttachment:
        async with self._engine.begin() as conn:
            await conn.execute(
                sqlalchemy.dialects.postgresql.insert(t_attachments)
                .values(
                    id=a.id,
                    task_id=a.task_id,
                    entity_type=a.entity_type,
                    entity_id=a.entity_id,
                    attached_at=a.attached_at,
                    attached_by=a.attached_by,
                )
                .on_conflict_do_nothing(constraint="uq_task_attachments")
            )
        return a

    async def remove_attachment(self, attachment_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(t_attachments).where(t_attachments.c.id == attachment_id)
            )

    async def list_attachments(self, task_id: UUID) -> list[TaskAttachment]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(
                sa.select(t_attachments).where(t_attachments.c.task_id == task_id)
            )
            return [
                TaskAttachment(
                    id=r.id,
                    task_id=r.task_id,
                    entity_type=r.entity_type,
                    entity_id=r.entity_id,
                    attached_at=r.attached_at,
                    attached_by=r.attached_by,
                )
                for r in rows
            ]

    async def list_tasks_attached_to(
        self, entity_type: str, entity_id: UUID
    ) -> list[Task]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(
                sa.select(t_tasks)
                .join(t_attachments, t_attachments.c.task_id == t_tasks.c.id)
                .where(t_attachments.c.entity_type == entity_type)
                .where(t_attachments.c.entity_id == entity_id)
            )
            return [_row_to_task(r) for r in rows]

    # ---- Comments ----

    async def add_comment(self, c: TaskComment) -> TaskComment:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(t_comments).values(
                    id=c.id,
                    task_id=c.task_id,
                    author_id=c.author_id,
                    body=c.body,
                    created_at=c.created_at,
                    updated_at=c.updated_at,
                    created_by=c.created_by,
                    updated_by=c.updated_by,
                )
            )
        return c

    async def update_comment(self, c: TaskComment) -> TaskComment:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(t_comments)
                .where(t_comments.c.id == c.id)
                .values(body=c.body, updated_at=c.updated_at, updated_by=c.updated_by)
            )
        return c

    async def delete_comment(self, comment_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(t_comments).where(t_comments.c.id == comment_id)
            )

    async def get_comment(self, comment_id: UUID) -> TaskComment | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(t_comments).where(t_comments.c.id == comment_id)
                )
            ).first()
        if row is None:
            return None
        return TaskComment(
            id=row.id,
            task_id=row.task_id,
            author_id=row.author_id,
            body=row.body,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def list_comments(
        self, task_id: UUID, cursor: str | None = None, limit: int = 50
    ) -> tuple[list[TaskComment], str | None]:
        offset = int(base64.b64decode(cursor).decode()) if cursor else 0
        async with self._engine.connect() as conn:
            rows = list(
                (
                    await conn.execute(
                        sa.select(t_comments)
                        .where(t_comments.c.task_id == task_id)
                        .order_by(t_comments.c.created_at)
                        .offset(offset)
                        .limit(limit + 1)
                    )
                ).all()
            )
        has_more = len(rows) > limit
        page = rows[:limit]
        next_cursor = (
            base64.b64encode(str(offset + limit).encode()).decode() if has_more else None
        )
        return (
            [
                TaskComment(
                    id=r.id,
                    task_id=r.task_id,
                    author_id=r.author_id,
                    body=r.body,
                    created_at=r.created_at,
                    updated_at=r.updated_at,
                    created_by=r.created_by,
                    updated_by=r.updated_by,
                )
                for r in page
            ],
            next_cursor,
        )

    # ---- Scheduler ----

    async def find_due_soon_candidates(
        self, now: datetime, window_hours: int = 24
    ) -> list[Task]:
        lo = now + timedelta(hours=window_hours - 1)
        hi = now + timedelta(hours=window_hours + 1)
        async with self._engine.connect() as conn:
            rows = await conn.execute(
                sa.select(t_tasks)
                .where(t_tasks.c.due_date.between(lo, hi))
                .where(t_tasks.c.status.notin_(["done", "cancelled"]))
                .where(t_tasks.c.due_soon_emitted_at.is_(None))
                .where(t_tasks.c.is_archived.is_(False))
            )
            return [_row_to_task(r) for r in rows]

    async def find_overdue_candidates(self, now: datetime) -> list[Task]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(
                sa.select(t_tasks)
                .where(t_tasks.c.due_date < now)
                .where(t_tasks.c.status.notin_(["done", "cancelled"]))
                .where(t_tasks.c.overdue_emitted_at.is_(None))
                .where(t_tasks.c.is_archived.is_(False))
            )
            return [_row_to_task(r) for r in rows]

    async def stamp_due_soon_emitted(self, task_id: UUID, at: datetime) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(t_tasks)
                .where(t_tasks.c.id == task_id)
                .values(due_soon_emitted_at=at)
            )

    async def stamp_overdue_emitted(self, task_id: UUID, at: datetime) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(t_tasks)
                .where(t_tasks.c.id == task_id)
                .values(overdue_emitted_at=at)
            )

    async def claim_due_soon_tasks(
        self, now: datetime, window_hours: int = 24
    ) -> list[Task]:
        """Atomically find+stamp due-soon tasks.

        Uses a CTE with FOR UPDATE SKIP LOCKED so concurrent scheduler
        instances each claim a disjoint set — eliminating the duplicate-emit
        race between a SELECT and a subsequent UPDATE in separate statements.

        The stamp (``due_soon_emitted_at``) is only ever written here; unrelated
        updates (description, title, etc.) never touch it, so F-07-05 cannot
        occur as long as callers don't explicitly pass ``due_soon_emitted_at``
        through ``update_task``.
        """
        lo = now
        hi = now + timedelta(hours=window_hours)
        sql = sa.text(
            """
            WITH candidates AS (
                SELECT id FROM tasks
                WHERE due_date > :lo
                  AND due_date <= :hi
                  AND status NOT IN ('done', 'cancelled')
                  AND due_soon_emitted_at IS NULL
                  AND is_archived = false
                FOR UPDATE SKIP LOCKED
            )
            UPDATE tasks
               SET due_soon_emitted_at = :now
             WHERE id IN (SELECT id FROM candidates)
            RETURNING *
            """
        )
        async with self._engine.begin() as conn:
            rows = list((await conn.execute(sql, {"lo": lo, "hi": hi, "now": now})).all())
        return [_row_to_task(r) for r in rows]

    async def claim_overdue_tasks(self, now: datetime) -> list[Task]:
        """Atomically find+stamp overdue tasks.

        Same concurrency guarantee as ``claim_due_soon_tasks``.
        """
        sql = sa.text(
            """
            WITH candidates AS (
                SELECT id FROM tasks
                WHERE due_date < :now
                  AND status NOT IN ('done', 'cancelled')
                  AND overdue_emitted_at IS NULL
                  AND is_archived = false
                FOR UPDATE SKIP LOCKED
            )
            UPDATE tasks
               SET overdue_emitted_at = :now
             WHERE id IN (SELECT id FROM candidates)
            RETURNING *
            """
        )
        async with self._engine.begin() as conn:
            rows = list((await conn.execute(sql, {"now": now})).all())
        return [_row_to_task(r) for r in rows]
