from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    collections,
    reference_collection_links,
    references,
)
from src.domain.references.entities import Collection, Reference, ReferenceCollectionLink
from src.domain.references.ports import CollectionRepository, ReferenceRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PostgresReferenceRepository(ReferenceRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_reference(row) -> Reference:
        return Reference(
            id=row.id,
            title=row.title,
            authors=row.authors or "",
            year=row.year,
            journal=row.journal or "",
            doi=row.doi or "",
            pubmed_id=row.pubmed_id or "",
            abstract=row.abstract or "",
            reference_type=row.reference_type or "paper",
            url=row.url or "",
            notes=row.notes or "",
            tags=row.tags if row.tags else [],
            is_archived=row.is_archived,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get_reference(self, ref_id: UUID) -> Reference | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(references).where(
                    references.c.id == ref_id,
                    references.c.is_archived == sa.false(),
                )
            )
            row = result.first()
            return self._row_to_reference(row) if row else None

    async def list_references(
        self,
        search: str | None = None,
        reference_type: str | None = None,
        collection_id: UUID | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Reference], int]:
        query = sa.select(references).where(references.c.is_archived == sa.false())
        count_query = sa.select(sa.func.count()).select_from(references).where(
            references.c.is_archived == sa.false()
        )

        if search:
            pattern = f"%{search}%"
            search_filter = sa.or_(
                references.c.title.ilike(pattern),
                references.c.authors.ilike(pattern),
                references.c.doi.ilike(pattern),
                references.c.abstract.ilike(pattern),
            )
            query = query.where(search_filter)
            count_query = count_query.where(search_filter)

        if reference_type:
            query = query.where(references.c.reference_type == reference_type)
            count_query = count_query.where(references.c.reference_type == reference_type)

        if tag:
            tag_filter = references.c.tags.op("@>")(
                sa.cast([tag], JSONB)
            )
            query = query.where(tag_filter)
            count_query = count_query.where(tag_filter)

        if collection_id:
            subq = (
                sa.select(reference_collection_links.c.reference_id)
                .where(reference_collection_links.c.collection_id == collection_id)
            )
            query = query.where(references.c.id.in_(subq))
            count_query = count_query.where(references.c.id.in_(subq))

        query = query.order_by(references.c.created_at.desc()).limit(limit).offset(offset)

        async with self._engine.connect() as conn:
            total_result = await conn.execute(count_query)
            total = total_result.scalar() or 0

            result = await conn.execute(query)
            items = [self._row_to_reference(r) for r in result.fetchall()]

        return items, total

    async def create_reference(self, ref: Reference) -> Reference:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(references).values(
                    id=ref.id,
                    title=ref.title,
                    authors=ref.authors,
                    year=ref.year,
                    journal=ref.journal,
                    doi=ref.doi,
                    pubmed_id=ref.pubmed_id,
                    abstract=ref.abstract,
                    reference_type=ref.reference_type,
                    url=ref.url,
                    notes=ref.notes,
                    tags=ref.tags,
                    is_archived=ref.is_archived,
                    created_at=now,
                    updated_at=now,
                    created_by=ref.created_by,
                    updated_by=ref.updated_by,
                )
            )
        ref.created_at = now
        ref.updated_at = now
        return ref

    async def update_reference(self, ref: Reference) -> Reference:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(references)
                .where(references.c.id == ref.id)
                .values(
                    title=ref.title,
                    authors=ref.authors,
                    year=ref.year,
                    journal=ref.journal,
                    doi=ref.doi,
                    pubmed_id=ref.pubmed_id,
                    abstract=ref.abstract,
                    reference_type=ref.reference_type,
                    url=ref.url,
                    notes=ref.notes,
                    tags=ref.tags,
                    updated_at=now,
                    updated_by=ref.updated_by,
                )
            )
        ref.updated_at = now
        return ref

    async def delete_reference(self, ref_id: UUID) -> None:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(references)
                .where(references.c.id == ref_id)
                .values(is_archived=True, updated_at=now)
            )

    async def get_tags(self) -> list[str]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(references.c.tags).where(
                    references.c.is_archived == sa.false()
                )
            )
            all_tags: set[str] = set()
            for row in result.fetchall():
                if row.tags:
                    all_tags.update(row.tags)
            return sorted(all_tags)


class PostgresCollectionRepository(CollectionRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_collection(row) -> Collection:
        return Collection(
            id=row.id,
            name=row.name,
            description=row.description or "",
            is_archived=row.is_archived,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get_collection(self, col_id: UUID) -> Collection | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(collections).where(
                    collections.c.id == col_id,
                    collections.c.is_archived == sa.false(),
                )
            )
            row = result.first()
            return self._row_to_collection(row) if row else None

    async def list_collections(self, limit: int = 50) -> list[Collection]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(collections)
                .where(collections.c.is_archived == sa.false())
                .order_by(collections.c.name)
                .limit(limit)
            )
            return [self._row_to_collection(r) for r in result.fetchall()]

    async def create_collection(self, col: Collection) -> Collection:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(collections).values(
                    id=col.id,
                    name=col.name,
                    description=col.description,
                    is_archived=col.is_archived,
                    created_at=now,
                    updated_at=now,
                    created_by=col.created_by,
                    updated_by=col.updated_by,
                )
            )
        col.created_at = now
        col.updated_at = now
        return col

    async def update_collection(self, col: Collection) -> Collection:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(collections)
                .where(collections.c.id == col.id)
                .values(
                    name=col.name,
                    description=col.description,
                    updated_at=now,
                    updated_by=col.updated_by,
                )
            )
        col.updated_at = now
        return col

    async def delete_collection(self, col_id: UUID) -> None:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(collections)
                .where(collections.c.id == col_id)
                .values(is_archived=True, updated_at=now)
            )

    async def add_reference_to_collection(
        self, ref_id: UUID, col_id: UUID
    ) -> None:
        now = _utcnow()
        async with self._engine.begin() as conn:
            # Use INSERT ... ON CONFLICT DO NOTHING to be idempotent
            await conn.execute(
                sa.text(
                    "INSERT INTO reference_collection_links "
                    "(id, reference_id, collection_id, created_at, updated_at) "
                    "VALUES (:id, :ref_id, :col_id, :now, :now) "
                    "ON CONFLICT (reference_id, collection_id) DO NOTHING"
                ),
                {
                    "id": uuid4(),
                    "ref_id": ref_id,
                    "col_id": col_id,
                    "now": now,
                },
            )

    async def remove_reference_from_collection(
        self, ref_id: UUID, col_id: UUID
    ) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(reference_collection_links).where(
                    reference_collection_links.c.reference_id == ref_id,
                    reference_collection_links.c.collection_id == col_id,
                )
            )

    async def get_collection_references(self, col_id: UUID) -> list[Reference]:
        query = (
            sa.select(references)
            .join(
                reference_collection_links,
                references.c.id == reference_collection_links.c.reference_id,
            )
            .where(
                reference_collection_links.c.collection_id == col_id,
                references.c.is_archived == sa.false(),
            )
            .order_by(references.c.created_at.desc())
        )
        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [
                PostgresReferenceRepository._row_to_reference(r)
                for r in result.fetchall()
            ]
