from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from src.domain.telegram.entities import TelegramPendingBinding


class TelegramBindingRepository(ABC):
    """Persistence for the /start binding handshake and confirmed chat IDs.

    `users.telegram_chat_id` is the durable mapping of user → chat. The
    pending bindings table is used only for the short-lived code exchange.
    """

    @abstractmethod
    async def create_pending(self, binding: TelegramPendingBinding) -> TelegramPendingBinding: ...

    @abstractmethod
    async def get_pending_by_code(self, code: str) -> TelegramPendingBinding | None: ...

    @abstractmethod
    async def mark_pending_used(self, code: str, used_at: datetime) -> None: ...

    @abstractmethod
    async def set_user_chat_id(self, user_id: UUID, chat_id: str) -> None: ...

    @abstractmethod
    async def clear_user_chat_id(self, user_id: UUID) -> None: ...

    @abstractmethod
    async def get_user_chat_id(self, user_id: UUID) -> str | None: ...

    @abstractmethod
    async def find_user_by_chat_id(self, chat_id: str) -> UUID | None: ...

    @abstractmethod
    async def bind_atomic(self, user_id: UUID, chat_id: str, code: str) -> None:
        """Mark *code* used and set telegram_chat_id in one transaction.

        Raises ``TelegramBindingAlreadyUsedError`` if the code was already
        claimed by a concurrent request (the RETURNING clause comes back
        empty), ensuring only one winner per code.
        """
        ...


class TelegramTransport(ABC):
    """Sends messages to Telegram. Implementations call the Bot HTTP API."""

    @abstractmethod
    async def send(self, chat_id: str, text: str) -> bool:
        """Returns True if delivered, False on graceful no-op (e.g. no token)."""
        ...
