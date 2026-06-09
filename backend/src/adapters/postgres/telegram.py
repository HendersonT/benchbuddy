from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import telegram_pending_bindings, users
from src.domain.telegram.entities import TelegramPendingBinding
from src.domain.telegram.errors import TelegramBindingAlreadyUsedError
from src.domain.telegram.ports import TelegramBindingRepository


class PostgresTelegramBindingRepository(TelegramBindingRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def create_pending(
        self, binding: TelegramPendingBinding
    ) -> TelegramPendingBinding:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(telegram_pending_bindings).values(
                    id=binding.id,
                    user_id=binding.user_id,
                    code=binding.code,
                    expires_at=binding.expires_at,
                    used_at=binding.used_at,
                    created_at=binding.created_at,
                    updated_at=binding.updated_at,
                )
            )
        return binding

    async def get_pending_by_code(self, code: str) -> TelegramPendingBinding | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(telegram_pending_bindings).where(
                    telegram_pending_bindings.c.code == code
                )
            )
            row = result.fetchone()
        if row is None:
            return None
        return TelegramPendingBinding(
            id=row.id,
            user_id=row.user_id,
            code=row.code,
            expires_at=row.expires_at,
            used_at=row.used_at,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def mark_pending_used(self, code: str, used_at: datetime) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(telegram_pending_bindings)
                .where(telegram_pending_bindings.c.code == code)
                .values(used_at=used_at, updated_at=used_at)
            )

    async def set_user_chat_id(self, user_id: UUID, chat_id: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(users)
                .where(users.c.id == user_id)
                .values(telegram_chat_id=chat_id)
            )

    async def clear_user_chat_id(self, user_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(users)
                .where(users.c.id == user_id)
                .values(telegram_chat_id=None)
            )

    async def get_user_chat_id(self, user_id: UUID) -> str | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(users.c.telegram_chat_id).where(users.c.id == user_id)
            )
            row = result.fetchone()
        return row.telegram_chat_id if row else None

    async def find_user_by_chat_id(self, chat_id: str) -> UUID | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(users.c.id).where(users.c.telegram_chat_id == chat_id)
            )
            row = result.fetchone()
        return row.id if row else None

    async def bind_atomic(self, user_id: UUID, chat_id: str, code: str) -> None:
        """Mark *code* used and set telegram_chat_id in one transaction.

        Uses a conditional UPDATE with RETURNING to detect concurrent claims.
        If the RETURNING set is empty the code was already used; raises
        ``TelegramBindingAlreadyUsedError`` so the caller gets a clear signal.
        """
        now = datetime.now(timezone.utc)
        async with self._engine.begin() as conn:
            result = await conn.execute(
                sa.update(telegram_pending_bindings)
                .where(
                    telegram_pending_bindings.c.code == code,
                    telegram_pending_bindings.c.used_at.is_(None),
                )
                .values(used_at=now, updated_at=now)
                .returning(telegram_pending_bindings.c.user_id)
            )
            row = result.fetchone()
            if row is None:
                raise TelegramBindingAlreadyUsedError(code)
            await conn.execute(
                sa.update(users)
                .where(users.c.id == user_id)
                .values(telegram_chat_id=chat_id)
            )
