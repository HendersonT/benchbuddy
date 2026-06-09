from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    protocol_steps,
    protocol_versions,
    protocols,
)
from src.domain.protocols.entities import Protocol, ProtocolStep, ProtocolVersion
from src.domain.protocols.ports import ProtocolRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _encode_cursor(row_id: UUID) -> str:
    return base64.b64encode(json.dumps({"id": str(row_id)}).encode()).decode()


def _decode_cursor(cursor: str) -> str:
    return json.loads(base64.b64decode(cursor))["id"]


class PostgresProtocolRepository(ProtocolRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    # -- row → entity helpers ------------------------------------------------

    @staticmethod
    def _row_to_protocol(row) -> Protocol:
        return Protocol(
            id=row.id,
            name=row.name,
            description=row.description or "",
            category=row.category or "general",
            author=row.author or "",
            is_archived=row.is_archived,
            current_version=row.current_version or 0,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_version(row) -> ProtocolVersion:
        return ProtocolVersion(
            id=row.id,
            protocol_id=row.protocol_id,
            version=row.version,
            changelog=row.changelog or "",
            created_by=row.created_by or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_step(row) -> ProtocolStep:
        return ProtocolStep(
            id=row.id,
            protocol_version_id=row.protocol_version_id,
            step_order=row.step_order,
            title=row.title or "",
            description=row.description or "",
            duration_minutes=row.duration_minutes,
            warnings=row.warnings or "",
            expected_materials=row.expected_materials or [],
            expected_equipment=row.expected_equipment or [],
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    # -- Protocol methods ----------------------------------------------------

    async def get(self, protocol_id: UUID) -> Protocol | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(protocols).where(protocols.c.id == protocol_id)
            )
            row = result.first()
            return self._row_to_protocol(row) if row else None

    async def list(
        self,
        category: str | None = None,
        search: str | None = None,
        author: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Protocol], str | None]:
        query = sa.select(protocols)

        if not include_archived:
            query = query.where(protocols.c.is_archived == False)  # noqa: E712
        if category:
            query = query.where(protocols.c.category == category)
        if author:
            query = query.where(protocols.c.author == author)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                sa.or_(
                    protocols.c.name.ilike(pattern),
                    protocols.c.description.ilike(pattern),
                )
            )
        if cursor:
            cursor_id = _decode_cursor(cursor)
            query = query.where(protocols.c.id > cursor_id)

        query = query.order_by(protocols.c.id).limit(limit + 1)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        items = [self._row_to_protocol(r) for r in rows[:limit]]
        next_cursor = None
        if len(rows) > limit:
            next_cursor = _encode_cursor(items[-1].id)
        return items, next_cursor

    async def create(self, protocol: Protocol) -> Protocol:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(protocols).values(
                    id=protocol.id,
                    name=protocol.name,
                    description=protocol.description,
                    category=protocol.category,
                    author=protocol.author,
                    is_archived=protocol.is_archived,
                    current_version=protocol.current_version,
                    created_at=now,
                    updated_at=now,
                    created_by=protocol.created_by,
                    updated_by=protocol.updated_by,
                )
            )
        protocol.created_at = now
        protocol.updated_at = now
        return protocol

    async def update(self, protocol: Protocol) -> Protocol:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(protocols)
                .where(protocols.c.id == protocol.id)
                .values(
                    name=protocol.name,
                    description=protocol.description,
                    category=protocol.category,
                    author=protocol.author,
                    is_archived=protocol.is_archived,
                    current_version=protocol.current_version,
                    updated_at=now,
                    updated_by=protocol.updated_by,
                )
            )
        protocol.updated_at = now
        return protocol

    # -- Version methods -----------------------------------------------------

    async def get_version(self, version_id: UUID) -> ProtocolVersion | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(protocol_versions).where(
                    protocol_versions.c.id == version_id
                )
            )
            row = result.first()
            return self._row_to_version(row) if row else None

    async def get_versions(self, protocol_id: UUID) -> list[ProtocolVersion]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(protocol_versions)
                .where(protocol_versions.c.protocol_id == protocol_id)
                .order_by(protocol_versions.c.version)
            )
            return [self._row_to_version(r) for r in result.fetchall()]

    async def create_version(
        self, version: ProtocolVersion, steps: list[ProtocolStep],
    ) -> ProtocolVersion:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(protocol_versions).values(
                    id=version.id,
                    protocol_id=version.protocol_id,
                    version=version.version,
                    changelog=version.changelog,
                    created_at=now,
                    updated_at=now,
                    created_by=version.created_by,
                    updated_by=version.updated_by,
                )
            )
            for step in steps:
                await conn.execute(
                    sa.insert(protocol_steps).values(
                        id=step.id,
                        protocol_version_id=step.protocol_version_id,
                        step_order=step.step_order,
                        title=step.title,
                        description=step.description,
                        duration_minutes=step.duration_minutes,
                        warnings=step.warnings,
                        expected_materials=step.expected_materials,
                        expected_equipment=step.expected_equipment,
                        created_at=now,
                        updated_at=now,
                        created_by=step.created_by,
                        updated_by=step.updated_by,
                    )
                )
        version.created_at = now
        version.updated_at = now
        return version

    async def get_steps(self, version_id: UUID) -> list[ProtocolStep]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(protocol_steps)
                .where(protocol_steps.c.protocol_version_id == version_id)
                .order_by(protocol_steps.c.step_order)
            )
            return [self._row_to_step(r) for r in result.fetchall()]

    async def get_latest_version(self, protocol_id: UUID) -> ProtocolVersion | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(protocol_versions)
                .where(protocol_versions.c.protocol_id == protocol_id)
                .order_by(protocol_versions.c.version.desc())
                .limit(1)
            )
            row = result.first()
            return self._row_to_version(row) if row else None
