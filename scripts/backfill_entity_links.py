"""Backfill entity_links rows from existing markdown content.

Walks every entity that holds markdown — journal entries, experiments
(notes), protocols (description + step descriptions/warnings), lab files
(description) — re-parses [[wiki-links]], and persists them into the
entity_links table.

Idempotent: each source row's links are replaced atomically.

Run from <install-dir>/backend with the host venv (same pattern as
seed_onboarding.py):

    cd <install-dir>/backend
    DATABASE_URL=postgresql+asyncpg://benchbuddy:<pwd>@<host>:5432/benchbuddy \\
        AGENT_API_KEY=<key> SECRET_KEY=<secret> \\
        .venv/bin/python ../scripts/backfill_entity_links.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.tables import (
    checklist_items,
    chores,
    collections,
    equipment,
    experiments,
    journal_entries,
    lab_files,
    locations,
    onboarding_checklists,
    order_requests,
    parts,
    plasmids,
    primers,
    projects,
    protocol_steps,
    protocol_versions,
    protocols,
    references,
    suppliers,
    tasks,
)
from src.adapters.postgres.wiki import (
    PostgresEntityLinkRepository,
    PostgresWikiSearch,
)
from src.config import settings
from src.domain.wiki.services import WikiService


async def _backfill_journal(svc: WikiService, engine) -> int:
    n = 0
    async with engine.connect() as conn:
        rows = (
            await conn.execute(sa.select(journal_entries.c.id, journal_entries.c.content))
        ).all()
    for row in rows:
        await svc.sync_links_from_markdown("journal", row.id, row.content or "")
        n += 1
    return n


async def _backfill_experiments(svc: WikiService, engine) -> int:
    n = 0
    async with engine.connect() as conn:
        rows = (
            await conn.execute(sa.select(experiments.c.id, experiments.c.notes))
        ).all()
    for row in rows:
        await svc.sync_links_from_markdown("experiment", row.id, row.notes or "")
        n += 1
    return n


async def _backfill_protocols(svc: WikiService, engine) -> int:
    """Aggregate protocol description + latest version's step descriptions/warnings."""
    n = 0
    async with engine.connect() as conn:
        proto_rows = (
            await conn.execute(
                sa.select(protocols.c.id, protocols.c.description, protocols.c.current_version)
            )
        ).all()
        # Map (protocol_id, version_number) -> version_id
        ver_rows = (
            await conn.execute(
                sa.select(
                    protocol_versions.c.id,
                    protocol_versions.c.protocol_id,
                    protocol_versions.c.version,
                )
            )
        ).all()
        latest_ver_id: dict[tuple, object] = {}
        for v in ver_rows:
            latest_ver_id[(v.protocol_id, v.version)] = v.id
        # Collect steps for each version_id
        step_rows = (
            await conn.execute(
                sa.select(
                    protocol_steps.c.protocol_version_id,
                    protocol_steps.c.description,
                    protocol_steps.c.warnings,
                )
            )
        ).all()
        steps_by_version: dict[object, list[tuple[str, str]]] = {}
        for s in step_rows:
            steps_by_version.setdefault(s.protocol_version_id, []).append(
                (s.description or "", s.warnings or "")
            )

    for p in proto_rows:
        ver_id = latest_ver_id.get((p.id, p.current_version))
        parts: list[str] = [p.description or ""]
        for desc, warn in steps_by_version.get(ver_id, []):
            if desc:
                parts.append(desc)
            if warn:
                parts.append(warn)
        markdown = "\n\n".join(p for p in parts if p)
        await svc.sync_links_from_markdown("protocol", p.id, markdown)
        n += 1
    return n


async def _backfill_files(svc: WikiService, engine) -> int:
    n = 0
    async with engine.connect() as conn:
        rows = (
            await conn.execute(sa.select(lab_files.c.id, lab_files.c.description))
        ).all()
    for row in rows:
        await svc.sync_links_from_markdown("file", row.id, row.description or "")
        n += 1
    return n


def _join(*parts: str | None) -> str:
    return "\n\n".join(p for p in parts if p)


async def _backfill_simple(
    svc: WikiService, engine, table, source_type: str, *cols: str
) -> int:
    """Sync wiki-links for a table where one or more text columns are the markdown source."""
    n = 0
    select_cols = [table.c.id] + [table.c[c] for c in cols]
    async with engine.connect() as conn:
        rows = (await conn.execute(sa.select(*select_cols))).all()
    for row in rows:
        markdown = _join(*[getattr(row, c) for c in cols])
        await svc.sync_links_from_markdown(source_type, row.id, markdown)
        n += 1
    return n


async def _backfill_checklists(svc: WikiService, engine) -> int:
    """Aggregate checklist description + each item's description."""
    n = 0
    async with engine.connect() as conn:
        cl_rows = (
            await conn.execute(
                sa.select(onboarding_checklists.c.id, onboarding_checklists.c.description)
            )
        ).all()
        item_rows = (
            await conn.execute(
                sa.select(
                    checklist_items.c.checklist_id,
                    checklist_items.c.description,
                )
            )
        ).all()
    items_by_checklist: dict = {}
    for r in item_rows:
        items_by_checklist.setdefault(r.checklist_id, []).append(r.description or "")
    for cl in cl_rows:
        parts_list = [cl.description or ""] + items_by_checklist.get(cl.id, [])
        markdown = "\n\n".join(p for p in parts_list if p)
        await svc.sync_links_from_markdown("checklist", cl.id, markdown)
        n += 1
    return n


async def main(engine=None) -> dict:
    """Re-derive entity_links for all markdown surfaces.

    Idempotent — running twice produces the same result.

    If *engine* is supplied (e.g. from the in-process self-heal worker) it is
    reused and *not* disposed on return.  When called as a standalone script
    (engine=None) a new engine is created and disposed on exit.

    Returns a summary dict mapping surface names to row counts processed.
    """
    owns_engine = engine is None
    if owns_engine:
        engine = create_async_engine(settings.database_url, echo=False)
    svc = WikiService(
        search=PostgresWikiSearch(engine),
        links=PostgresEntityLinkRepository(engine),
    )
    try:
        n_j = await _backfill_journal(svc, engine)
        n_e = await _backfill_experiments(svc, engine)
        n_p = await _backfill_protocols(svc, engine)
        n_f = await _backfill_files(svc, engine)
        n_pl = await _backfill_simple(
            svc, engine, plasmids, "plasmid", "description", "insert_description"
        )
        n_pr = await _backfill_simple(svc, engine, primers, "primer", "description")
        n_pa = await _backfill_simple(
            svc, engine, parts, "part", "description", "notes"
        )
        n_proj = await _backfill_simple(
            svc, engine, projects, "project", "description", "notes"
        )
        n_ref = await _backfill_simple(
            svc, engine, references, "reference", "abstract", "notes"
        )
        n_eq = await _backfill_simple(svc, engine, equipment, "equipment", "notes")
        n_sup = await _backfill_simple(
            svc, engine, suppliers, "supplier", "description"
        )
        n_loc = await _backfill_simple(
            svc, engine, locations, "location", "description"
        )
        n_ord = await _backfill_simple(
            svc, engine, order_requests, "order", "description", "justification"
        )
        n_col = await _backfill_simple(
            svc, engine, collections, "collection", "description"
        )
        n_ch = await _backfill_simple(svc, engine, chores, "chore", "description")
        n_cl = await _backfill_checklists(svc, engine)
        n_t = await _backfill_simple(svc, engine, tasks, "task", "description")

        total = (
            n_j + n_e + n_p + n_f + n_pl + n_pr + n_pa + n_proj + n_ref + n_eq
            + n_sup + n_loc + n_ord + n_col + n_ch + n_cl + n_t
        )
        return {
            "journal": n_j,
            "experiments": n_e,
            "protocols": n_p,
            "files": n_f,
            "plasmids": n_pl,
            "primers": n_pr,
            "parts": n_pa,
            "projects": n_proj,
            "references": n_ref,
            "equipment": n_eq,
            "suppliers": n_sup,
            "locations": n_loc,
            "orders": n_ord,
            "collections": n_col,
            "chores": n_ch,
            "checklists": n_cl,
            "tasks": n_t,
            "total": total,
        }
    finally:
        if owns_engine:
            await engine.dispose()


if __name__ == "__main__":
    summary = asyncio.run(main())
    for key, val in summary.items():
        if key != "total":
            print(f"{key:<20}{val}")
    print(f"{'total':<20}{summary['total']}")
