"""Integration tests for PostgresRefreshTokenRepository.

Mirrors the unit-level contract tests under tests/unit/, but exercises
the real adapter against benchbuddy_test. Adds a concurrency test that
two parallel mark_rotated calls cannot both succeed.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa

from src.adapters.postgres.refresh_tokens import PostgresRefreshTokenRepository
from src.adapters.postgres.tables import users
from src.domain.people.ports import RefreshTokenRecord

pytestmark = pytest.mark.asyncio


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _make_user(engine, *, role: str = "lab_member") -> UUID:
    user_id = uuid4()
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=user_id,
                email=f"user-{user_id}@example.com",
                name="Test User",
                hashed_password="$2b$12$notarealpassword",
                role=role,
                is_active=True,
            )
        )
    return user_id


def _make_record(
    *,
    user_id: UUID,
    family_id: UUID | None = None,
    parent_jti: UUID | None = None,
    expires_at: datetime | None = None,
) -> RefreshTokenRecord:
    return RefreshTokenRecord(
        jti=uuid4(),
        family_id=family_id or uuid4(),
        user_id=user_id,
        parent_jti=parent_jti,
        issued_at=_now(),
        expires_at=expires_at or _now() + timedelta(days=7),
        rotated_at=None,
        revoked_at=None,
        revoked_reason=None,
    )


async def test_insert_and_get_round_trip(engine):
    repo = PostgresRefreshTokenRepository(engine)
    user_id = await _make_user(engine)
    record = _make_record(user_id=user_id)

    await repo.insert(record)
    fetched = await repo.get_by_jti(record.jti)
    assert fetched is not None
    assert fetched.jti == record.jti
    assert fetched.family_id == record.family_id
    assert fetched.user_id == record.user_id
    assert fetched.rotated_at is None
    assert fetched.revoked_at is None


async def test_mark_rotated_on_live_row(engine):
    repo = PostgresRefreshTokenRepository(engine)
    user_id = await _make_user(engine)
    record = _make_record(user_id=user_id)
    await repo.insert(record)

    assert await repo.mark_rotated(record.jti) is True

    refreshed = await repo.get_by_jti(record.jti)
    assert refreshed is not None
    assert refreshed.rotated_at is not None


async def test_mark_rotated_false_on_already_rotated(engine):
    repo = PostgresRefreshTokenRepository(engine)
    user_id = await _make_user(engine)
    record = _make_record(user_id=user_id)
    await repo.insert(record)

    assert await repo.mark_rotated(record.jti) is True
    assert await repo.mark_rotated(record.jti) is False


async def test_mark_rotated_false_on_revoked(engine):
    repo = PostgresRefreshTokenRepository(engine)
    user_id = await _make_user(engine)
    record = _make_record(user_id=user_id)
    await repo.insert(record)
    await repo.revoke_one(record.jti, "logout")

    assert await repo.mark_rotated(record.jti) is False


async def test_mark_rotated_false_on_unknown_jti(engine):
    repo = PostgresRefreshTokenRepository(engine)
    assert await repo.mark_rotated(uuid4()) is False


async def test_revoke_family_kills_only_that_family(engine):
    repo = PostgresRefreshTokenRepository(engine)
    user_id = await _make_user(engine)
    family = uuid4()
    other_family = uuid4()

    target = _make_record(user_id=user_id, family_id=family)
    bystander = _make_record(user_id=user_id, family_id=other_family)
    for r in (target, bystander):
        await repo.insert(r)

    await repo.revoke_family(family, "reuse_detected")

    t = await repo.get_by_jti(target.jti)
    b = await repo.get_by_jti(bystander.jti)
    assert t is not None and t.revoked_at is not None
    assert t.revoked_reason == "reuse_detected"
    assert b is not None and b.revoked_at is None


async def test_revoke_all_for_user_kills_every_family(engine):
    repo = PostgresRefreshTokenRepository(engine)
    user_id = await _make_user(engine)
    other_user = await _make_user(engine)

    mine_a = _make_record(user_id=user_id)
    mine_b = _make_record(user_id=user_id)
    theirs = _make_record(user_id=other_user)
    for r in (mine_a, mine_b, theirs):
        await repo.insert(r)

    await repo.revoke_all_for_user(user_id, "logout_all")

    a = await repo.get_by_jti(mine_a.jti)
    b = await repo.get_by_jti(mine_b.jti)
    t = await repo.get_by_jti(theirs.jti)
    assert a is not None and a.revoked_at is not None
    assert b is not None and b.revoked_at is not None
    assert t is not None and t.revoked_at is None


async def test_delete_expired_for_user_respects_grace_and_user(engine):
    repo = PostgresRefreshTokenRepository(engine)
    user_id = await _make_user(engine)
    other_user = await _make_user(engine)

    old_mine = _make_record(
        user_id=user_id, expires_at=_now() - timedelta(days=31)
    )
    fresh_mine = _make_record(
        user_id=user_id, expires_at=_now() + timedelta(days=7)
    )
    old_theirs = _make_record(
        user_id=other_user, expires_at=_now() - timedelta(days=31)
    )
    for r in (old_mine, fresh_mine, old_theirs):
        await repo.insert(r)

    deleted = await repo.delete_expired_for_user(user_id, timedelta(days=30))
    assert deleted == 1
    assert await repo.get_by_jti(old_mine.jti) is None
    assert await repo.get_by_jti(fresh_mine.jti) is not None
    assert await repo.get_by_jti(old_theirs.jti) is not None


async def test_concurrent_mark_rotated_only_one_wins(engine):
    """Two parallel mark_rotated calls on the same row: exactly one True."""
    repo = PostgresRefreshTokenRepository(engine)
    user_id = await _make_user(engine)
    record = _make_record(user_id=user_id)
    await repo.insert(record)

    results = await asyncio.gather(
        repo.mark_rotated(record.jti),
        repo.mark_rotated(record.jti),
    )
    assert sorted(results) == [False, True]
