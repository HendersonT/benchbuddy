from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from uuid import UUID

from src.domain.people.ports import (
    AgentCredentialRecord,
    AgentCredentialRepository,
)


class InMemoryAgentCredentialRepository(AgentCredentialRepository):
    def __init__(self) -> None:
        self._rows: dict[UUID, AgentCredentialRecord] = {}

    async def insert(self, record: AgentCredentialRecord) -> None:
        if record.id in self._rows:
            raise ValueError(f"duplicate id {record.id}")
        # prefix must be unique
        for r in self._rows.values():
            if r.prefix == record.prefix:
                raise ValueError(f"duplicate prefix {record.prefix}")
        self._rows[record.id] = record

    async def get_by_prefix(self, prefix: str) -> AgentCredentialRecord | None:
        for r in self._rows.values():
            if r.prefix == prefix:
                return r
        return None

    async def get_by_id(self, credential_id: UUID) -> AgentCredentialRecord | None:
        return self._rows.get(credential_id)

    async def list_all(self, include_revoked: bool = True) -> list[AgentCredentialRecord]:
        rows = list(self._rows.values())
        if not include_revoked:
            rows = [r for r in rows if r.revoked_at is None]
        return sorted(rows, key=lambda r: r.created_at, reverse=True)

    async def revoke(self, credential_id: UUID, revoked_by: str) -> bool:
        row = self._rows.get(credential_id)
        if row is None or row.revoked_at is not None:
            return False
        self._rows[credential_id] = replace(
            row, revoked_at=datetime.now(timezone.utc), revoked_by=revoked_by
        )
        return True

    async def touch_last_used(self, credential_id: UUID) -> None:
        row = self._rows.get(credential_id)
        if row is None:
            return
        now = datetime.now(timezone.utc)
        if row.last_used_at is None or row.last_used_at < now - timedelta(seconds=60):
            self._rows[credential_id] = replace(row, last_used_at=now)
