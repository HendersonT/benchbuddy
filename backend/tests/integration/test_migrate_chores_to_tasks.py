from __future__ import annotations

import datetime as dt
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa

from scripts.migrate_chores_to_tasks import (
    _apply,
    _board_id,
    _chore_task_id,
    _completion_task_id,
    _load,
    MigrationReport,
)
from src.adapters.postgres.tables import (
    board_columns,
    boards,
    chore_completions,
    chores,
    task_assignees,
    tasks,
    users,
)

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Fixture data
# ---------------------------------------------------------------------------


async def _seed_users(engine) -> dict[str, UUID]:
    ids = {
        "ada": uuid4(),
        "grace": uuid4(),
        "alan": uuid4(),
    }
    rows = [
        (ids["ada"], "ada@example.com", "Ada Lovelace"),
        (ids["grace"], "grace@example.com", "Grace Hopper"),
        (ids["alan"], "alan@example.com", "Alan Turing"),
    ]
    async with engine.begin() as conn:
        for uid, email, name in rows:
            await conn.execute(
                sa.insert(users).values(
                    id=uid,
                    email=email,
                    name=name,
                    hashed_password="$2b$12$placeholder",
                    role="lab_member",
                )
            )
    return ids


async def _seed_chores(engine) -> dict[str, UUID]:
    weekly_id = uuid4()
    custom_id = uuid4()
    comp1 = uuid4()
    comp2 = uuid4()
    comp3 = uuid4()
    when = dt.datetime(2026, 5, 1, 12, 0, tzinfo=dt.timezone.utc)

    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(chores).values(
                id=weekly_id,
                name="Clean hood",
                description="Wipe with ethanol",
                category="cleaning",
                frequency="weekly",
                rotation=["Ada", "Grace"],
                current_assignee_index=1,
                is_active=True,
                last_completed_at=when,
                last_completed_by="grace",
            )
        )
        await conn.execute(
            sa.insert(chores).values(
                id=custom_id,
                name="Defrost freezer",
                description="",
                category="",
                frequency="custom",
                custom_interval_days=10,
                rotation=["Ghost"],
                current_assignee_index=0,
                is_active=False,
            )
        )
        # Completions for the weekly chore
        await conn.execute(
            sa.insert(chore_completions).values(
                id=comp1,
                chore_id=weekly_id,
                completed_by="Ada",
                completed_at=when,
                notes="done well",
            )
        )
        await conn.execute(
            sa.insert(chore_completions).values(
                id=comp2,
                chore_id=weekly_id,
                completed_by="Ada",
                completed_at=when,
                notes="",
            )
        )
        await conn.execute(
            sa.insert(chore_completions).values(
                id=comp3,
                chore_id=weekly_id,
                completed_by="Unknown Person",
                completed_at=when,
                notes="",
            )
        )
    return {
        "weekly": weekly_id,
        "custom": custom_id,
        "comp1": comp1,
        "comp2": comp2,
        "comp3": comp3,
    }


async def _run_apply(engine, *, dry_run: bool = False) -> MigrationReport:
    chore_rows, completion_rows, index = await _load(engine)
    report = MigrationReport(dry_run=dry_run)
    try:
        async with engine.begin() as conn:
            await _apply(
                conn, chore_rows, completion_rows, index, dry_run=dry_run, report=report
            )
    except Exception as exc:  # _DryRunRollback
        if exc.__class__.__name__ != "_DryRunRollback":
            raise
    return report


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


async def test_migration_maps_chores_completions_and_board(engine):
    user_ids = await _seed_users(engine)
    chore_ids = await _seed_chores(engine)

    report = await _run_apply(engine)
    assert report.chores_migrated == 2
    assert report.completions_migrated == 3

    async with engine.connect() as conn:
        # --- Template tasks ---
        weekly_task_id = _chore_task_id(chore_ids["weekly"])
        custom_task_id = _chore_task_id(chore_ids["custom"])

        weekly = (
            await conn.execute(sa.select(tasks).where(tasks.c.id == weekly_task_id))
        ).one()
        assert weekly.title == "Clean hood"
        assert weekly.recurrence_kind == "weekly"
        assert weekly.status == "todo"
        assert weekly.is_archived is False
        assert weekly.tags == ["chore", "cleaning"]
        assert weekly.rotation_user_ids == [
            str(user_ids["ada"]),
            str(user_ids["grace"]),
        ]
        assert weekly.current_rotation_index == 1
        assert weekly.spawned_from_task_id is None
        assert weekly.last_completed_by == "grace"

        custom = (
            await conn.execute(sa.select(tasks).where(tasks.c.id == custom_task_id))
        ).one()
        assert custom.recurrence_kind == "custom_days"
        assert custom.recurrence_interval_days == 10
        assert custom.is_archived is True
        assert custom.status == "backlog"
        assert custom.rotation_user_ids == []  # Ghost dropped

        # --- Unresolved rotation report ---
        assert ("Defrost freezer", "Ghost") in report.unresolved_rotation_names

        # --- Template assignee = Grace (index 1) for the weekly chore ---
        weekly_assignees = (
            await conn.execute(
                sa.select(task_assignees.c.user_id).where(
                    task_assignees.c.task_id == weekly_task_id
                )
            )
        ).scalars().all()
        assert list(weekly_assignees) == [user_ids["grace"]]

        # Custom chore (empty resolved rotation) → no assignee
        custom_assignees = (
            await conn.execute(
                sa.select(task_assignees.c.user_id).where(
                    task_assignees.c.task_id == custom_task_id
                )
            )
        ).scalars().all()
        assert list(custom_assignees) == []

        # --- History tasks ---
        for comp_key in ("comp1", "comp2", "comp3"):
            hist_id = _completion_task_id(chore_ids[comp_key])
            hist = (
                await conn.execute(sa.select(tasks).where(tasks.c.id == hist_id))
            ).one()
            assert hist.status == "done"
            assert hist.spawned_from_task_id == weekly_task_id
            assert hist.recurrence_kind == "none"
            assert hist.tags == ["chore", "cleaning"]

        # Two completions by Ada → Ada assignee
        for comp_key in ("comp1", "comp2"):
            hist_id = _completion_task_id(chore_ids[comp_key])
            a = (
                await conn.execute(
                    sa.select(task_assignees.c.user_id).where(
                        task_assignees.c.task_id == hist_id
                    )
                )
            ).scalars().all()
            assert list(a) == [user_ids["ada"]]

        # Unknown Person completion → no assignee, name in description
        unknown_id = _completion_task_id(chore_ids["comp3"])
        unknown = (
            await conn.execute(sa.select(tasks).where(tasks.c.id == unknown_id))
        ).one()
        assert "Unknown Person" in unknown.description
        unknown_assignees = (
            await conn.execute(
                sa.select(task_assignees.c.user_id).where(
                    task_assignees.c.task_id == unknown_id
                )
            )
        ).scalars().all()
        assert list(unknown_assignees) == []
        assert any(
            name == "Unknown Person"
            for _chore_name, name in report.unresolved_completion_names
        )

        # --- Board + 5 columns ---
        board = (
            await conn.execute(sa.select(boards).where(boards.c.slug == "lab-chores"))
        ).one()
        assert board.id == _board_id()
        assert board.name == "Lab Chores"
        assert board.owner_id is None

        cols = (
            await conn.execute(
                sa.select(board_columns).where(board_columns.c.board_id == board.id)
            )
        ).all()
        assert len(cols) == 5
        semantics = {c.semantic_status for c in cols}
        assert semantics == {"backlog", "todo", "in_progress", "blocked", "done"}


async def test_migration_is_idempotent(engine):
    await _seed_users(engine)
    await _seed_chores(engine)

    await _run_apply(engine)

    async def _counts(conn):
        return {
            "tasks": (await conn.execute(sa.select(sa.func.count()).select_from(tasks))).scalar(),
            "assignees": (await conn.execute(sa.select(sa.func.count()).select_from(task_assignees))).scalar(),
            "boards": (await conn.execute(sa.select(sa.func.count()).select_from(boards))).scalar(),
            "columns": (await conn.execute(sa.select(sa.func.count()).select_from(board_columns))).scalar(),
        }

    async with engine.connect() as conn:
        first = await _counts(conn)

    # Second run inserts nothing.
    report2 = await _run_apply(engine)
    assert report2.chores_migrated == 0
    assert report2.completions_migrated == 0
    assert report2.chores_skipped == 2
    assert report2.completions_skipped == 3

    async with engine.connect() as conn:
        second = await _counts(conn)

    assert first == second


async def test_dry_run_writes_zero_rows(engine):
    await _seed_users(engine)
    await _seed_chores(engine)

    report = await _run_apply(engine, dry_run=True)
    # Report is populated...
    assert report.chores_migrated == 2
    assert report.completions_migrated == 3
    assert report.dry_run is True

    # ...but nothing was committed.
    async with engine.connect() as conn:
        task_count = (
            await conn.execute(sa.select(sa.func.count()).select_from(tasks))
        ).scalar()
        board_count = (
            await conn.execute(sa.select(sa.func.count()).select_from(boards))
        ).scalar()
    assert task_count == 0
    assert board_count == 0
