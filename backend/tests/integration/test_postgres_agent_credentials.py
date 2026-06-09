from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from src.adapters.postgres.agent_credentials import PostgresAgentCredentialRepository
from src.domain.people.ports import AgentCredentialRecord

pytestmark = pytest.mark.asyncio


def _rec(*, prefix: str, revoked=False) -> AgentCredentialRecord:
    return AgentCredentialRecord(
        id=uuid4(),
        name="agent",
        prefix=prefix,
        hashed_key="$2b$12$notreal",
        created_by="admin",
        created_at=datetime.now(timezone.utc),
        last_used_at=None,
        revoked_at=datetime.now(timezone.utc) if revoked else None,
        revoked_by="admin" if revoked else None,
    )


async def test_insert_and_get_by_prefix(engine):
    repo = PostgresAgentCredentialRepository(engine)
    rec = _rec(prefix="abc12345")
    await repo.insert(rec)
    found = await repo.get_by_prefix("abc12345")
    assert found is not None and found.id == rec.id


async def test_get_by_prefix_unknown_returns_none(engine):
    repo = PostgresAgentCredentialRepository(engine)
    assert await repo.get_by_prefix("nope0000") is None


async def test_list_orders_newest_first_and_filters_revoked(engine):
    repo = PostgresAgentCredentialRepository(engine)
    a = _rec(prefix="aaaa1111")
    b = _rec(prefix="bbbb2222", revoked=True)
    await repo.insert(a)
    await repo.insert(b)
    active = await repo.list_all(include_revoked=False)
    assert [c.id for c in active] == [a.id]
    allrows = await repo.list_all(include_revoked=True)
    assert {c.id for c in allrows} == {a.id, b.id}


async def test_revoke_sets_fields_and_is_idempotent(engine):
    repo = PostgresAgentCredentialRepository(engine)
    rec = _rec(prefix="cccc3333")
    await repo.insert(rec)
    assert await repo.revoke(rec.id, "admin") is True
    assert await repo.revoke(rec.id, "admin2") is False
    after = await repo.get_by_id(rec.id)
    assert after is not None and after.revoked_at is not None
    assert after.revoked_by == "admin"


async def test_revoke_unknown_returns_false(engine):
    repo = PostgresAgentCredentialRepository(engine)
    assert await repo.revoke(uuid4(), "admin") is False


async def test_touch_last_used_sets_then_throttles(engine):
    repo = PostgresAgentCredentialRepository(engine)
    rec = _rec(prefix="dddd4444")
    await repo.insert(rec)
    await repo.touch_last_used(rec.id)
    first = await repo.get_by_id(rec.id)
    assert first is not None and first.last_used_at is not None
    # Second immediate touch is throttled — last_used_at unchanged.
    await repo.touch_last_used(rec.id)
    second = await repo.get_by_id(rec.id)
    assert second is not None and second.last_used_at == first.last_used_at


async def test_duplicate_prefix_rejected(engine):
    repo = PostgresAgentCredentialRepository(engine)
    await repo.insert(_rec(prefix="eeee5555"))
    with pytest.raises(Exception):  # IntegrityError from unique constraint
        await repo.insert(_rec(prefix="eeee5555"))
