from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    calendar_events as t_calendar_events,
    chores as t_chores,
    collections as t_collections,
    entity_links as t_entity_links,
    equipment as t_equipment,
    experiments as t_experiments,
    journal_entries as t_journal,
    lab_files as t_files,
    locations as t_locations,
    onboarding_checklists as t_checklists,
    order_requests as t_order_requests,
    parts as t_parts,
    plasmids as t_plasmids,
    primers as t_primers,
    projects as t_projects,
    protocols as t_protocols,
    purchase_orders as t_purchase_orders,
    references as t_references,
    suppliers as t_suppliers,
    tasks as t_tasks,
    users as t_users,
)
from src.domain.wiki.entities import Backlink, EntityLink, WikiSuggestion
from src.domain.wiki.ports import EntityLinkRepository, EntitySearchPort


@dataclass(frozen=True)
class _SearchSpec:
    type_name: str
    table: sa.Table
    name_col: str
    subtitle_col: str | None = None
    archived_col: str | None = "is_archived"


# Order matters when callers ask for typeahead — earlier entries take priority
# on ties so that the most "domain-y" types surface first.
SEARCH_SPECS: list[_SearchSpec] = [
    _SearchSpec("plasmid", t_plasmids, "name"),
    _SearchSpec("part", t_parts, "name", subtitle_col="ipn"),
    _SearchSpec("protocol", t_protocols, "name"),
    _SearchSpec("project", t_projects, "name"),
    _SearchSpec("experiment", t_experiments, "title", archived_col=None),
    _SearchSpec("journal", t_journal, "title"),
    _SearchSpec("person", t_users, "name", subtitle_col="email", archived_col=None),
    _SearchSpec("equipment", t_equipment, "name"),
    _SearchSpec("supplier", t_suppliers, "name"),
    _SearchSpec("primer", t_primers, "name", archived_col=None),
    _SearchSpec("location", t_locations, "name", archived_col=None),
    _SearchSpec("reference", t_references, "title"),
    _SearchSpec("file", t_files, "filename"),
    _SearchSpec("collection", t_collections, "name"),
    _SearchSpec("order", t_order_requests, "description", archived_col=None),
    _SearchSpec("purchase_order", t_purchase_orders, "reference"),
    _SearchSpec("chore", t_chores, "name", archived_col=None),
    _SearchSpec("checklist", t_checklists, "name", archived_col=None),
    _SearchSpec("calendar_event", t_calendar_events, "title", archived_col=None),
    _SearchSpec("task", t_tasks, "title"),
]


def _table_for_type(type_name: str) -> tuple[sa.Table, str] | None:
    for spec in SEARCH_SPECS:
        if spec.type_name == type_name:
            return spec.table, spec.name_col
    return None


class PostgresWikiSearch(EntitySearchPort):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def suggest(self, query: str, limit: int = 10) -> list[WikiSuggestion]:
        query = query.strip()
        if not query:
            return []
        like = f"%{query.lower()}%"
        prefix = f"{query.lower()}%"
        results: list[tuple[int, int, WikiSuggestion]] = []
        async with self._engine.connect() as conn:
            for spec in SEARCH_SPECS:
                name_col = spec.table.c[spec.name_col]
                cols = [spec.table.c.id, name_col]
                if spec.subtitle_col:
                    cols.append(spec.table.c[spec.subtitle_col])
                stmt = sa.select(*cols).where(sa.func.lower(name_col).like(like))
                if spec.archived_col and spec.archived_col in spec.table.c:
                    stmt = stmt.where(spec.table.c[spec.archived_col].is_(False))
                stmt = stmt.limit(limit)
                rows = (await conn.execute(stmt)).all()
                for row in rows:
                    name = row[1] or ""
                    sub = ""
                    if spec.subtitle_col and len(row) > 2 and row[2]:
                        sub = str(row[2])
                    rank_exact = 0 if name.lower() == query.lower() else 1
                    rank_prefix = 0 if name.lower().startswith(query.lower()) else 1
                    results.append(
                        (
                            rank_exact,
                            rank_prefix,
                            WikiSuggestion(
                                type=spec.type_name,
                                id=row[0],
                                name=name,
                                subtitle=sub,
                            ),
                        )
                    )
        # Sort: exact match first, then prefix, then by name length (shorter = better fit).
        results.sort(key=lambda r: (r[0], r[1], len(r[2].name)))
        # Deduplicate identical (type, id) — first occurrence wins, already sorted by rank.
        seen: set[tuple[str, UUID]] = set()
        out: list[WikiSuggestion] = []
        for _, _, hit in results:
            key = (hit.type, hit.id)
            if key in seen:
                continue
            seen.add(key)
            out.append(hit)
            if len(out) >= limit:
                break
        return out

    async def resolve_exact(self, text: str) -> WikiSuggestion | None:
        text = text.strip()
        if not text:
            return None
        async with self._engine.connect() as conn:
            for spec in SEARCH_SPECS:
                name_col = spec.table.c[spec.name_col]
                cols = [spec.table.c.id, name_col]
                if spec.subtitle_col:
                    cols.append(spec.table.c[spec.subtitle_col])
                stmt = sa.select(*cols).where(sa.func.lower(name_col) == text.lower())
                if spec.archived_col and spec.archived_col in spec.table.c:
                    stmt = stmt.where(spec.table.c[spec.archived_col].is_(False))
                stmt = stmt.limit(1)
                row = (await conn.execute(stmt)).first()
                if row:
                    sub = ""
                    if spec.subtitle_col and len(row) > 2 and row[2]:
                        sub = str(row[2])
                    return WikiSuggestion(
                        type=spec.type_name,
                        id=row[0],
                        name=row[1],
                        subtitle=sub,
                    )
        return None


class PostgresEntityLinkRepository(EntityLinkRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def replace_links_for_source(
        self, source_type: str, source_id: UUID, links: list[EntityLink]
    ) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(t_entity_links).where(
                    t_entity_links.c.source_type == source_type,
                    t_entity_links.c.source_id == source_id,
                )
            )
            if not links:
                return
            await conn.execute(
                sa.insert(t_entity_links),
                [
                    {
                        "id": link.id,
                        "source_type": link.source_type,
                        "source_id": link.source_id,
                        "target_type": link.target_type,
                        "target_id": link.target_id,
                        "target_text": link.target_text,
                    }
                    for link in links
                ],
            )

    async def list_outgoing(
        self, source_type: str, source_id: UUID
    ) -> list[EntityLink]:
        async with self._engine.connect() as conn:
            rows = (
                await conn.execute(
                    sa.select(t_entity_links).where(
                        t_entity_links.c.source_type == source_type,
                        t_entity_links.c.source_id == source_id,
                    )
                )
            ).all()
        return [
            EntityLink(
                id=row.id,
                source_type=row.source_type,
                source_id=row.source_id,
                target_type=row.target_type,
                target_id=row.target_id,
                target_text=row.target_text,
                created_at=row.created_at,
            )
            for row in rows
        ]

    async def list_backlinks(
        self, target_type: str, target_id: UUID
    ) -> list[Backlink]:
        async with self._engine.connect() as conn:
            link_rows = (
                await conn.execute(
                    sa.select(t_entity_links).where(
                        t_entity_links.c.target_type == target_type,
                        t_entity_links.c.target_id == target_id,
                    )
                )
            ).all()
            if not link_rows:
                return []
            # Group source ids by type and look up each type's display name.
            by_type: dict[str, list[UUID]] = {}
            for row in link_rows:
                by_type.setdefault(row.source_type, []).append(row.source_id)
            names: dict[tuple[str, UUID], str] = {}
            for stype, ids in by_type.items():
                lookup = _table_for_type(stype)
                if not lookup:
                    continue
                table, name_col = lookup
                rows = (
                    await conn.execute(
                        sa.select(table.c.id, table.c[name_col]).where(table.c.id.in_(ids))
                    )
                ).all()
                for r in rows:
                    names[(stype, r[0])] = r[1] or ""
        out: list[Backlink] = []
        for row in link_rows:
            name = names.get((row.source_type, row.source_id), "")
            if not name:
                # Source no longer resolvable — skip rather than emit a half-row.
                continue
            out.append(
                Backlink(
                    source_type=row.source_type,
                    source_id=row.source_id,
                    source_name=name,
                    target_text=row.target_text,
                )
            )
        return out
