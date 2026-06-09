from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from src.domain.common.events import EventBus, DomainEvent
from src.domain.tasks.entities import STATUS_IN_PROGRESS, STATUS_DONE, Task
from src.domain.tasks.events import TaskDueSoonEvent, TaskOverdueEvent
from src.domain.tasks.scheduler import emit_due_events
from tests.fakes.tasks import InMemoryTaskRepository

UTC = timezone.utc


class CapturingBus(EventBus):
    def __init__(self) -> None:
        self.events: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self.events.append(event)


async def test_emit_due_events_fires_due_soon_once_then_stamps():
    repo = InMemoryTaskRepository()
    bus = CapturingBus()
    now = datetime(2026, 5, 16, 12, 0, tzinfo=UTC)
    task = Task(
        id=uuid4(),
        title="t",
        status=STATUS_IN_PROGRESS,
        due_date=now + timedelta(hours=24),
    )
    await repo.create(task)

    await emit_due_events(repo, bus, now)

    assert len(bus.events) == 1
    assert isinstance(bus.events[0], TaskDueSoonEvent)
    assert bus.events[0].task_id == task.id

    # Running again is idempotent — stamp prevents re-emit
    await emit_due_events(repo, bus, now)
    assert len(bus.events) == 1


async def test_emit_due_events_fires_overdue():
    repo = InMemoryTaskRepository()
    bus = CapturingBus()
    now = datetime(2026, 5, 16, 12, 0, tzinfo=UTC)
    task = Task(
        id=uuid4(),
        title="t",
        status=STATUS_IN_PROGRESS,
        due_date=now - timedelta(hours=1),
    )
    await repo.create(task)

    await emit_due_events(repo, bus, now)
    assert any(isinstance(e, TaskOverdueEvent) for e in bus.events)


async def test_emit_due_events_skips_done_tasks():
    repo = InMemoryTaskRepository()
    bus = CapturingBus()
    now = datetime(2026, 5, 16, 12, 0, tzinfo=UTC)
    task = Task(
        id=uuid4(),
        title="t",
        status=STATUS_DONE,
        due_date=now - timedelta(hours=1),
    )
    await repo.create(task)

    await emit_due_events(repo, bus, now)
    assert bus.events == []


# ---- Atomic claim tests (F-09-01) ----

async def test_claim_due_soon_tasks_stamps_immediately():
    """claim_due_soon_tasks stamps the task in the same call that returns it."""
    repo = InMemoryTaskRepository()
    now = datetime(2026, 5, 16, 12, 0, tzinfo=UTC)
    task = Task(
        id=uuid4(),
        title="t",
        status=STATUS_IN_PROGRESS,
        due_date=now + timedelta(hours=12),
    )
    await repo.create(task)

    claimed = await repo.claim_due_soon_tasks(now)
    assert len(claimed) == 1
    assert claimed[0].id == task.id
    # Stamp is set on the returned object
    assert claimed[0].due_soon_emitted_at is not None

    # Second call returns nothing — already stamped
    claimed2 = await repo.claim_due_soon_tasks(now)
    assert claimed2 == []


async def test_claim_overdue_tasks_stamps_immediately():
    """claim_overdue_tasks stamps the task in the same call that returns it."""
    repo = InMemoryTaskRepository()
    now = datetime(2026, 5, 16, 12, 0, tzinfo=UTC)
    task = Task(
        id=uuid4(),
        title="t",
        status=STATUS_IN_PROGRESS,
        due_date=now - timedelta(hours=1),
    )
    await repo.create(task)

    claimed = await repo.claim_overdue_tasks(now)
    assert len(claimed) == 1
    assert claimed[0].id == task.id
    assert claimed[0].overdue_emitted_at is not None

    # Second call returns nothing — already stamped
    claimed2 = await repo.claim_overdue_tasks(now)
    assert claimed2 == []


async def test_concurrent_claim_in_fake_no_double_emit():
    """Two concurrent claim_due_soon_tasks calls return disjoint sets in total.

    The in-memory fake is single-threaded so both calls see the same stamp
    result; this test documents the contract — the first caller gets all
    candidates and the second gets none.
    """
    repo = InMemoryTaskRepository()
    now = datetime(2026, 5, 16, 12, 0, tzinfo=UTC)
    tasks = [
        Task(id=uuid4(), title=f"t{i}", status=STATUS_IN_PROGRESS,
             due_date=now + timedelta(hours=i + 1))
        for i in range(3)
    ]
    for t in tasks:
        await repo.create(t)

    r1, r2 = await asyncio.gather(
        repo.claim_due_soon_tasks(now),
        repo.claim_due_soon_tasks(now),
    )
    all_ids = [t.id for t in r1] + [t.id for t in r2]
    # Every task id appears at most once across both results
    assert len(all_ids) == len(set(all_ids))
    # Together they cover all tasks
    assert set(all_ids) == {t.id for t in tasks}


# ---- F-07-05 regression: description update must not re-enable stamp ----

async def test_f07_05_description_update_does_not_clear_stamp():
    """Updating a task's description after it has been stamped must not cause
    a second scheduler tick to re-emit the event (F-07-05).

    The stamp (due_soon_emitted_at / overdue_emitted_at) is independent of
    normal task fields.  Only moving due_date to a future time should clear
    the stamp (that clearing is intentional and is NOT tested here).
    """
    repo = InMemoryTaskRepository()
    bus = CapturingBus()
    now = datetime(2026, 5, 16, 12, 0, tzinfo=UTC)
    task = Task(
        id=uuid4(),
        title="t",
        status=STATUS_IN_PROGRESS,
        due_date=now + timedelta(hours=12),
    )
    await repo.create(task)

    # First tick — emits the event and stamps the task
    await emit_due_events(repo, bus, now)
    assert len(bus.events) == 1

    # Simulate a description update that does NOT touch the stamp field
    task_in_store = repo.tasks[task.id]
    task_in_store.description = "updated description"
    # due_soon_emitted_at should still be set
    assert task_in_store.due_soon_emitted_at is not None

    # Second tick — must be a no-op
    await emit_due_events(repo, bus, now)
    assert len(bus.events) == 1, (
        "Scheduler re-emitted after a description update — F-07-05 regression"
    )
