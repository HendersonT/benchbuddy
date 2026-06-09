from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import refresh_tokens
from src.domain.people.ports import RefreshTokenRecord, RefreshTokenRepository


class PostgresRefreshTokenRepository(RefreshTokenRepository):
    def __init__(self, engine: AsyncEngine):
        self._engine = engine

    async def insert(self, record: RefreshTokenRecord) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                refresh_tokens.insert().values(
                    jti=record.jti,
                    family_id=record.family_id,
                    user_id=record.user_id,
                    parent_jti=record.parent_jti,
                    issued_at=record.issued_at,
                    expires_at=record.expires_at,
                    rotated_at=record.rotated_at,
                    revoked_at=record.revoked_at,
                    revoked_reason=record.revoked_reason,
                )
            )

    async def get_by_jti(self, jti: UUID) -> RefreshTokenRecord | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(refresh_tokens).where(refresh_tokens.c.jti == jti)
            )
            row = result.mappings().first()
        if row is None:
            return None
        return self._to_record(row)

    async def mark_rotated(self, jti: UUID) -> bool:
        async with self._engine.begin() as conn:
            result = await conn.execute(
                refresh_tokens.update()
                .where(
                    sa.and_(
                        refresh_tokens.c.jti == jti,
                        refresh_tokens.c.rotated_at.is_(None),
                        refresh_tokens.c.revoked_at.is_(None),
                    )
                )
                .values(rotated_at=sa.func.now())
            )
        return result.rowcount == 1

    async def revoke_one(self, jti: UUID, reason: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                refresh_tokens.update()
                .where(
                    sa.and_(
                        refresh_tokens.c.jti == jti,
                        refresh_tokens.c.revoked_at.is_(None),
                    )
                )
                .values(revoked_at=sa.func.now(), revoked_reason=reason)
            )

    async def revoke_family(self, family_id: UUID, reason: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                refresh_tokens.update()
                .where(
                    sa.and_(
                        refresh_tokens.c.family_id == family_id,
                        refresh_tokens.c.revoked_at.is_(None),
                    )
                )
                .values(revoked_at=sa.func.now(), revoked_reason=reason)
            )

    async def revoke_all_for_user(self, user_id: UUID, reason: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                refresh_tokens.update()
                .where(
                    sa.and_(
                        refresh_tokens.c.user_id == user_id,
                        refresh_tokens.c.revoked_at.is_(None),
                    )
                )
                .values(revoked_at=sa.func.now(), revoked_reason=reason)
            )

    async def delete_expired_for_user(
        self, user_id: UUID, older_than: timedelta
    ) -> int:
        cutoff = datetime.now(timezone.utc) - older_than
        async with self._engine.begin() as conn:
            result = await conn.execute(
                refresh_tokens.delete().where(
                    sa.and_(
                        refresh_tokens.c.user_id == user_id,
                        refresh_tokens.c.expires_at < cutoff,
                    )
                )
            )
        return result.rowcount or 0

    @staticmethod
    def _to_record(row) -> RefreshTokenRecord:
        return RefreshTokenRecord(
            jti=row["jti"],
            family_id=row["family_id"],
            user_id=row["user_id"],
            parent_jti=row["parent_jti"],
            issued_at=row["issued_at"],
            expires_at=row["expires_at"],
            rotated_at=row["rotated_at"],
            revoked_at=row["revoked_at"],
            revoked_reason=row["revoked_reason"],
        )
