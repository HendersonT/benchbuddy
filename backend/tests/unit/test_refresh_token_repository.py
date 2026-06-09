"""Contract tests for RefreshTokenRepository (run against the in-memory fake).

The same scenarios re-run against PostgresRefreshTokenRepository in
tests/integration/test_postgres_refresh_tokens.py.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.domain.people.ports import RefreshTokenRecord
from tests.fakes.refresh_tokens import InMemoryRefreshTokenRepository

pytestmark = pytest.mark.asyncio


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _make_record(
    *,
    family_id=None,
    user_id=None,
    parent_jti=None,
    issued_at=None,
    expires_at=None,
) -> RefreshTokenRecord:
    return RefreshTokenRecord(
        jti=uuid4(),
        family_id=family_id or uuid4(),
        user_id=user_id or uuid4(),
        parent_jti=parent_jti,
        issued_at=issued_at or _now(),
        expires_at=expires_at or _now() + timedelta(days=7),
        rotated_at=None,
        revoked_at=None,
        revoked_reason=None,
    )


async def test_insert_and_get_round_trip():
    repo = InMemoryRefreshTokenRepository()
    record = _make_record()
    await repo.insert(record)
    fetched = await repo.get_by_jti(record.jti)
    assert fetched == record


async def test_get_by_jti_returns_none_for_unknown():
    repo = InMemoryRefreshTokenRepository()
    assert await repo.get_by_jti(uuid4()) is None


async def test_mark_rotated_sets_rotated_at_on_live_row():
    repo = InMemoryRefreshTokenRepository()
    record = _make_record()
    await repo.insert(record)

    assert await repo.mark_rotated(record.jti) is True

    refreshed = await repo.get_by_jti(record.jti)
    assert refreshed is not None
    assert refreshed.rotated_at is not None
    assert refreshed.revoked_at is None


async def test_mark_rotated_returns_false_on_already_rotated():
    repo = InMemoryRefreshTokenRepository()
    record = _make_record()
    await repo.insert(record)
    assert await repo.mark_rotated(record.jti) is True
    assert await repo.mark_rotated(record.jti) is False


async def test_mark_rotated_returns_false_on_revoked():
    repo = InMemoryRefreshTokenRepository()
    record = _make_record()
    await repo.insert(record)
    await repo.revoke_one(record.jti, "logout")
    assert await repo.mark_rotated(record.jti) is False


async def test_mark_rotated_returns_false_on_unknown_jti():
    repo = InMemoryRefreshTokenRepository()
    assert await repo.mark_rotated(uuid4()) is False


async def test_revoke_one_sets_reason_and_timestamp():
    repo = InMemoryRefreshTokenRepository()
    record = _make_record()
    await repo.insert(record)
    await repo.revoke_one(record.jti, "logout")
    fetched = await repo.get_by_jti(record.jti)
    assert fetched is not None
    assert fetched.revoked_at is not None
    assert fetched.revoked_reason == "logout"


async def test_revoke_one_is_idempotent_and_unknown_safe():
    repo = InMemoryRefreshTokenRepository()
    # Unknown jti: no error.
    await repo.revoke_one(uuid4(), "logout")
    # Double-revoke: no change to revoked_at on the second call.
    record = _make_record()
    await repo.insert(record)
    await repo.revoke_one(record.jti, "logout")
    first = await repo.get_by_jti(record.jti)
    await repo.revoke_one(record.jti, "logout_all")
    second = await repo.get_by_jti(record.jti)
    assert first is not None and second is not None
    assert first.revoked_at == second.revoked_at
    assert second.revoked_reason == "logout"  # first reason wins


async def test_revoke_family_kills_all_family_rows():
    repo = InMemoryRefreshTokenRepository()
    family = uuid4()
    other_family = uuid4()
    user_id = uuid4()

    target_a = _make_record(family_id=family, user_id=user_id)
    target_b = _make_record(family_id=family, user_id=user_id)
    bystander = _make_record(family_id=other_family, user_id=user_id)

    for r in (target_a, target_b, bystander):
        await repo.insert(r)

    await repo.revoke_family(family, "reuse_detected")

    a = await repo.get_by_jti(target_a.jti)
    b = await repo.get_by_jti(target_b.jti)
    c = await repo.get_by_jti(bystander.jti)
    assert a is not None and a.revoked_at is not None
    assert a.revoked_reason == "reuse_detected"
    assert b is not None and b.revoked_at is not None
    assert b.revoked_reason == "reuse_detected"
    assert c is not None and c.revoked_at is None
    assert c.revoked_reason is None


async def test_revoke_all_for_user_kills_every_family():
    repo = InMemoryRefreshTokenRepository()
    user_id = uuid4()
    other_user = uuid4()

    target_a = _make_record(user_id=user_id)  # different families
    target_b = _make_record(user_id=user_id)
    bystander = _make_record(user_id=other_user)

    for r in (target_a, target_b, bystander):
        await repo.insert(r)

    await repo.revoke_all_for_user(user_id, "logout_all")

    a = await repo.get_by_jti(target_a.jti)
    b = await repo.get_by_jti(target_b.jti)
    c = await repo.get_by_jti(bystander.jti)
    assert a is not None and a.revoked_at is not None
    assert a.revoked_reason == "logout_all"
    assert b is not None and b.revoked_at is not None
    assert b.revoked_reason == "logout_all"
    assert c is not None and c.revoked_at is None
    assert c.revoked_reason is None


async def test_delete_expired_for_user_only_deletes_past_grace():
    repo = InMemoryRefreshTokenRepository()
    user_id = uuid4()
    other_user = uuid4()

    old_mine = _make_record(
        user_id=user_id,
        expires_at=_now() - timedelta(days=31),
    )
    fresh_mine = _make_record(
        user_id=user_id,
        expires_at=_now() + timedelta(days=7),
    )
    old_theirs = _make_record(
        user_id=other_user,
        expires_at=_now() - timedelta(days=31),
    )

    for r in (old_mine, fresh_mine, old_theirs):
        await repo.insert(r)

    deleted = await repo.delete_expired_for_user(user_id, timedelta(days=30))
    assert deleted == 1

    assert await repo.get_by_jti(old_mine.jti) is None
    assert await repo.get_by_jti(fresh_mine.jti) is not None
    assert await repo.get_by_jti(old_theirs.jti) is not None  # other user untouched
