from __future__ import annotations

from datetime import datetime

from src.domain.common.events import EventBus
from src.domain.tasks.events import TaskDueSoonEvent, TaskOverdueEvent
from src.domain.tasks.ports import TaskRepository


async def emit_due_events(
    repo: TaskRepository, bus: EventBus, now: datetime
) -> None:
    """Find tasks that have just crossed the due-soon or overdue boundary
    and emit one event per task. Stamps the task so the next call is a no-op.

    Uses atomic claim methods (``claim_due_soon_tasks`` /
    ``claim_overdue_tasks``) that SELECT + UPDATE in a single transaction
    with ``FOR UPDATE SKIP LOCKED``.  Concurrent scheduler instances therefore
    each claim a disjoint set, preventing double-emit (F-09-01).  The stamp is
    never cleared by unrelated task updates, so a description change followed
    by another scheduler tick does not re-emit (F-07-05).
    """
    for task in await repo.claim_due_soon_tasks(now):
        await bus.publish(TaskDueSoonEvent(task_id=task.id))

    for task in await repo.claim_overdue_tasks(now):
        await bus.publish(TaskOverdueEvent(task_id=task.id))
