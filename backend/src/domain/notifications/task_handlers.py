from __future__ import annotations

from src.domain.notifications.services import NotificationService
from src.domain.tasks.events import (
    TaskAssignedEvent,
    TaskCommentMentionEvent,
    TaskDueSoonEvent,
    TaskOverdueEvent,
)
from src.domain.tasks.ports import TaskRepository


class TaskNotificationHandlers:
    """Event handlers that bridge task domain events → in-app notifications.

    An instance is registered as a subscriber on the shared ``InMemoryEventBus``
    at application startup so that task mutations automatically produce
    notifications without the task service knowing about the notifications
    domain.
    """

    def __init__(
        self,
        notifications: NotificationService,
        task_repo: TaskRepository,
    ) -> None:
        self._n = notifications
        self._tasks = task_repo

    async def on_assigned(self, event: TaskAssignedEvent) -> None:
        task = await self._tasks.get(event.task_id)
        if task is None:
            return
        await self._n.create_notification(
            user_id=event.user_id,
            type="task_assigned",
            title=f"Assigned: {task.title}",
            message=task.description[:200] if task.description else "",
            channel="in_app",
            related_entity_type="task",
            related_entity_id=task.id,
        )

    async def on_due_soon(self, event: TaskDueSoonEvent) -> None:
        task = await self._tasks.get(event.task_id)
        if task is None:
            return
        for assignee in await self._tasks.list_assignees(task.id):
            await self._n.create_notification(
                user_id=assignee.user_id,
                type="task_due_soon",
                title=f"Due soon: {task.title}",
                message=(
                    f"Due {task.due_date.isoformat()}" if task.due_date else "Due soon"
                ),
                channel="in_app",
                related_entity_type="task",
                related_entity_id=task.id,
            )

    async def on_overdue(self, event: TaskOverdueEvent) -> None:
        task = await self._tasks.get(event.task_id)
        if task is None:
            return
        for assignee in await self._tasks.list_assignees(task.id):
            await self._n.create_notification(
                user_id=assignee.user_id,
                type="task_overdue",
                title=f"Overdue: {task.title}",
                message="",
                channel="in_app",
                related_entity_type="task",
                related_entity_id=task.id,
            )

    async def on_mention(self, event: TaskCommentMentionEvent) -> None:
        task = await self._tasks.get(event.task_id)
        if task is None:
            return
        await self._n.create_notification(
            user_id=event.mentioned_user_id,
            type="task_mention",
            title=f"Mentioned: {task.title}",
            message="",
            channel="in_app",
            related_entity_type="task",
            related_entity_id=task.id,
        )
