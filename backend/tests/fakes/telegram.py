from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from uuid import UUID

from src.domain.telegram.entities import TelegramPendingBinding
from src.domain.telegram.errors import TelegramBindingAlreadyUsedError
from src.domain.telegram.ports import TelegramBindingRepository, TelegramTransport


class InMemoryTelegramBindingRepository(TelegramBindingRepository):
    def __init__(self) -> None:
        self._pending: dict[str, TelegramPendingBinding] = {}
        self._chat_ids: dict[UUID, str] = {}
        self._bind_lock = asyncio.Lock()

    async def create_pending(
        self, binding: TelegramPendingBinding
    ) -> TelegramPendingBinding:
        self._pending[binding.code] = binding
        return binding

    async def get_pending_by_code(self, code: str) -> TelegramPendingBinding | None:
        return self._pending.get(code)

    async def mark_pending_used(self, code: str, used_at: datetime) -> None:
        if code in self._pending:
            self._pending[code].used_at = used_at

    async def set_user_chat_id(self, user_id: UUID, chat_id: str) -> None:
        self._chat_ids[user_id] = chat_id

    async def clear_user_chat_id(self, user_id: UUID) -> None:
        self._chat_ids.pop(user_id, None)

    async def get_user_chat_id(self, user_id: UUID) -> str | None:
        return self._chat_ids.get(user_id)

    async def find_user_by_chat_id(self, chat_id: str) -> UUID | None:
        for uid, cid in self._chat_ids.items():
            if cid == chat_id:
                return uid
        return None

    async def bind_atomic(self, user_id: UUID, chat_id: str, code: str) -> None:
        """Simulate the atomic bind. Lock protects against async races in tests."""
        async with self._bind_lock:
            binding = self._pending.get(code)
            if binding is None or binding.used_at is not None:
                raise TelegramBindingAlreadyUsedError(code)
            binding.used_at = datetime.now(timezone.utc)
            self._chat_ids[user_id] = chat_id


class CapturingTelegramTransport(TelegramTransport):
    """Captures sends in memory; never makes HTTP calls."""

    def __init__(self, succeed: bool = True) -> None:
        self.sent: list[tuple[str, str]] = []
        self.succeed = succeed

    async def send(self, chat_id: str, text: str) -> bool:
        self.sent.append((chat_id, text))
        return self.succeed
