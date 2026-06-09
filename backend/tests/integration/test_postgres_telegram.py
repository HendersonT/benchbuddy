from __future__ import annotations

"""Integration tests for PostgresTelegramBindingRepository.bind_atomic.

Requires a real PostgreSQL database. Run with:
    DATABASE_URL=postgresql+asyncpg://... pytest tests/integration/test_postgres_telegram.py -v
"""

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.telegram import PostgresTelegramBindingRepository
from src.adapters.postgres.tables import telegram_pending_bindings, users
from src.domain.telegram.entities import TelegramPendingBinding
from src.domain.telegram.errors import TelegramBindingAlreadyUsedError


@pytest.fixture
async def repo(engine: AsyncEngine) -> PostgresTelegramBindingRepository:
    return PostgresTelegramBindingRepository(engine)


async def _insert_binding(engine: AsyncEngine, user_id, code: str) -> None:
    now = datetime.now(timezone.utc)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(telegram_pending_bindings).values(
                id=uuid4(),
                user_id=user_id,
                code=code,
                expires_at=now + timedelta(minutes=15),
                used_at=None,
                created_at=now,
                updated_at=now,
            )
        )


async def test_bind_atomic_sets_chat_id_and_marks_used(
    engine: AsyncEngine,
    repo: PostgresTelegramBindingRepository,
    sample_user: dict,
) -> None:
    user_id = sample_user["id"]
    code = "test-code-atomic-1"
    await _insert_binding(engine, user_id, code)

    await repo.bind_atomic(user_id=user_id, chat_id="99887766", code=code)

    # chat_id was set on the user
    chat_id = await repo.get_user_chat_id(user_id)
    assert chat_id == "99887766"

    # pending binding is marked used
    binding = await repo.get_pending_by_code(code)
    assert binding is not None
    assert binding.used_at is not None


async def test_bind_atomic_raises_on_already_used_code(
    engine: AsyncEngine,
    repo: PostgresTelegramBindingRepository,
    sample_user: dict,
) -> None:
    user_id = sample_user["id"]
    code = "test-code-atomic-2"
    await _insert_binding(engine, user_id, code)

    # First call succeeds
    await repo.bind_atomic(user_id=user_id, chat_id="11223344", code=code)

    # Second call on the same (already-used) code must raise
    with pytest.raises(TelegramBindingAlreadyUsedError):
        await repo.bind_atomic(user_id=user_id, chat_id="55667788", code=code)


async def test_bind_atomic_race_exactly_one_winner(
    engine: AsyncEngine,
    repo: PostgresTelegramBindingRepository,
    sample_user: dict,
) -> None:
    """Two concurrent bind_atomic calls on the same code → only one succeeds."""
    user_id = sample_user["id"]
    code = "test-code-atomic-race"
    await _insert_binding(engine, user_id, code)

    errors: list[Exception] = []

    async def attempt(chat_id: str) -> None:
        try:
            await repo.bind_atomic(user_id=user_id, chat_id=chat_id, code=code)
        except TelegramBindingAlreadyUsedError as exc:
            errors.append(exc)

    await asyncio.gather(
        attempt("11111111"),
        attempt("22222222"),
    )

    assert len(errors) == 1, (
        f"Expected exactly 1 loser, got {len(errors)} errors: {errors}"
    )
