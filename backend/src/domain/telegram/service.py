from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from src.domain.telegram.entities import TelegramPendingBinding
from src.domain.telegram.errors import (
    TelegramBindingAlreadyUsedError,
    TelegramBindingExpiredError,
    TelegramBindingNotFoundError,
)
from src.domain.telegram.ports import TelegramBindingRepository, TelegramTransport

logger = logging.getLogger(__name__)

# Telegram /start parameters allow [A-Za-z0-9_-], up to 64 chars.
# secrets.token_urlsafe produces alphanumerics + - + _, base64-url-style.
# 24 bytes → 32-char string.
_CODE_BYTES = 24
_BIND_TTL = timedelta(minutes=15)


class TelegramService:
    def __init__(
        self,
        bindings: TelegramBindingRepository,
        transport: TelegramTransport,
    ) -> None:
        self._bindings = bindings
        self._transport = transport

    async def create_bind_code(self, user_id: UUID) -> TelegramPendingBinding:
        """Generate a one-time code the user pastes to the bot."""
        code = secrets.token_urlsafe(_CODE_BYTES)
        now = datetime.now(timezone.utc)
        binding = TelegramPendingBinding(
            id=uuid4(),
            user_id=user_id,
            code=code,
            expires_at=now + _BIND_TTL,
            used_at=None,
            created_at=now,
            updated_at=now,
        )
        return await self._bindings.create_pending(binding)

    async def complete_binding(self, code: str, chat_id: str) -> UUID:
        """Validate a /start code from Telegram and bind chat_id to user.

        Returns the user_id that was just bound. Raises if code missing,
        expired, or already used.

        The final mark-used + set-chat-id is done atomically via
        ``bind_atomic`` so concurrent /start requests with the same code
        cannot both succeed — only one wins, the other raises
        ``TelegramBindingAlreadyUsedError``.
        """
        binding = await self._bindings.get_pending_by_code(code)
        if binding is None:
            raise TelegramBindingNotFoundError(code)
        if binding.used_at is not None:
            raise TelegramBindingAlreadyUsedError(code)
        now = datetime.now(timezone.utc)
        if binding.expires_at is not None and binding.expires_at < now:
            raise TelegramBindingExpiredError(code)

        # Atomic write: marks code used AND sets chat_id in one transaction.
        # Raises TelegramBindingAlreadyUsedError if a concurrent request beat us.
        await self._bindings.bind_atomic(binding.user_id, chat_id, code)
        return binding.user_id

    async def is_bound(self, user_id: UUID) -> bool:
        chat_id = await self._bindings.get_user_chat_id(user_id)
        return chat_id is not None

    async def unbind(self, user_id: UUID) -> None:
        await self._bindings.clear_user_chat_id(user_id)

    async def get_chat_id(self, user_id: UUID) -> str | None:
        return await self._bindings.get_user_chat_id(user_id)

    async def send(self, chat_id: str, text: str) -> bool:
        """Direct send via transport. Best-effort — never raises."""
        try:
            return await self._transport.send(chat_id, text)
        except Exception:
            logger.exception("Telegram send failed for chat %s", chat_id)
            return False

    async def send_to_user(self, user_id: UUID, text: str) -> bool:
        chat_id = await self._bindings.get_user_chat_id(user_id)
        if chat_id is None:
            return False
        return await self.send(chat_id, text)
