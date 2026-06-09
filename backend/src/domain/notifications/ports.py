from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from src.domain.notifications.entities import Notification, NotificationPreference


class NotificationRepository(ABC):

    @abstractmethod
    async def create(self, notification: Notification) -> Notification: ...

    @abstractmethod
    async def get(self, notification_id: UUID) -> Notification | None: ...

    @abstractmethod
    async def list_for_user(
        self,
        user_id: UUID,
        unread_only: bool = False,
        notification_type: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> tuple[list[Notification], str | None]:
        """Returns (notifications, next_cursor). next_cursor is None when no more pages."""
        ...

    @abstractmethod
    async def mark_read(self, notification_id: UUID, read_at: datetime) -> Notification: ...

    @abstractmethod
    async def mark_all_read(self, user_id: UUID, read_at: datetime) -> int:
        """Marks all unread notifications for user as read. Returns count updated."""
        ...

    @abstractmethod
    async def get_unread_count(self, user_id: UUID) -> int: ...

    @abstractmethod
    async def get_preferences(self, user_id: UUID) -> NotificationPreference | None: ...

    @abstractmethod
    async def upsert_preferences(
        self, preferences: NotificationPreference
    ) -> NotificationPreference: ...

    @abstractmethod
    async def list_all_user_ids(self) -> list[UUID]:
        """Returns all active user IDs. Used for notify_all."""
        ...

    @abstractmethod
    async def list_admin_user_ids(self) -> list[UUID]:
        """Returns all active admin user IDs. Used for notify_admins."""
        ...
