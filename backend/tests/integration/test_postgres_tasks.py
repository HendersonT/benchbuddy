from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.adapters.postgres.tasks import PostgresTaskRepository
from src.domain.tasks.entities import (
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    STATUS_TODO,
    Task,
    TaskAssignee,
    TaskAttachment,
    TaskComment,
)

UTC = timezone.utc


async def test_create_and_get_task(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    task = Task(
        id=uuid4(),
        title="t",
        description="d",
        status=STATUS_TODO,
        priority=3,
        due_date=now + timedelta(days=1),
        tags=["a"],
        created_at=now,
        updated_at=now,
        created_by="ada",
        updated_by="ada",
    )
    created = await repo.create(task)
    got = await repo.get(created.id)
    assert got is not None
    assert got.title == "t"
    assert got.tags == ["a"]
    assert got.due_date.replace(tzinfo=UTC) == task.due_date


async def test_update_task(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    task = await repo.create(Task(id=uuid4(), title="t", created_at=now, updated_at=now))
    task.title = "renamed"
    await repo.update(task)
    again = await repo.get(task.id)
    assert again.title == "renamed"


async def test_descendants_via_cte(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    root = await repo.create(Task(id=uuid4(), title="root", created_at=now, updated_at=now))
    child = await repo.create(
        Task(id=uuid4(), title="child", parent_task_id=root.id,
             created_at=now, updated_at=now)
    )
    grand = await repo.create(
        Task(id=uuid4(), title="grand", parent_task_id=child.id,
             created_at=now, updated_at=now)
    )
    descs = await repo.descendants(root.id)
    ids = {t.id for t in descs}
    assert child.id in ids and grand.id in ids


async def test_has_incomplete_children(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    parent = await repo.create(Task(id=uuid4(), title="p", created_at=now, updated_at=now))
    await repo.create(
        Task(id=uuid4(), title="c", parent_task_id=parent.id,
             status=STATUS_IN_PROGRESS, created_at=now, updated_at=now)
    )
    assert await repo.has_incomplete_children(parent.id) is True


async def test_add_and_list_assignees(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    task = await repo.create(Task(id=uuid4(), title="t", created_at=now, updated_at=now))
    await repo.add_assignee(TaskAssignee(task_id=task.id, user_id=sample_user["id"]))
    # Idempotent
    await repo.add_assignee(TaskAssignee(task_id=task.id, user_id=sample_user["id"]))
    rows = await repo.list_assignees(task.id)
    assert len(rows) == 1
    assert rows[0].user_id == sample_user["id"]


async def test_attach_and_list_tasks_attached_to(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    task = await repo.create(Task(id=uuid4(), title="t", created_at=now, updated_at=now))
    project_id = uuid4()
    await repo.add_attachment(
        TaskAttachment(task_id=task.id, entity_type="project", entity_id=project_id)
    )
    found = await repo.list_tasks_attached_to("project", project_id)
    assert [t.id for t in found] == [task.id]


async def test_list_filter_by_status_and_search(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    a = await repo.create(
        Task(id=uuid4(), title="reorder PEI", status=STATUS_TODO,
             created_at=now, updated_at=now)
    )
    b = await repo.create(
        Task(id=uuid4(), title="run gel", status=STATUS_IN_PROGRESS,
             created_at=now, updated_at=now)
    )
    rows, _cursor = await repo.list_all(status=[STATUS_IN_PROGRESS])
    assert [t.id for t in rows] == [b.id]
    rows, _cursor = await repo.list_all(search="PEI")
    assert any(t.id == a.id for t in rows)


async def test_due_soon_candidates_and_stamp(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    task = await repo.create(
        Task(
            id=uuid4(),
            title="t",
            status=STATUS_TODO,
            due_date=now + timedelta(hours=24),
            created_at=now,
            updated_at=now,
        )
    )
    cands = await repo.find_due_soon_candidates(now)
    assert task.id in {t.id for t in cands}
    await repo.stamp_due_soon_emitted(task.id, now)
    cands2 = await repo.find_due_soon_candidates(now)
    assert task.id not in {t.id for t in cands2}


async def test_overdue_candidates_and_stamp(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    task = await repo.create(
        Task(
            id=uuid4(),
            title="t",
            status=STATUS_TODO,
            due_date=now - timedelta(hours=1),
            created_at=now,
            updated_at=now,
        )
    )
    cands = await repo.find_overdue_candidates(now)
    assert task.id in {t.id for t in cands}
    await repo.stamp_overdue_emitted(task.id, now)
    cands2 = await repo.find_overdue_candidates(now)
    assert task.id not in {t.id for t in cands2}


async def test_scheduler_idempotent_across_runs(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    from src.domain.tasks.scheduler import emit_due_events
    from src.domain.common.events import EventBus, DomainEvent

    class Bus(EventBus):
        events: list = []

        async def publish(self, e: DomainEvent) -> None:
            self.events.append(e)

    bus = Bus()

    now = datetime.now(UTC)
    await repo.create(
        Task(
            id=uuid4(),
            title="t",
            status=STATUS_IN_PROGRESS,
            due_date=now + timedelta(hours=24),
            created_at=now,
            updated_at=now,
        )
    )
    await emit_due_events(repo, bus, now)
    first = len(bus.events)
    # Simulate a second scheduler tick (e.g. after a restart) — should be a no-op
    await emit_due_events(repo, bus, now)
    assert len(bus.events) == first


async def test_claim_due_soon_tasks_atomic(engine, sample_user):
    """claim_due_soon_tasks stamps tasks and returns them in one shot."""
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    task = await repo.create(
        Task(
            id=uuid4(),
            title="t",
            status=STATUS_IN_PROGRESS,
            due_date=now + timedelta(hours=12),
            created_at=now,
            updated_at=now,
        )
    )

    claimed = await repo.claim_due_soon_tasks(now)
    assert task.id in {t.id for t in claimed}

    # Stamp is already set — a second call returns nothing
    claimed2 = await repo.claim_due_soon_tasks(now)
    assert task.id not in {t.id for t in claimed2}


async def test_claim_overdue_tasks_atomic(engine, sample_user):
    """claim_overdue_tasks stamps tasks and returns them in one shot."""
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    task = await repo.create(
        Task(
            id=uuid4(),
            title="t",
            status=STATUS_IN_PROGRESS,
            due_date=now - timedelta(hours=2),
            created_at=now,
            updated_at=now,
        )
    )

    claimed = await repo.claim_overdue_tasks(now)
    assert task.id in {t.id for t in claimed}

    claimed2 = await repo.claim_overdue_tasks(now)
    assert task.id not in {t.id for t in claimed2}


async def test_claim_due_soon_tasks_concurrent_no_double_emit(engine, sample_user):
    """Two concurrent claim_due_soon_tasks calls return each task exactly once.

    FOR UPDATE SKIP LOCKED ensures the second caller skips any rows already
    locked by the first transaction — the union of both results must cover all
    tasks exactly once.
    """
    import asyncio

    repo1 = PostgresTaskRepository(engine)
    repo2 = PostgresTaskRepository(engine)
    now = datetime.now(UTC)

    tasks = []
    for i in range(4):
        t = await repo1.create(
            Task(
                id=uuid4(),
                title=f"concurrent-{i}",
                status=STATUS_IN_PROGRESS,
                due_date=now + timedelta(hours=i + 1),
                created_at=now,
                updated_at=now,
            )
        )
        tasks.append(t)

    r1, r2 = await asyncio.gather(
        repo1.claim_due_soon_tasks(now),
        repo2.claim_due_soon_tasks(now),
    )

    all_ids = [t.id for t in r1] + [t.id for t in r2]
    target_ids = {t.id for t in tasks}

    # No task appears in both result sets (no double-emit)
    assert len(all_ids) == len(set(all_ids)), "duplicate task IDs — double-emit occurred"
    # Together they cover every created task
    assert target_ids.issubset(set(all_ids)), "some tasks were not claimed by either caller"


async def test_f07_05_description_update_does_not_clear_stamp_integration(engine, sample_user):
    """F-07-05 regression: updating task description via repo.update must not
    clear due_soon_emitted_at.  The stamp is independent of task content fields.
    """
    from src.domain.tasks.scheduler import emit_due_events
    from src.domain.common.events import EventBus, DomainEvent

    class Bus(EventBus):
        events: list = []

        async def publish(self, e: DomainEvent) -> None:
            self.events.append(e)

    bus = Bus()
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)

    task = await repo.create(
        Task(
            id=uuid4(),
            title="t",
            status=STATUS_IN_PROGRESS,
            due_date=now + timedelta(hours=12),
            created_at=now,
            updated_at=now,
        )
    )

    # First tick stamps and emits
    await emit_due_events(repo, bus, now)
    first_count = len(bus.events)
    assert first_count == 1

    # Update description — must NOT touch due_soon_emitted_at
    task_fresh = await repo.get(task.id)
    task_fresh.description = "updated"
    await repo.update(task_fresh)

    # Verify stamp is still set after description update
    task_after = await repo.get(task.id)
    assert task_after.due_soon_emitted_at is not None, (
        "description update cleared due_soon_emitted_at — F-07-05 regression"
    )

    # Second tick must be a no-op
    await emit_due_events(repo, bus, now)
    assert len(bus.events) == first_count, (
        "scheduler re-emitted after description update — F-07-05 regression"
    )


async def test_comments_crud(engine, sample_user):
    repo = PostgresTaskRepository(engine)
    now = datetime.now(UTC)
    task = await repo.create(Task(id=uuid4(), title="t", created_at=now, updated_at=now))
    c = await repo.add_comment(
        TaskComment(
            id=uuid4(),
            task_id=task.id,
            author_id=sample_user["id"],
            body="hello",
            created_at=now,
            updated_at=now,
        )
    )
    got = await repo.get_comment(c.id)
    assert got.body == "hello"
    rows, _ = await repo.list_comments(task.id)
    assert len(rows) == 1
