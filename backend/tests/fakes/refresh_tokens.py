from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from uuid import UUID

from src.domain.people.ports import RefreshTokenRecord, RefreshTokenRepository


class InMemoryRefreshTokenRepository(RefreshTokenRepository):
    def __init__(self) -> None:
        self._rows: dict[UUID, RefreshTokenRecord] = {}

    async def insert(self, record: RefreshTokenRecord) -> None:
        if record.jti in self._rows:
            raise ValueError(f"duplicate jti {record.jti}")
        self._rows[record.jti] = record

    async def get_by_jti(self, jti: UUID) -> RefreshTokenRecord | None:
        return self._rows.get(jti)

    async def mark_rotated(self, jti: UUID) -> bool:
        row = self._rows.get(jti)
        if row is None:
            return False
        if row.rotated_at is not None or row.revoked_at is not None:
            return False
        self._rows[jti] = replace(row, rotated_at=datetime.now(timezone.utc))
        return True

    async def revoke_one(self, jti: UUID, reason: str) -> None:
        row = self._rows.get(jti)
        if row is None or row.revoked_at is not None:
            return
        self._rows[jti] = replace(
            row, revoked_at=datetime.now(timezone.utc), revoked_reason=reason
        )

    async def revoke_family(self, family_id: UUID, reason: str) -> None:
        now = datetime.now(timezone.utc)
        for jti, row in list(self._rows.items()):
            if row.family_id == family_id and row.revoked_at is None:
                self._rows[jti] = replace(row, revoked_at=now, revoked_reason=reason)

    async def revoke_all_for_user(self, user_id: UUID, reason: str) -> None:
        now = datetime.now(timezone.utc)
        for jti, row in list(self._rows.items()):
            if row.user_id == user_id and row.revoked_at is None:
                self._rows[jti] = replace(row, revoked_at=now, revoked_reason=reason)

    async def delete_expired_for_user(
        self, user_id: UUID, older_than: timedelta
    ) -> int:
        cutoff = datetime.now(timezone.utc) - older_than
        to_delete = [
            jti
            for jti, row in self._rows.items()
            if row.user_id == user_id and row.expires_at < cutoff
        ]
        for jti in to_delete:
            del self._rows[jti]
        return len(to_delete)
