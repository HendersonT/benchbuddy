from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import plasmids, primers
from src.domain.plasmids.entities import Plasmid, Primer
from src.domain.plasmids.ports import PlasmidRepository, PrimerRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PostgresPlasmidRepository(PlasmidRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_plasmid(row) -> Plasmid:
        return Plasmid(
            id=row.id,
            name=row.name,
            description=row.description or "",
            backbone=row.backbone or "",
            resistance=row.resistance or "",
            insert_description=row.insert_description or "",
            creator=row.creator or "",
            size_bp=row.size_bp,
            genbank_filename=row.genbank_filename,
            location_id=row.location_id,
            is_archived=row.is_archived,
            tags=row.tags or [],
            lab_id=getattr(row, "lab_id", None),
            status=getattr(row, "status", "unknown") or "unknown",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get(self, plasmid_id: UUID) -> Plasmid | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(plasmids).where(plasmids.c.id == plasmid_id)
            )
            row = result.first()
            return self._row_to_plasmid(row) if row else None

    async def get_by_name(self, name: str) -> Plasmid | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(plasmids).where(plasmids.c.name == name)
            )
            row = result.first()
            return self._row_to_plasmid(row) if row else None

    async def list(
        self,
        search: str | None = None,
        resistance: str | None = None,
        status: str | None = None,
        include_archived: bool = False,
        limit: int = 50,
        page: int = 1,
        sort_by: str = "lab_id",
        sort_dir: str = "asc",
        exclude_tag: str | None = None,
    ) -> tuple[list[Plasmid], int]:
        base = sa.select(plasmids)
        if not include_archived:
            base = base.where(plasmids.c.is_archived == False)  # noqa: E712
        if resistance:
            base = base.where(plasmids.c.resistance == resistance)
        if status:
            base = base.where(plasmids.c.status == status)
        if exclude_tag:
            base = base.where(
                sa.not_(
                    sa.cast(plasmids.c.tags, JSONB).op("@>")(sa.cast([exclude_tag], JSONB))
                )
            )
        if search:
            pattern = f"%{search}%"
            base = base.where(
                sa.or_(
                    plasmids.c.name.ilike(pattern),
                    plasmids.c.description.ilike(pattern),
                    plasmids.c.backbone.ilike(pattern),
                    plasmids.c.lab_id.ilike(pattern),
                )
            )

        # Count
        count_q = sa.select(sa.func.count()).select_from(base.subquery())

        # Sorting — natural numeric for lab_id
        allowed_sorts = {"lab_id", "name", "status", "size_bp", "created_at"}
        col_name = sort_by if sort_by in allowed_sorts else "lab_id"
        direction = sa.desc if sort_dir == "desc" else sa.asc

        if col_name == "lab_id":
            # Natural sort: extract numeric part for numeric ordering
            # lab_id is like "p1", "p10", "p100"
            numeric_part = sa.func.regexp_replace(
                sa.func.coalesce(plasmids.c.lab_id, ""), r"[^0-9]", "", "g"
            )
            order_clause = [
                direction(sa.case(
                    (numeric_part == "", sa.literal(999999)),
                    else_=sa.cast(numeric_part, sa.Integer),
                )),
                direction(plasmids.c.lab_id),
            ]
        else:
            col = getattr(plasmids.c, col_name, plasmids.c.name)
            order_clause = [direction(col)]

        offset = (max(page, 1) - 1) * limit
        query = base.order_by(*order_clause).limit(limit).offset(offset)

        async with self._engine.connect() as conn:
            total = (await conn.execute(count_q)).scalar() or 0
            result = await conn.execute(query)
            return [self._row_to_plasmid(r) for r in result.fetchall()], total

    async def create(self, plasmid: Plasmid) -> Plasmid:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(plasmids).values(
                    id=plasmid.id,
                    name=plasmid.name,
                    description=plasmid.description,
                    backbone=plasmid.backbone,
                    resistance=plasmid.resistance,
                    insert_description=plasmid.insert_description,
                    creator=plasmid.creator,
                    size_bp=plasmid.size_bp,
                    genbank_filename=plasmid.genbank_filename,
                    location_id=plasmid.location_id,
                    is_archived=plasmid.is_archived,
                    tags=plasmid.tags,
                    created_at=now,
                    updated_at=now,
                    created_by=plasmid.created_by,
                    updated_by=plasmid.updated_by,
                )
            )
        plasmid.created_at = now
        plasmid.updated_at = now
        return plasmid

    async def update(self, plasmid: Plasmid) -> Plasmid:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(plasmids)
                .where(plasmids.c.id == plasmid.id)
                .values(
                    name=plasmid.name,
                    description=plasmid.description,
                    backbone=plasmid.backbone,
                    resistance=plasmid.resistance,
                    insert_description=plasmid.insert_description,
                    creator=plasmid.creator,
                    size_bp=plasmid.size_bp,
                    genbank_filename=plasmid.genbank_filename,
                    location_id=plasmid.location_id,
                    is_archived=plasmid.is_archived,
                    tags=plasmid.tags,
                    updated_at=now,
                    updated_by=plasmid.updated_by,
                )
            )
        plasmid.updated_at = now
        return plasmid

    async def get_primers_for_plasmid(self, plasmid_id: UUID) -> list[Primer]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(primers).where(primers.c.plasmid_id == plasmid_id)
            )
            return [PostgresPrimerRepository._row_to_primer(r) for r in result.fetchall()]


class PostgresPrimerRepository(PrimerRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_primer(row) -> Primer:
        return Primer(
            id=row.id,
            name=row.name,
            sequence=row.sequence or "",
            description=row.description or "",
            melting_temp=row.melting_temp,
            plasmid_id=row.plasmid_id,
            direction=row.direction,
            purpose=row.purpose or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get_primer(self, primer_id: UUID) -> Primer | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(primers).where(primers.c.id == primer_id)
            )
            row = result.first()
            return self._row_to_primer(row) if row else None

    async def list_primers(
        self, search: str | None = None, plasmid_id: UUID | None = None, limit: int = 50,
    ) -> list[Primer]:
        query = sa.select(primers)
        if plasmid_id is not None:
            query = query.where(primers.c.plasmid_id == plasmid_id)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                sa.or_(
                    primers.c.name.ilike(pattern),
                    primers.c.sequence.ilike(pattern),
                    primers.c.description.ilike(pattern),
                )
            )
        query = query.order_by(primers.c.name).limit(limit)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_primer(r) for r in result.fetchall()]

    async def create_primer(self, primer: Primer) -> Primer:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(primers).values(
                    id=primer.id,
                    name=primer.name,
                    sequence=primer.sequence,
                    description=primer.description,
                    melting_temp=primer.melting_temp,
                    plasmid_id=primer.plasmid_id,
                    direction=primer.direction,
                    purpose=primer.purpose,
                    created_at=now,
                    updated_at=now,
                    created_by=primer.created_by,
                    updated_by=primer.updated_by,
                )
            )
        primer.created_at = now
        primer.updated_at = now
        return primer

    async def update_primer(self, primer: Primer) -> Primer:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(primers)
                .where(primers.c.id == primer.id)
                .values(
                    name=primer.name,
                    sequence=primer.sequence,
                    description=primer.description,
                    melting_temp=primer.melting_temp,
                    plasmid_id=primer.plasmid_id,
                    direction=primer.direction,
                    purpose=primer.purpose,
                    updated_at=now,
                    updated_by=primer.updated_by,
                )
            )
        primer.updated_at = now
        return primer
