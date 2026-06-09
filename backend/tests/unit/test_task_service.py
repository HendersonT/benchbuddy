from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from src.domain.common.events import DomainEvent, EventBus
from src.domain.tasks.entities import (
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    STATUS_TODO,
    Task,
)
from src.domain.tasks.errors import (
    InvalidStatusTransitionError,
    TaskNotFoundError,
)
from src.domain.tasks.events import (
    TaskCreatedEvent,
    TaskStatusChangedEvent,
)
from src.domain.tasks.services import TaskService
from tests.fakes.tasks import InMemoryTaskRepository

UTC = timezone.utc


class CapturingBus(EventBus):
    def __init__(self) -> None:
        self.events: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self.events.append(event)


def make_service() -> tuple[TaskService, InMemoryTaskRepository, CapturingBus]:
    repo = InMemoryTaskRepository()
    bus = CapturingBus()
    svc = TaskService(repo, bus)
    return svc, repo, bus


async def test_create_task_persists_and_emits_event():
    svc, repo, bus = make_service()
    task = await svc.create_task(title="Pick up reagents", created_by="ada")
    assert task.id in repo.tasks
    assert task.title == "Pick up reagents"
    assert task.status == STATUS_TODO
    assert any(isinstance(e, TaskCreatedEvent) for e in bus.events)


async def test_update_task_updates_fields():
    svc, repo, _bus = make_service()
    task = await svc.create_task(title="t")
    updated = await svc.update_task(task.id, description="new desc", priority=5)
    assert updated.description == "new desc"
    assert updated.priority == 5


async def test_update_task_raises_if_missing():
    svc, _repo, _bus = make_service()
    with pytest.raises(TaskNotFoundError):
        await svc.update_task(uuid4(), description="x")


async def test_change_status_emits_event_and_sets_completed_at_on_done():
    svc, repo, bus = make_service()
    task = await svc.create_task(title="t")
    bus.events.clear()
    updated = await svc.change_status(task.id, STATUS_DONE)
    assert updated.status == STATUS_DONE
    assert updated.completed_at is not None
    assert any(isinstance(e, TaskStatusChangedEvent) for e in bus.events)


async def test_cancelled_is_terminal():
    svc, _repo, _bus = make_service()
    task = await svc.create_task(title="t")
    await svc.change_status(task.id, "cancelled")
    with pytest.raises(InvalidStatusTransitionError):
        await svc.change_status(task.id, STATUS_IN_PROGRESS)


async def test_archive_marks_archived():
    svc, repo, _bus = make_service()
    task = await svc.create_task(title="t")
    await svc.archive_task(task.id)
    assert repo.tasks[task.id].is_archived is True


from src.domain.tasks.entities import (
    RECURRENCE_DAILY,
    RECURRENCE_WEEKLY,
    TaskAttachment,
)
from src.domain.tasks.errors import CyclicParentError
from src.domain.tasks.events import (
    TaskAssignedEvent,
    TaskCommentAddedEvent,
    TaskCommentMentionEvent,
    TaskUnassignedEvent,
)


async def test_add_assignee_idempotent_and_emits_event():
    svc, repo, bus = make_service()
    task = await svc.create_task(title="t")
    bus.events.clear()
    u = uuid4()
    await svc.add_assignee(task.id, u, assigned_by=None)
    await svc.add_assignee(task.id, u, assigned_by=None)
    assert len([a for a in repo.assignees if a.task_id == task.id]) == 1
    assert sum(isinstance(e, TaskAssignedEvent) for e in bus.events) == 1


async def test_remove_assignee_emits_event():
    svc, _repo, bus = make_service()
    task = await svc.create_task(title="t")
    u = uuid4()
    await svc.add_assignee(task.id, u)
    bus.events.clear()
    await svc.remove_assignee(task.id, u)
    assert any(isinstance(e, TaskUnassignedEvent) for e in bus.events)


async def test_attach_to_idempotent():
    svc, repo, _bus = make_service()
    task = await svc.create_task(title="t")
    proj_id = uuid4()
    await svc.attach_to(task.id, "project", proj_id, attached_by=None)
    await svc.attach_to(task.id, "project", proj_id, attached_by=None)
    attachments = await repo.list_attachments(task.id)
    assert len(attachments) == 1


async def test_add_comment_emits_added_and_mention_events():
    svc, _repo, bus = make_service()
    task = await svc.create_task(title="t")
    author = uuid4()
    mentioned = uuid4()
    bus.events.clear()
    await svc.add_comment(
        task.id,
        author_id=author,
        body="hey @grace please check this",
        resolve_mention=lambda name: mentioned if name == "grace" else None,
    )
    added = [e for e in bus.events if isinstance(e, TaskCommentAddedEvent)]
    mentions = [e for e in bus.events if isinstance(e, TaskCommentMentionEvent)]
    assert len(added) == 1
    assert len(mentions) == 1
    assert mentions[0].mentioned_user_id == mentioned


async def test_complete_with_incomplete_children_returns_warning_unless_forced():
    svc, _repo, _bus = make_service()
    parent = await svc.create_task(title="parent")
    await svc.create_task(title="child", parent_task_id=parent.id)
    result = await svc.complete_task(parent.id)
    assert result.warnings, "should warn about incomplete children"
    # parent stays not done
    refreshed = await svc._repo.get(parent.id)
    assert refreshed.status != STATUS_DONE

    forced = await svc.complete_task(parent.id, force=True)
    assert not forced.warnings or "incomplete_children" not in {w.code for w in forced.warnings}
    refreshed2 = await svc._repo.get(parent.id)
    assert refreshed2.status == STATUS_DONE


async def test_complete_recurring_spawns_next_occurrence():
    from datetime import datetime, timezone

    svc, repo, _bus = make_service()
    base = datetime(2026, 5, 16, 9, 0, tzinfo=timezone.utc)
    task = await svc.create_task(
        title="feed cells",
        recurrence_kind=RECURRENCE_DAILY,
        due_date=base,
    )
    result = await svc.complete_task(task.id)
    assert result.spawned is not None
    assert result.spawned.spawned_from_task_id == task.id
    assert result.spawned.status == STATUS_TODO
    assert result.spawned.due_date is not None
    assert result.spawned.due_date.day == 17


async def test_complete_with_rotation_advances_assignee():
    svc, _repo, _bus = make_service()
    a, b, c = uuid4(), uuid4(), uuid4()
    template = await svc.create_task(
        title="dishes",
        recurrence_kind=RECURRENCE_WEEKLY,
        rotation_user_ids=[a, b, c],
    )
    result = await svc.complete_task(template.id)
    spawned = result.spawned
    assert spawned is not None
    spawned_assignees = await svc._repo.list_assignees(spawned.id)
    assert [x.user_id for x in spawned_assignees] == [b]
    assert spawned.current_rotation_index == 1


async def test_set_parent_cycle_raises():
    svc, _repo, _bus = make_service()
    a = await svc.create_task(title="a")
    b = await svc.create_task(title="b", parent_task_id=a.id)
    with pytest.raises(CyclicParentError):
        await svc.update_task(a.id, parent_task_id=b.id)


# ---------------------------------------------------------------------------
# Validation errors in create_task
# ---------------------------------------------------------------------------

async def test_create_task_rejects_unknown_status():
    svc, _repo, _bus = make_service()
    with pytest.raises(InvalidStatusTransitionError):
        await svc.create_task(title="t", status="bogus")


async def test_create_task_rejects_priority_below_range():
    svc, _repo, _bus = make_service()
    with pytest.raises(ValueError):
        await svc.create_task(title="t", priority=0)


async def test_create_task_rejects_priority_above_range():
    svc, _repo, _bus = make_service()
    with pytest.raises(ValueError):
        await svc.create_task(title="t", priority=6)


# ---------------------------------------------------------------------------
# update_task error paths
# ---------------------------------------------------------------------------

async def test_update_task_rejects_unknown_field():
    svc, _repo, _bus = make_service()
    task = await svc.create_task(title="t")
    with pytest.raises(ValueError, match="unknown task field"):
        await svc.update_task(task.id, bogus_field=1)


# ---------------------------------------------------------------------------
# change_status error paths
# ---------------------------------------------------------------------------

async def test_change_status_raises_task_not_found():
    svc, _repo, _bus = make_service()
    with pytest.raises(TaskNotFoundError):
        await svc.change_status(uuid4(), STATUS_DONE)


async def test_change_status_rejects_unknown_status():
    svc, _repo, _bus = make_service()
    task = await svc.create_task(title="t")
    with pytest.raises(InvalidStatusTransitionError):
        await svc.change_status(task.id, "bogus")


async def test_change_status_noop_when_same_status():
    svc, _repo, bus = make_service()
    task = await svc.create_task(title="t")
    bus.events.clear()
    result = await svc.change_status(task.id, STATUS_TODO)
    assert result.status == STATUS_TODO
    # No status-changed event should have been emitted
    assert not any(isinstance(e, TaskStatusChangedEvent) for e in bus.events)


# ---------------------------------------------------------------------------
# TaskNotFoundError in remaining service methods
# ---------------------------------------------------------------------------

async def test_archive_task_raises_task_not_found():
    svc, _repo, _bus = make_service()
    with pytest.raises(TaskNotFoundError):
        await svc.archive_task(uuid4())


async def test_add_assignee_raises_task_not_found():
    svc, _repo, _bus = make_service()
    with pytest.raises(TaskNotFoundError):
        await svc.add_assignee(uuid4(), uuid4())


async def test_remove_assignee_raises_task_not_found():
    svc, _repo, _bus = make_service()
    with pytest.raises(TaskNotFoundError):
        await svc.remove_assignee(uuid4(), uuid4())


async def test_attach_to_raises_task_not_found():
    svc, _repo, _bus = make_service()
    with pytest.raises(TaskNotFoundError):
        await svc.attach_to(uuid4(), "project", uuid4())


async def test_add_comment_raises_task_not_found():
    svc, _repo, _bus = make_service()
    with pytest.raises(TaskNotFoundError):
        await svc.add_comment(uuid4(), author_id=uuid4(), body="hi")


async def test_complete_task_raises_task_not_found():
    svc, _repo, _bus = make_service()
    with pytest.raises(TaskNotFoundError):
        await svc.complete_task(uuid4())


# ---------------------------------------------------------------------------
# Recurrence: non-recurring and recurrence_until cap
# ---------------------------------------------------------------------------

async def test_complete_non_recurring_does_not_spawn():
    svc, _repo, _bus = make_service()
    task = await svc.create_task(title="one-off")
    result = await svc.complete_task(task.id)
    assert result.spawned is None


async def test_complete_with_recurrence_until_caps_spawn():
    from datetime import datetime, timedelta, timezone

    svc, _repo, _bus = make_service()
    base = datetime(2026, 5, 10, 9, 0, tzinfo=timezone.utc)
    # recurrence_until is in the past relative to next occurrence
    until = datetime(2026, 5, 11, 0, 0, tzinfo=timezone.utc)
    task = await svc.create_task(
        title="capped recurrence",
        recurrence_kind=RECURRENCE_WEEKLY,  # next_due = base + 7 days = May 17
        due_date=base,
        recurrence_until=until,
    )
    result = await svc.complete_task(task.id)
    assert result.spawned is None


# ---------------------------------------------------------------------------
# Recurrence: spawned task inherits assignees when no rotation
# ---------------------------------------------------------------------------

async def test_spawned_occurrence_inherits_assignees_when_no_rotation():
    from datetime import datetime, timezone

    svc, _repo, _bus = make_service()
    base = datetime(2026, 5, 16, 9, 0, tzinfo=timezone.utc)
    task = await svc.create_task(
        title="daily check",
        recurrence_kind=RECURRENCE_DAILY,
        due_date=base,
        rotation_user_ids=[],  # no rotation
    )
    u = uuid4()
    await svc.add_assignee(task.id, u)
    result = await svc.complete_task(task.id)
    assert result.spawned is not None
    spawned_assignees = await svc._repo.list_assignees(result.spawned.id)
    assert any(a.user_id == u for a in spawned_assignees)
