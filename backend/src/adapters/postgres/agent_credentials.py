from __future__ import annotations

from datetime import timedelta
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import agent_credentials
from src.domain.people.ports import (
    AgentCredentialRecord,
    AgentCredentialRepository,
)

_TOUCH_THROTTLE = timedelta(seconds=60)


class PostgresAgentCredentialRepository(AgentCredentialRepository):
    def __init__(self, engine: AsyncEngine):
        self._engine = engine

    async def insert(self, record: AgentCredentialRecord) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                agent_credentials.insert().values(
                    id=record.id,
                    name=record.name,
                    prefix=record.prefix,
                    hashed_key=record.hashed_key,
                    created_by=record.created_by,
                    created_at=record.created_at,
                    last_used_at=record.last_used_at,
                    revoked_at=record.revoked_at,
                    revoked_by=record.revoked_by,
                )
            )

    async def get_by_prefix(self, prefix: str) -> AgentCredentialRecord | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(agent_credentials).where(
                    agent_credentials.c.prefix == prefix
                )
            )
            row = result.mappings().first()
        return self._to_record(row) if row else None

    async def get_by_id(self, credential_id: UUID) -> AgentCredentialRecord | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(agent_credentials).where(
                    agent_credentials.c.id == credential_id
                )
            )
            row = result.mappings().first()
        return self._to_record(row) if row else None

    async def list_all(self, include_revoked: bool = True) -> list[AgentCredentialRecord]:
        stmt = sa.select(agent_credentials).order_by(
            agent_credentials.c.created_at.desc()
        )
        if not include_revoked:
            stmt = stmt.where(agent_credentials.c.revoked_at.is_(None))
        async with self._engine.connect() as conn:
            rows = (await conn.execute(stmt)).mappings().all()
        return [self._to_record(r) for r in rows]

    async def revoke(self, credential_id: UUID, revoked_by: str) -> bool:
        async with self._engine.begin() as conn:
            result = await conn.execute(
                agent_credentials.update()
                .where(
                    sa.and_(
                        agent_credentials.c.id == credential_id,
                        agent_credentials.c.revoked_at.is_(None),
                    )
                )
                .values(revoked_at=sa.func.now(), revoked_by=revoked_by)
            )
        return result.rowcount == 1

    async def touch_last_used(self, credential_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                agent_credentials.update()
                .where(
                    sa.and_(
                        agent_credentials.c.id == credential_id,
                        sa.or_(
                            agent_credentials.c.last_used_at.is_(None),
                            agent_credentials.c.last_used_at
                            < sa.func.now() - _TOUCH_THROTTLE,
                        ),
                    )
                )
                .values(last_used_at=sa.func.now())
            )

    @staticmethod
    def _to_record(row) -> AgentCredentialRecord:
        return AgentCredentialRecord(
            id=row["id"],
            name=row["name"],
            prefix=row["prefix"],
            hashed_key=row["hashed_key"],
            created_by=row["created_by"],
            created_at=row["created_at"],
            last_used_at=row["last_used_at"],
            revoked_at=row["revoked_at"],
            revoked_by=row["revoked_by"],
        )
