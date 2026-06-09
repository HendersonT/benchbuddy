#!/usr/bin/env python3
"""Migrate legacy Chores + ChoreCompletions into the Task system (Phase 5 Deploy 2).

This is a one-time cutover, NOT an ongoing sync. It is:

  * **Idempotent** — every row gets a deterministic ``uuid5`` id and every INSERT
    uses ``ON CONFLICT DO NOTHING`` (Postgres dialect). Re-running inserts nothing
    the second time and reports "0 created, N skipped".
  * **Single-transaction** — everything commits together or not at all.
  * **Dry-run-first** — ``--dry-run`` performs the full mapping, builds the report,
    and rolls the transaction back so nothing is written.

What it does:

  * Each ``chores`` row → a recurring template ``tasks`` row. Frequency maps to
    ``recurrence_kind`` (``custom`` → ``custom_days``); rotation name-strings resolve
    to ``users.id`` (unresolved names are DROPPED and REPORTED); the current rotation
    member becomes the template's single assignee.
  * Each ``chore_completions`` row → a historical ``done`` task linked back to its
    template via ``spawned_from_task_id``. A resolvable ``completed_by`` becomes an
    assignee; an unresolvable one is kept verbatim as a string on the history row and
    stashed in the description.
  * Seeds a shared "Lab Chores" board (``slug=lab-chores``) with five columns
    (``backlog → todo → in_progress → blocked → done``).

Name resolution precedence (all on normalized = lower+strip):
    1. exact match on ``users.name``
    2. exact match on the email local-part (``users.email`` before ``@``)
    3. first-name match (``users.name`` split on whitespace, take ``[0]``)
Ambiguous matches (>1 user) are treated as UNRESOLVED and reported. The legacy
seed rotations use first names ("Ada", "Grace") while ``users.name`` holds full
names ("Ada Lovelace"), so the first-name path is load-bearing.

**Idempotency caveat:** because INSERTs use ON CONFLICT DO NOTHING, if a chore is
edited in the Chore UI *after* the first migration run, a re-run will NOT update the
already-migrated task. This is intentional — the deprecation headers + frontend
redirects steer users to Tasks, so post-migration chore edits should not happen.

----------------------------------------------------------------------------------
PRODUCTION RUNBOOK (operator-gated — do NOT auto-run against prod):
  1. Session-start backup (code tarball + DB dump + git baseline).
  2. python scripts/migrate_chores_to_tasks.py --dry-run   # review unresolved names
  3. Fix unresolved rotation/completion names in `users` data (or accept the drop).
  4. Re-run --dry-run; confirm clean.
  5. python scripts/migrate_chores_to_tasks.py             # live write
  6. python scripts/backfill_entity_links.py               # index wiki-links
  7. Deploy FE bundle (new redirects); confirm new index-*.js hash.
  8. Smoke: /chores redirects; Lab Chores board shows every chore; complete a
     recurring chore-task → next occurrence spawns with rotated assignee.
----------------------------------------------------------------------------------

Usage:
    cd backend
    python scripts/migrate_chores_to_tasks.py [--dry-run] [--database-url URL]

Requires DATABASE_URL (async URL) if --database-url is not passed.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

# Ensure the backend package is importable when run from the backend/ dir.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.tables import (
    board_columns,
    boards,
    chore_completions,
    chores,
    task_assignees,
    tasks,
    users,
)

# ---------------------------------------------------------------------------
# Deterministic UUID namespaces (idempotency core — do NOT change these)
# ---------------------------------------------------------------------------

BB_CHORE_NS = uuid.UUID("a7f3c2e1-0000-5000-8000-c0dec0de0001")  # template tasks
BB_COMPLETION_NS = uuid.UUID("a7f3c2e1-0000-5000-8000-c0dec0de0002")  # history tasks
BB_BOARD_NS = uuid.UUID("a7f3c2e1-0000-5000-8000-c0dec0de0003")  # board + its columns

LAB_CHORES_SLUG = "lab-chores"

# Board columns, in display order (cancelled deliberately omitted — chores
# don't get cancelled).
BOARD_COLUMN_SPECS: list[tuple[str, str]] = [
    ("backlog", "Backlog"),
    ("todo", "To Do"),
    ("in_progress", "In Progress"),
    ("blocked", "Blocked"),
    ("done", "Done"),
]

# Frequency → recurrence_kind. Only `custom` is non-1:1.
_FREQUENCY_MAP = {
    "daily": "daily",
    "weekly": "weekly",
    "biweekly": "biweekly",
    "monthly": "monthly",
    "custom": "custom_days",
}


# ---------------------------------------------------------------------------
# Pure mapping helpers (no DB, no I/O) — unit-tested
# ---------------------------------------------------------------------------


def _chore_task_id(chore_id: Any) -> uuid.UUID:
    return uuid.uuid5(BB_CHORE_NS, str(chore_id))


def _completion_task_id(completion_id: Any) -> uuid.UUID:
    return uuid.uuid5(BB_COMPLETION_NS, str(completion_id))


def _board_id() -> uuid.UUID:
    return uuid.uuid5(BB_BOARD_NS, LAB_CHORES_SLUG)


def _column_id(semantic: str) -> uuid.UUID:
    return uuid.uuid5(BB_BOARD_NS, f"{LAB_CHORES_SLUG}:{semantic}")


def _map_frequency(frequency: str | None) -> str:
    """Map a chore frequency string to a task recurrence_kind.

    ``custom`` → ``custom_days``; empty/unknown → ``none``.
    """
    if not frequency:
        return "none"
    return _FREQUENCY_MAP.get(frequency.strip().lower(), "none")


def _normalize_name(s: str | None) -> str:
    return (s or "").strip().lower()


def _chore_tags(category: str | None) -> list[str]:
    tags = ["chore"]
    if category and category.strip():
        tags.append(category.strip())
    return tags


def _resolve_one(name: str | None, index: dict[str, uuid.UUID | None]) -> uuid.UUID | None:
    """Resolve a single name string to a user UUID via the prebuilt index.

    ``index`` maps a normalized lookup key → user UUID, or → ``None`` for keys
    that are ambiguous (matched >1 user). A ``None`` value means "do not resolve".
    """
    key = _normalize_name(name)
    if not key:
        return None
    return index.get(key)  # missing key → None; ambiguous key → None (stored as None)


def _resolve_rotation(
    rotation: list[str],
    current_assignee_index: int,
    index: dict[str, uuid.UUID | None],
) -> tuple[list[uuid.UUID], list[str], int, bool]:
    """Resolve a rotation list of name-strings to user UUIDs.

    Returns ``(resolved_uuids, unresolved_names, new_index, was_reset)``.

    Unresolved/ambiguous names are dropped and collected in ``unresolved_names``.
    If the original ``current_assignee_index`` points past the end of the
    (possibly shortened) resolved list, the index is reset to 0 and
    ``was_reset`` is True.
    """
    resolved: list[uuid.UUID] = []
    unresolved: list[str] = []
    for name in rotation or []:
        uid = _resolve_one(name, index)
        if uid is None:
            unresolved.append(name)
        else:
            resolved.append(uid)

    new_index = current_assignee_index
    was_reset = False
    if new_index >= len(resolved):
        if new_index != 0:
            was_reset = True
        new_index = 0
    return resolved, unresolved, new_index, was_reset


def _map_chore_to_task(
    chore: Any,
    resolved_rotation: list[uuid.UUID],
    rotation_index: int,
) -> tuple[dict[str, Any], uuid.UUID | None]:
    """Build the template task row values + the current assignee (if resolvable).

    ``spawned_from_task_id`` is NULL on the template.
    """
    is_active = bool(chore.is_active)
    values: dict[str, Any] = {
        "id": _chore_task_id(chore.id),
        "title": chore.name or "",
        "description": chore.description or "",
        "status": "todo" if is_active else "backlog",
        "priority": 3,
        "tags": _chore_tags(chore.category),
        "recurrence_kind": _map_frequency(chore.frequency),
        "recurrence_interval_days": chore.custom_interval_days,
        "rotation_user_ids": [str(u) for u in resolved_rotation],
        "current_rotation_index": rotation_index,
        "last_completed_at": chore.last_completed_at,
        "last_completed_by": chore.last_completed_by,
        "spawned_from_task_id": None,
        "is_archived": not is_active,
        "sort_order": 0,
    }

    assignee: uuid.UUID | None = None
    if resolved_rotation and 0 <= rotation_index < len(resolved_rotation):
        assignee = resolved_rotation[rotation_index]
    return values, assignee


def _map_completion_to_task(
    completion: Any,
    chore: Any,
    index: dict[str, uuid.UUID | None],
) -> tuple[dict[str, Any], uuid.UUID | None]:
    """Build a historical ``done`` task row for a chore completion.

    Links back to its template via ``spawned_from_task_id``. A resolvable
    ``completed_by`` becomes the returned assignee; otherwise the name is kept
    on the row (``last_completed_by``) and stashed in the description.
    """
    completed_by = completion.completed_by or ""
    assignee = _resolve_one(completed_by, index)

    desc_parts: list[str] = []
    if completion.notes:
        desc_parts.append(str(completion.notes))
    if assignee is None and completed_by:
        desc_parts.append(f"Completed by (unresolved): {completed_by}")
    description = "\n".join(desc_parts)

    values: dict[str, Any] = {
        "id": _completion_task_id(completion.id),
        "title": chore.name or "",
        "description": description,
        "status": "done",
        "priority": 3,
        "tags": _chore_tags(chore.category),
        "recurrence_kind": "none",
        "completed_at": completion.completed_at,
        "last_completed_at": completion.completed_at,
        "last_completed_by": completed_by or None,
        "spawned_from_task_id": _chore_task_id(chore.id),
        "is_archived": False,
        "sort_order": 0,
    }
    return values, assignee


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


@dataclass
class MigrationReport:
    chores_migrated: int = 0
    chores_skipped: int = 0
    completions_migrated: int = 0
    completions_skipped: int = 0
    unresolved_rotation_names: list[tuple[str, str]] = field(default_factory=list)
    unresolved_completion_names: list[tuple[str, str]] = field(default_factory=list)
    rotation_index_resets: list[str] = field(default_factory=list)
    board_created: bool = False
    columns_created: int = 0
    dry_run: bool = False

    def render(self) -> str:
        lines: list[str] = []
        mode = "DRY RUN (no rows written)" if self.dry_run else "LIVE"
        lines.append(f"=== Chore → Task migration report [{mode}] ===")
        lines.append(f"Chores migrated:      {self.chores_migrated}")
        lines.append(f"Chores skipped:       {self.chores_skipped} (already migrated)")
        lines.append(f"Completions migrated: {self.completions_migrated}")
        lines.append(f"Completions skipped:  {self.completions_skipped} (already migrated)")
        lines.append(f"Board created:        {self.board_created}")
        lines.append(f"Columns created:      {self.columns_created}")

        if self.unresolved_rotation_names:
            lines.append("\nUnresolved rotation names (DROPPED from rotation):")
            for chore_name, name in self.unresolved_rotation_names:
                lines.append(f"  - chore '{chore_name}': '{name}'")
        if self.rotation_index_resets:
            lines.append("\nRotation index reset to 0 (rotation shrank):")
            for chore_name in self.rotation_index_resets:
                lines.append(f"  - chore '{chore_name}'")
        if self.unresolved_completion_names:
            lines.append("\nUnresolved completion names (kept as text on history row):")
            for chore_name, name in self.unresolved_completion_names:
                lines.append(f"  - chore '{chore_name}': '{name}'")

        lines.append(
            "\nNote: chores already migrated are NOT re-synced — edits made in the "
            "Chore UI after migration will not propagate (ON CONFLICT DO NOTHING)."
        )
        lines.append(
            "Next: run `python scripts/backfill_entity_links.py` to index "
            "wiki-links in migrated chore descriptions."
        )
        return "\n".join(lines)


class _DryRunRollback(Exception):
    """Raised to roll back the transaction in --dry-run mode."""


# ---------------------------------------------------------------------------
# DB layer
# ---------------------------------------------------------------------------


def _build_user_index(user_rows: list[Any]) -> dict[str, uuid.UUID | None]:
    """Build a name → user-UUID resolution index.

    Keys are normalized (lower+strip). Ambiguous keys (claimed by >1 distinct
    user) map to ``None`` so they resolve to nothing and get reported. Exact
    ``users.name`` matches win over email-local-part, which win over first-name.
    """
    # Collect candidate (key, uid) pairs per precedence tier, then layer them so
    # higher tiers are not clobbered by lower tiers, and detect ambiguity.
    def _layer(target: dict[str, set[uuid.UUID]], key: str, uid: uuid.UUID) -> None:
        if not key:
            return
        target.setdefault(key, set()).add(uid)

    name_tier: dict[str, set[uuid.UUID]] = {}
    email_tier: dict[str, set[uuid.UUID]] = {}
    first_tier: dict[str, set[uuid.UUID]] = {}

    for row in user_rows:
        uid = row.id
        full_name = _normalize_name(row.name)
        _layer(name_tier, full_name, uid)

        email = row.email or ""
        local = _normalize_name(email.split("@", 1)[0]) if "@" in email else ""
        _layer(email_tier, local, uid)

        first = full_name.split()[0] if full_name.split() else ""
        _layer(first_tier, first, uid)

    index: dict[str, uuid.UUID | None] = {}
    # Apply in reverse precedence so the highest tier overwrites last.
    for tier in (first_tier, email_tier, name_tier):
        for key, uids in tier.items():
            if len(uids) == 1:
                index[key] = next(iter(uids))
            else:
                index[key] = None  # ambiguous → unresolved
    return index


async def _load(
    engine,
) -> tuple[list[Any], list[Any], dict[str, uuid.UUID | None]]:
    """Load chores, completions, and build the user resolution index."""
    async with engine.connect() as conn:
        chore_rows = list((await conn.execute(sa.select(chores))).all())
        completion_rows = list((await conn.execute(sa.select(chore_completions))).all())
        user_rows = list(
            (await conn.execute(sa.select(users.c.id, users.c.name, users.c.email))).all()
        )
    index = _build_user_index(user_rows)
    return chore_rows, completion_rows, index


async def _seed_board(conn, report: MigrationReport, *, now: datetime) -> None:
    """Seed the shared 'Lab Chores' board + five columns inside the txn."""
    board_pk = _board_id()
    existing = (
        await conn.execute(
            sa.select(boards.c.id).where(boards.c.slug == LAB_CHORES_SLUG)
        )
    ).first()

    if existing is None:
        await conn.execute(
            pg_insert(boards)
            .values(
                id=board_pk,
                name="Lab Chores",
                slug=LAB_CHORES_SLUG,
                description="Recurring lab chores migrated from the legacy Chore system.",
                owner_id=None,
                filter_json={"tags_any": ["chore"]},
                is_archived=False,
                created_by="system",
                updated_by="system",
                created_at=now,
                updated_at=now,
            )
            .on_conflict_do_nothing()
        )
        report.board_created = True

    for sort_order, (semantic, label) in enumerate(BOARD_COLUMN_SPECS):
        result = await conn.execute(
            pg_insert(board_columns)
            .values(
                id=_column_id(semantic),
                board_id=board_pk,
                name=label,
                semantic_status=semantic,
                sort_order=sort_order,
                wip_limit=None,
                created_by="system",
                updated_by="system",
                created_at=now,
                updated_at=now,
            )
            .on_conflict_do_nothing(constraint="uq_board_columns_semantic")
        )
        report.columns_created += result.rowcount or 0


async def _insert_task(conn, values: dict[str, Any], *, now: datetime) -> int:
    """Insert a task row (ON CONFLICT DO NOTHING). Returns rows inserted (0/1)."""
    row = dict(values)
    row.setdefault("created_by", "system")
    row.setdefault("updated_by", "system")
    row.setdefault("created_at", now)
    row.setdefault("updated_at", now)
    result = await conn.execute(
        pg_insert(tasks).values(**row).on_conflict_do_nothing()
    )
    return result.rowcount or 0


async def _insert_assignee(
    conn, task_id: uuid.UUID, user_id: uuid.UUID, *, now: datetime
) -> None:
    await conn.execute(
        pg_insert(task_assignees)
        .values(
            task_id=task_id,
            user_id=user_id,
            assigned_at=now,
            assigned_by=None,
        )
        .on_conflict_do_nothing()
    )


async def _apply(
    conn,
    chore_rows: list[Any],
    completion_rows: list[Any],
    index: dict[str, uuid.UUID | None],
    *,
    dry_run: bool,
    report: MigrationReport,
) -> MigrationReport:
    """Map + write everything inside the caller's transaction.

    The caller passes in ``report`` so its counts survive even when this
    function raises ``_DryRunRollback`` (mutated in place). In --dry-run mode
    this raises ``_DryRunRollback`` at the end so the caller's ``engine.begin()``
    block rolls back without committing.
    """
    report.dry_run = dry_run
    now = datetime.now(timezone.utc)

    # Index completions by chore for spawned_from linkage + tags.
    chore_by_id = {c.id: c for c in chore_rows}

    for chore in chore_rows:
        resolved, unresolved, new_index, was_reset = _resolve_rotation(
            list(chore.rotation or []), chore.current_assignee_index or 0, index
        )
        for name in unresolved:
            report.unresolved_rotation_names.append((chore.name or "", name))
        if was_reset:
            report.rotation_index_resets.append(chore.name or "")

        values, assignee = _map_chore_to_task(chore, resolved, new_index)
        inserted = await _insert_task(conn, values, now=now)
        if inserted:
            report.chores_migrated += 1
            if assignee is not None:
                await _insert_assignee(conn, values["id"], assignee, now=now)
        else:
            report.chores_skipped += 1

    for completion in completion_rows:
        chore = chore_by_id.get(completion.chore_id)
        if chore is None:
            # Orphan completion (chore deleted) — skip; nothing to link to.
            report.completions_skipped += 1
            continue
        values, assignee = _map_completion_to_task(completion, chore, index)
        if assignee is None and completion.completed_by:
            report.unresolved_completion_names.append(
                (chore.name or "", completion.completed_by)
            )
        inserted = await _insert_task(conn, values, now=now)
        if inserted:
            report.completions_migrated += 1
            if assignee is not None:
                await _insert_assignee(conn, values["id"], assignee, now=now)
        else:
            report.completions_skipped += 1

    await _seed_board(conn, report, now=now)

    if dry_run:
        raise _DryRunRollback()
    return report


async def run_migration(database_url: str, *, dry_run: bool) -> MigrationReport:
    """Top-level entrypoint: load, apply in one transaction, return the report."""
    engine = create_async_engine(database_url, echo=False)
    try:
        chore_rows, completion_rows, index = await _load(engine)

        # The report is mutated in place by _apply, so its counts survive the
        # _DryRunRollback that rolls the transaction back in dry-run mode.
        report = MigrationReport(dry_run=dry_run)
        try:
            async with engine.begin() as conn:
                await _apply(
                    conn,
                    chore_rows,
                    completion_rows,
                    index,
                    dry_run=dry_run,
                    report=report,
                )
        except _DryRunRollback:
            pass  # intentional: transaction rolled back, report already populated
        return report
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


async def _main(args: argparse.Namespace) -> None:
    database_url = args.database_url or os.environ.get("DATABASE_URL", "")
    if not database_url:
        print("ERROR: DATABASE_URL not set (pass --database-url or set the env var)")
        sys.exit(1)

    report = await run_migration(database_url, dry_run=args.dry_run)
    print(report.render())


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate Chores → Tasks (Phase 5 Deploy 2)")
    parser.add_argument(
        "--database-url",
        default=None,
        help="Async DB URL (defaults to $DATABASE_URL)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Map + report without writing any rows.",
    )
    asyncio.run(_main(parser.parse_args()))


if __name__ == "__main__":
    main()
