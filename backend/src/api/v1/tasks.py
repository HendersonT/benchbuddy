from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    Meta,
    MyTaskSummary,
    TaskAssigneeResponse,
    TaskAttachmentRef,
    TaskAttachmentResponse,
    TaskCommentCreate,
    TaskCommentResponse,
    TaskCommentUpdate,
    TaskCompleteResponse,
    TaskCompleteWarning,
    TaskCreate,
    TaskDetail,
    TaskStatusChange,
    TaskSummary,
    TaskUpdate,
)
from src.dependencies import get_task_service, get_user_repository, get_wiki_service
from src.domain.tasks.entities import (
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    Task,
    TaskComment,
)
from src.domain.tasks.errors import (
    CyclicParentError,
    InvalidStatusTransitionError,
    TaskNotFoundError,
)
from src.domain.tasks.services import TaskService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["tasks"])


def _summary(
    task: Task,
    *,
    assignee_ids: list[UUID],
    attachment_count: int,
    comment_count: int,
    has_subtasks: bool,
) -> TaskSummary:
    return TaskSummary(
        id=task.id,
        title=task.title,
        status=task.status,
        priority=task.priority,
        due_date=task.due_date,
        completed_at=task.completed_at,
        parent_task_id=task.parent_task_id,
        sort_order=task.sort_order,
        tags=task.tags,
        assignee_ids=assignee_ids,
        attachment_count=attachment_count,
        comment_count=comment_count,
        has_subtasks=has_subtasks,
    )


async def _summarize(svc: TaskService, task: Task) -> TaskSummary:
    repo = svc._repo  # internal access ok within api module
    assignees = await repo.list_assignees(task.id)
    attachments = await repo.list_attachments(task.id)
    comments, _ = await repo.list_comments(task.id, limit=1)
    children = await repo.children(task.id)
    return _summary(
        task,
        assignee_ids=[a.user_id for a in assignees],
        attachment_count=len(attachments),
        comment_count=len(comments),
        has_subtasks=len(children) > 0,
    )


@router.post("/tasks", response_model=ApiResponse[TaskSummary], status_code=201)
async def create_task(
    body: TaskCreate,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
    wiki: WikiService = Depends(get_wiki_service),
):
    try:
        task = await svc.create_task(
            title=body.title,
            description=body.description,
            status=body.status,
            priority=body.priority,
            due_date=body.due_date,
            start_date=body.start_date,
            parent_task_id=body.parent_task_id,
            recurrence_kind=body.recurrence_kind,
            recurrence_interval_days=body.recurrence_interval_days,
            recurrence_until=body.recurrence_until,
            rotation_user_ids=body.rotation_user_ids,
            tags=body.tags,
            created_by=user.name,
        )
    except (CyclicParentError, InvalidStatusTransitionError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    for uid in body.assignees:
        await svc.add_assignee(task.id, uid, assigned_by=user.id)
    for att in body.attachments:
        await svc.attach_to(task.id, att.entity_type, att.entity_id, attached_by=user.id)
    if body.description:
        await wiki.sync_links_from_markdown("task", task.id, body.description)
    return ApiResponse(data=await _summarize(svc, task))


@router.get("/tasks", response_model=ApiResponse[list[TaskSummary]])
async def list_tasks(
    status: list[str] | None = Query(default=None),
    assignee_id: UUID | None = None,
    tag: list[str] | None = Query(default=None),
    priority_min: int | None = None,
    due_before: datetime | None = None,
    due_after: datetime | None = None,
    search: str | None = None,
    parent_id: UUID | None = None,
    include_archived: bool = False,
    cursor: str | None = None,
    limit: int = 50,
    user: AuthUser = Depends(get_current_user),
    svc: TaskService = Depends(get_task_service),
):
    rows, next_cursor = await svc._repo.list_all(
        status=status,
        assignee_id=assignee_id,
        tags_any=tag,
        priority_min=priority_min,
        due_before=due_before,
        due_after=due_after,
        search=search,
        parent_id=parent_id,
        include_archived=include_archived,
        cursor=cursor,
        limit=limit,
    )
    summaries = [await _summarize(svc, t) for t in rows]
    return ApiResponse(
        data=summaries, meta=Meta(cursor=next_cursor, has_more=next_cursor is not None)
    )


@router.get("/tasks/my", response_model=ApiResponse[list[TaskSummary]])
async def list_my_tasks(
    user: AuthUser = Depends(get_current_user),
    svc: TaskService = Depends(get_task_service),
):
    tasks = await svc._repo.list_tasks_for_user(user.id)
    return ApiResponse(data=[await _summarize(svc, t) for t in tasks])


@router.get("/tasks/my-summary", response_model=ApiResponse[MyTaskSummary])
async def my_summary(
    user: AuthUser = Depends(get_current_user),
    svc: TaskService = Depends(get_task_service),
):
    now = datetime.now(timezone.utc)
    end_today = now.replace(hour=23, minute=59, second=59, microsecond=0)
    end_week = now + timedelta(days=7)
    tasks = await svc._repo.list_tasks_for_user(user.id)
    due_today: list[Task] = []
    overdue: list[Task] = []
    in_progress: list[Task] = []
    this_week: list[Task] = []
    for t in tasks:
        if t.status == STATUS_IN_PROGRESS:
            in_progress.append(t)
        if t.due_date is None:
            continue
        if t.due_date < now:
            overdue.append(t)
        elif t.due_date <= end_today:
            due_today.append(t)
        elif t.due_date <= end_week:
            this_week.append(t)
    return ApiResponse(
        data=MyTaskSummary(
            due_today=[await _summarize(svc, t) for t in due_today],
            overdue=[await _summarize(svc, t) for t in overdue],
            in_progress=[await _summarize(svc, t) for t in in_progress],
            this_week=[await _summarize(svc, t) for t in this_week],
        )
    )


@router.get("/tasks/due-between", response_model=ApiResponse[list[TaskSummary]])
async def due_between(
    from_: datetime = Query(..., alias="from"),
    to: datetime = Query(...),
    user: AuthUser = Depends(get_current_user),
    svc: TaskService = Depends(get_task_service),
):
    rows, _ = await svc._repo.list_all(due_after=from_, due_before=to, limit=500)
    return ApiResponse(data=[await _summarize(svc, t) for t in rows])


@router.get(
    "/tasks/attached/{entity_type}/{entity_id}",
    response_model=ApiResponse[list[TaskSummary]],
)
async def list_attached(
    entity_type: str,
    entity_id: UUID,
    user: AuthUser = Depends(get_current_user),
    svc: TaskService = Depends(get_task_service),
):
    tasks = await svc._repo.list_tasks_attached_to(entity_type, entity_id)
    return ApiResponse(data=[await _summarize(svc, t) for t in tasks])


@router.get("/tasks/{task_id}", response_model=ApiResponse[TaskDetail])
async def get_task(
    task_id: UUID,
    user: AuthUser = Depends(get_current_user),
    svc: TaskService = Depends(get_task_service),
):
    task = await svc._repo.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    assignees = await svc._repo.list_assignees(task_id)
    attachments = await svc._repo.list_attachments(task_id)
    children = await svc._repo.children(task_id)
    comments, _ = await svc._repo.list_comments(task_id, limit=20)
    summary = _summary(
        task,
        assignee_ids=[a.user_id for a in assignees],
        attachment_count=len(attachments),
        comment_count=len(comments),
        has_subtasks=len(children) > 0,
    )
    detail = TaskDetail(
        **summary.model_dump(),
        description=task.description,
        start_date=task.start_date,
        recurrence_kind=task.recurrence_kind,
        recurrence_interval_days=task.recurrence_interval_days,
        recurrence_until=task.recurrence_until,
        rotation_user_ids=task.rotation_user_ids,
        current_rotation_index=task.current_rotation_index,
        is_archived=task.is_archived,
        spawned_from_task_id=task.spawned_from_task_id,
        last_completed_at=task.last_completed_at,
        last_completed_by=task.last_completed_by,
        attachments=[
            TaskAttachmentResponse(
                id=a.id,
                entity_type=a.entity_type,
                entity_id=a.entity_id,
                attached_at=a.attached_at,
            )
            for a in attachments
        ],
        assignees=[
            TaskAssigneeResponse(user_id=a.user_id, assigned_at=a.assigned_at)
            for a in assignees
        ],
        sub_tasks=[await _summarize(svc, c) for c in children],
        recent_comments=[
            TaskCommentResponse(
                id=c.id,
                task_id=c.task_id,
                author_id=c.author_id,
                body=c.body,
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
            for c in comments
        ],
        created_at=task.created_at,
        updated_at=task.updated_at,
    )
    return ApiResponse(data=detail)


@router.patch("/tasks/{task_id}", response_model=ApiResponse[TaskSummary])
async def update_task(
    task_id: UUID,
    body: TaskUpdate,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
    wiki: WikiService = Depends(get_wiki_service),
):
    fields = body.model_dump(exclude_unset=True)
    try:
        task = await svc.update_task(task_id, **fields)
    except TaskNotFoundError:
        raise HTTPException(status_code=404, detail="task not found")
    except (CyclicParentError, InvalidStatusTransitionError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    if "description" in fields:
        await wiki.sync_links_from_markdown("task", task.id, task.description)
    return ApiResponse(data=await _summarize(svc, task))


@router.delete("/tasks/{task_id}", status_code=204)
async def archive_task(
    task_id: UUID,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
):
    try:
        await svc.archive_task(task_id)
    except TaskNotFoundError:
        raise HTTPException(status_code=404)


@router.post("/tasks/{task_id}/status", response_model=ApiResponse[TaskSummary])
async def change_status(
    task_id: UUID,
    body: TaskStatusChange,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
):
    try:
        task = await svc.change_status(task_id, body.status)
    except TaskNotFoundError:
        raise HTTPException(status_code=404)
    except InvalidStatusTransitionError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(data=await _summarize(svc, task))


@router.post(
    "/tasks/{task_id}/complete", response_model=ApiResponse[TaskCompleteResponse]
)
async def complete_task(
    task_id: UUID,
    force: bool = False,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
):
    try:
        result = await svc.complete_task(task_id, force=force)
    except TaskNotFoundError:
        raise HTTPException(status_code=404)
    return ApiResponse(
        data=TaskCompleteResponse(
            task=await _summarize(svc, result.task),
            spawned=(await _summarize(svc, result.spawned)) if result.spawned else None,
            warnings=[TaskCompleteWarning(code=w.code, message=w.message) for w in result.warnings],
        )
    )


@router.post(
    "/tasks/{task_id}/assignees",
    response_model=ApiResponse[TaskAssigneeResponse],
    status_code=201,
)
async def add_assignee(
    task_id: UUID,
    body: dict,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
):
    target_user_id = UUID(body["user_id"])
    rec = await svc.add_assignee(task_id, target_user_id, assigned_by=user.id)
    return ApiResponse(
        data=TaskAssigneeResponse(user_id=rec.user_id, assigned_at=rec.assigned_at)
    )


@router.delete("/tasks/{task_id}/assignees/{user_id}", status_code=204)
async def remove_assignee(
    task_id: UUID,
    user_id: UUID,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
):
    await svc.remove_assignee(task_id, user_id)


@router.post(
    "/tasks/{task_id}/attachments",
    response_model=ApiResponse[TaskAttachmentResponse],
    status_code=201,
)
async def add_attachment(
    task_id: UUID,
    body: TaskAttachmentRef,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
):
    rec = await svc.attach_to(task_id, body.entity_type, body.entity_id, attached_by=user.id)
    return ApiResponse(
        data=TaskAttachmentResponse(
            id=rec.id,
            entity_type=rec.entity_type,
            entity_id=rec.entity_id,
            attached_at=rec.attached_at,
        )
    )


@router.delete("/tasks/{task_id}/attachments/{attachment_id}", status_code=204)
async def remove_attachment(
    task_id: UUID,
    attachment_id: UUID,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
):
    await svc.detach_from(task_id, attachment_id)


@router.get(
    "/tasks/{task_id}/comments", response_model=ApiResponse[list[TaskCommentResponse]]
)
async def list_comments(
    task_id: UUID,
    cursor: str | None = None,
    limit: int = 50,
    user: AuthUser = Depends(get_current_user),
    svc: TaskService = Depends(get_task_service),
):
    rows, next_cursor = await svc._repo.list_comments(task_id, cursor=cursor, limit=limit)
    return ApiResponse(
        data=[
            TaskCommentResponse(
                id=c.id,
                task_id=c.task_id,
                author_id=c.author_id,
                body=c.body,
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
            for c in rows
        ],
        meta=Meta(cursor=next_cursor, has_more=next_cursor is not None),
    )


@router.post(
    "/tasks/{task_id}/comments",
    response_model=ApiResponse[TaskCommentResponse],
    status_code=201,
)
async def add_comment(
    task_id: UUID,
    body: TaskCommentCreate,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
    wiki: WikiService = Depends(get_wiki_service),
    user_repo=Depends(get_user_repository),
):
    # Build a sync mention resolver that looks up by name (best-effort).
    # Pre-fetch users so the resolver can be called synchronously.
    all_users = await user_repo.list_users()
    name_map = {u.name.split()[0].lower(): u.id for u in all_users}

    def resolve(username: str) -> UUID | None:
        return name_map.get(username.lower())

    comment = await svc.add_comment(
        task_id, author_id=user.id, body=body.body, resolve_mention=resolve
    )
    await wiki.sync_links_from_markdown("task", task_id, body.body)
    return ApiResponse(
        data=TaskCommentResponse(
            id=comment.id,
            task_id=comment.task_id,
            author_id=comment.author_id,
            body=comment.body,
            created_at=comment.created_at,
            updated_at=comment.updated_at,
        )
    )


@router.patch(
    "/tasks/{task_id}/comments/{comment_id}",
    response_model=ApiResponse[TaskCommentResponse],
)
async def update_comment(
    task_id: UUID,
    comment_id: UUID,
    body: TaskCommentUpdate,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
    wiki: WikiService = Depends(get_wiki_service),
):
    comment = await svc._repo.get_comment(comment_id)
    if comment is None or comment.task_id != task_id:
        raise HTTPException(status_code=404)
    if comment.author_id != user.id:
        raise HTTPException(status_code=403, detail="only author may edit")
    comment.body = body.body
    comment.updated_at = datetime.now(timezone.utc)
    comment.updated_by = user.name
    saved = await svc._repo.update_comment(comment)
    await wiki.sync_links_from_markdown("task", task_id, saved.body)
    return ApiResponse(
        data=TaskCommentResponse(
            id=saved.id,
            task_id=saved.task_id,
            author_id=saved.author_id,
            body=saved.body,
            created_at=saved.created_at,
            updated_at=saved.updated_at,
        )
    )


@router.delete("/tasks/{task_id}/comments/{comment_id}", status_code=204)
async def delete_comment(
    task_id: UUID,
    comment_id: UUID,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
):
    comment = await svc._repo.get_comment(comment_id)
    if comment is None:
        raise HTTPException(status_code=404)
    if comment.author_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403)
    await svc._repo.delete_comment(comment_id)


@router.get(
    "/tasks/{task_id}/descendants", response_model=ApiResponse[list[TaskSummary]]
)
async def descendants(
    task_id: UUID,
    user: AuthUser = Depends(get_current_user),
    svc: TaskService = Depends(get_task_service),
):
    rows = await svc._repo.descendants(task_id)
    return ApiResponse(data=[await _summarize(svc, t) for t in rows])
