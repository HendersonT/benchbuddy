from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity


@dataclass
class TelegramPendingBinding(BaseEntity):
    """A short-lived code a user pastes to the bot to bind their account."""

    user_id: UUID = field(default_factory=uuid4)
    code: str = ""
    expires_at: datetime | None = None
    used_at: datetime | None = None
