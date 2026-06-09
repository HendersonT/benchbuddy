from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.domain.common.events import EventBus
from src.domain.tasks.entities import (
    CANONICAL_STATUSES,
    RECURRENCE_NONE,
    STATUS_CANCELLED,
    STATUS_DONE,
    STATUS_TODO,
    TERMINAL_STATUSES,
    Board,
    BoardColumn,
    Task,
    TaskAssignee,
    TaskAttachment,
    TaskComment,
)
from src.domain.tasks.errors import (
    BoardNotFoundError,
    CyclicParentError,
    DuplicateColumnSemanticError,
    InvalidStatusTransitionError,
    TaskNotFoundError,
)
from src.domain.tasks.events import (
    TaskAssignedEvent,
    TaskCommentAddedEvent,
    TaskCommentMentionEvent,
    TaskCreatedEvent,
    TaskStatusChangedEvent,
    TaskUnassignedEvent,
)
from src.domain.tasks.mentions import extract_mentions
from src.domain.tasks.ports import BoardRepository, TaskRepository
from src.domain.tasks.recurrence import advance_rotation, compute_next_due


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# Cap the parent-chain walk in _guard_no_cycle. The lab will never legitimately
# nest tasks 256 deep; the cap is purely to keep a malicious or buggy caller
# from forcing an O(N) DB round-trip per cycle check.
_MAX_PARENT_DEPTH = 256


class TaskService:
    def __init__(self, repo: TaskRepository, event_bus: EventBus) -> None:
        self._repo = repo
        self._bus = event_bus

    async def create_task(
        self,
        *,
        title: str,
        description: str = "",
        status: str = STATUS_TODO,
        priority: int = 3,
        due_date: datetime | None = None,
        start_date: datetime | None = None,
        parent_task_id: UUID | None = None,
        recurrence_kind: str = RECURRENCE_NONE,
        recurrence_interval_days: int | None = None,
        recurrence_until: datetime | None = None,
        rotation_user_ids: list[UUID] | None = None,
        tags: list[str] | None = None,
        spawned_from_task_id: UUID | None = None,
        created_by: str | None = None,
    ) -> Task:
        if status not in CANONICAL_STATUSES:
            raise InvalidStatusTransitionError(f"unknown status: {status!r}")
        if priority < 1 or priority > 5:
            raise ValueError("priority must be in 1..5")
        now = _utcnow()
        task = Task(
            id=uuid4(),
            title=title,
            description=description,
            status=status,
            priority=priority,
            due_date=due_date,
            start_date=start_date,
            parent_task_id=parent_task_id,
            recurrence_kind=recurrence_kind,
            recurrence_interval_days=recurrence_interval_days,
            recurrence_until=recurrence_until,
            rotation_user_ids=rotation_user_ids or [],
            tags=tags or [],
            spawned_from_task_id=spawned_from_task_id,
            created_at=now,
            updated_at=now,
            created_by=created_by,
            updated_by=created_by,
        )
        if parent_task_id is not None:
            await self._guard_no_cycle(task.id, parent_task_id)
        created = await self._repo.create(task)
        await self._bus.publish(TaskCreatedEvent(task_id=created.id))
        return created

    async def update_task(self, task_id: UUID, **fields) -> Task:
        task = await self._repo.get(task_id)
        if task is None:
            raise TaskNotFoundError(str(task_id))
        if "parent_task_id" in fields and fields["parent_task_id"] is not None:
            await self._guard_no_cycle(task.id, fields["parent_task_id"])
        old_status = task.status
        for key, value in fields.items():
            if not hasattr(task, key):
                raise ValueError(f"unknown task field: {key!r}")
            setattr(task, key, value)
        task.updated_at = _utcnow()
        updated = await self._repo.update(task)
        new_status = updated.status
        if new_status != old_status:
            await self._bus.publish(
                TaskStatusChangedEvent(
                    task_id=updated.id, old_status=old_status, new_status=new_status
                )
            )
        return updated

    async def change_status(self, task_id: UUID, new_status: str) -> Task:
        task = await self._repo.get(task_id)
        if task is None:
            raise TaskNotFoundError(str(task_id))
        if new_status not in CANONICAL_STATUSES:
            raise InvalidStatusTransitionError(f"unknown status: {new_status!r}")
        if task.status == STATUS_CANCELLED and new_status != STATUS_CANCELLED:
            raise InvalidStatusTransitionError("cancelled tasks cannot be reopened")
        if task.status == new_status:
            return task
        old = task.status
        task.status = new_status
        task.updated_at = _utcnow()
        if new_status in TERMINAL_STATUSES:
            task.completed_at = _utcnow()
        updated = await self._repo.update(task)
        await self._bus.publish(
            TaskStatusChangedEvent(
                task_id=updated.id, old_status=old, new_status=new_status
            )
        )
        return updated

    async def archive_task(self, task_id: UUID) -> Task:
        task = await self._repo.get(task_id)
        if task is None:
            raise TaskNotFoundError(str(task_id))
        task.is_archived = True
        task.updated_at = _utcnow()
        return await self._repo.update(task)

    async def _guard_no_cycle(self, task_id: UUID, new_parent_id: UUID) -> None:
        if new_parent_id == task_id:
            raise CyclicParentError(str(task_id))
        # Walk new_parent_id's ancestor chain; if task_id appears, it's a cycle.
        # Bound the walk so a pathologically deep chain (built by an attacker
        # creating thousands of parent links) can't tie up DB connections.
        current_id: UUID | None = new_parent_id
        for _ in range(_MAX_PARENT_DEPTH):
            if current_id is None:
                return
            if current_id == task_id:
                raise CyclicParentError(str(task_id))
            current = await self._repo.get(current_id)
            current_id = current.parent_task_id if current else None
        # Walked past the depth cap without finding a cycle and without
        # reaching a root — refuse the operation rather than allow an
        # uncheckable depth.
        raise CyclicParentError(str(task_id))

    async def add_assignee(
        self,
        task_id: UUID,
        user_id: UUID,
        *,
        assigned_by: UUID | None = None,
    ) -> TaskAssignee:
        task = await self._repo.get(task_id)
        if task is None:
            raise TaskNotFoundError(str(task_id))
        existing = await self._repo.list_assignees(task_id)
        if any(a.user_id == user_id for a in existing):
            return next(a for a in existing if a.user_id == user_id)
        rec = await self._repo.add_assignee(
            TaskAssignee(task_id=task_id, user_id=user_id, assigned_by=assigned_by)
        )
        await self._bus.publish(
            TaskAssignedEvent(task_id=task_id, user_id=user_id, assigned_by=assigned_by)
        )
        return rec

    async def remove_assignee(self, task_id: UUID, user_id: UUID) -> None:
        task = await self._repo.get(task_id)
        if task is None:
            raise TaskNotFoundError(str(task_id))
        await self._repo.remove_assignee(task_id, user_id)
        await self._bus.publish(TaskUnassignedEvent(task_id=task_id, user_id=user_id))

    async def attach_to(
        self,
        task_id: UUID,
        entity_type: str,
        entity_id: UUID,
        *,
        attached_by: UUID | None = None,
    ) -> TaskAttachment:
        task = await self._repo.get(task_id)
        if task is None:
            raise TaskNotFoundError(str(task_id))
        return await self._repo.add_attachment(
            TaskAttachment(
                task_id=task_id,
                entity_type=entity_type,
                entity_id=entity_id,
                attached_by=attached_by,
            )
        )

    async def detach_from(self, task_id: UUID, attachment_id: UUID) -> None:
        await self._repo.remove_attachment(attachment_id)

    async def add_comment(
        self,
        task_id: UUID,
        *,
        author_id: UUID,
        body: str,
        resolve_mention: "callable[[str], UUID | None] | None" = None,
    ) -> TaskComment:
        task = await self._repo.get(task_id)
        if task is None:
            raise TaskNotFoundError(str(task_id))
        comment = TaskComment(
            id=uuid4(),
            task_id=task_id,
            author_id=author_id,
            body=body,
        )
        saved = await self._repo.add_comment(comment)
        await self._bus.publish(
            TaskCommentAddedEvent(
                task_id=task_id, comment_id=saved.id, author_id=author_id
            )
        )
        if resolve_mention is not None:
            seen: set[UUID] = set()
            for username in extract_mentions(body):
                user_id = resolve_mention(username)
                if user_id is None or user_id in seen:
                    continue
                seen.add(user_id)
                await self._bus.publish(
                    TaskCommentMentionEvent(
                        task_id=task_id,
                        comment_id=saved.id,
                        mentioned_user_id=user_id,
                        author_id=author_id,
                    )
                )
        return saved

    async def complete_task(self, task_id: UUID, *, force: bool = False) -> CompleteResult:
        task = await self._repo.get(task_id)
        if task is None:
            raise TaskNotFoundError(str(task_id))
        warnings: list[CompleteWarning] = []

        if await self._repo.has_incomplete_children(task_id) and not force:
            warnings.append(
                CompleteWarning(
                    code="incomplete_children",
                    message="Task has incomplete sub-tasks. Pass force=true to override.",
                )
            )
            return CompleteResult(task=task, spawned=None, warnings=warnings)

        spawned: Task | None = None
        if task.recurrence_kind != RECURRENCE_NONE:
            spawned = await self._spawn_next_occurrence(task)

        old_status = task.status
        task.status = STATUS_DONE
        task.completed_at = _utcnow()
        task.last_completed_at = _utcnow()
        task.updated_at = _utcnow()
        updated = await self._repo.update(task)
        await self._bus.publish(
            TaskStatusChangedEvent(
                task_id=updated.id,
                old_status=old_status,
                new_status=STATUS_DONE,
            )
        )
        return CompleteResult(task=updated, spawned=spawned, warnings=warnings)

    async def _spawn_next_occurrence(self, template: Task) -> Task | None:
        next_due = compute_next_due(
            template.due_date or _utcnow(),
            template.recurrence_kind,
            template.recurrence_interval_days,
        )
        if next_due is None:
            return None
        if template.recurrence_until and next_due > template.recurrence_until:
            return None

        new_assignee, new_index = advance_rotation(
            template.rotation_user_ids, template.current_rotation_index
        )
        spawned = await self.create_task(
            title=template.title,
            description=template.description,
            status=STATUS_TODO,
            priority=template.priority,
            due_date=next_due,
            recurrence_kind=template.recurrence_kind,
            recurrence_interval_days=template.recurrence_interval_days,
            recurrence_until=template.recurrence_until,
            rotation_user_ids=template.rotation_user_ids,
            tags=list(template.tags),
            spawned_from_task_id=template.id,
        )
        spawned.current_rotation_index = new_index
        await self._repo.update(spawned)

        if new_assignee is not None:
            await self.add_assignee(spawned.id, new_assignee)
        else:
            for existing in await self._repo.list_assignees(template.id):
                await self.add_assignee(spawned.id, existing.user_id)

        # Copy attachments
        for att in await self._repo.list_attachments(template.id):
            await self.attach_to(spawned.id, att.entity_type, att.entity_id)

        return spawned


@dataclass
class CompleteWarning:
    code: str
    message: str


@dataclass
class CompleteResult:
    task: Task
    spawned: Task | None
    warnings: list[CompleteWarning]


class BoardService:
    def __init__(self, repo: BoardRepository) -> None:
        self._repo = repo

    async def create_board(
        self,
        *,
        name: str,
        slug: str | None = None,
        description: str = "",
        owner_id: UUID | None = None,
        filter_json: dict | None = None,
        columns: list[dict] | None = None,
        created_by: str | None = None,
    ) -> Board:
        cols = columns or []
        semantics = [c["semantic_status"] for c in cols]
        if len(set(semantics)) != len(semantics):
            raise DuplicateColumnSemanticError(
                "columns may not share a semantic_status within one board"
            )
        now = _utcnow()
        board = Board(
            id=uuid4(),
            name=name,
            slug=slug,
            description=description,
            owner_id=owner_id,
            filter_json=filter_json or {},
            created_at=now,
            updated_at=now,
            created_by=created_by,
            updated_by=created_by,
        )
        created = await self._repo.create(board)
        for col_spec in cols:
            await self._repo.add_column(
                BoardColumn(
                    id=uuid4(),
                    board_id=created.id,
                    name=col_spec["name"],
                    semantic_status=col_spec["semantic_status"],
                    sort_order=col_spec.get("sort_order", 0),
                    wip_limit=col_spec.get("wip_limit"),
                    created_at=now,
                    updated_at=now,
                )
            )
        return created

    async def get_board(self, board_id: UUID) -> Board:
        board = await self._repo.get(board_id)
        if board is None:
            raise BoardNotFoundError(str(board_id))
        return board

    async def list_boards(
        self, *, owner_id: UUID | None = None, include_archived: bool = False
    ) -> list[Board]:
        return await self._repo.list(
            owner_id=owner_id, include_archived=include_archived
        )

    async def update_board(self, board_id: UUID, **fields) -> Board:
        board = await self.get_board(board_id)
        for key, value in fields.items():
            if not hasattr(board, key):
                raise ValueError(f"unknown board field: {key!r}")
            setattr(board, key, value)
        board.updated_at = _utcnow()
        return await self._repo.update(board)

    async def archive_board(self, board_id: UUID) -> Board:
        return await self.update_board(board_id, is_archived=True)

    async def list_columns(self, board_id: UUID) -> list[BoardColumn]:
        await self.get_board(board_id)
        return await self._repo.list_columns(board_id)

    async def add_column(
        self,
        board_id: UUID,
        *,
        name: str,
        semantic_status: str,
        sort_order: int = 0,
        wip_limit: int | None = None,
    ) -> BoardColumn:
        await self.get_board(board_id)
        if semantic_status not in CANONICAL_STATUSES:
            raise InvalidStatusTransitionError(
                f"unknown semantic_status: {semantic_status!r}"
            )
        existing = await self._repo.list_columns(board_id)
        if any(c.semantic_status == semantic_status for c in existing):
            raise DuplicateColumnSemanticError(
                f"board already has a column for {semantic_status!r}"
            )
        return await self._repo.add_column(
            BoardColumn(
                id=uuid4(),
                board_id=board_id,
                name=name,
                semantic_status=semantic_status,
                sort_order=sort_order,
                wip_limit=wip_limit,
            )
        )

    async def update_column(
        self, board_id: UUID, column_id: UUID, **fields
    ) -> BoardColumn:
        col = await self._repo.get_column(column_id)
        if col is None or col.board_id != board_id:
            raise BoardNotFoundError(f"column {column_id} not in board {board_id}")
        if "semantic_status" in fields:
            new_sem = fields["semantic_status"]
            if new_sem not in CANONICAL_STATUSES:
                raise InvalidStatusTransitionError(
                    f"unknown semantic_status: {new_sem!r}"
                )
            others = [
                c for c in await self._repo.list_columns(board_id) if c.id != column_id
            ]
            if any(c.semantic_status == new_sem for c in others):
                raise DuplicateColumnSemanticError(new_sem)
        for key, value in fields.items():
            setattr(col, key, value)
        return await self._repo.update_column(col)

    async def remove_column(self, board_id: UUID, column_id: UUID) -> None:
        col = await self._repo.get_column(column_id)
        if col is None or col.board_id != board_id:
            return
        await self._repo.remove_column(column_id)
