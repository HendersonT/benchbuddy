from __future__ import annotations

from datetime import datetime
from uuid import UUID

from src.domain.notifications.entities import Notification, NotificationPreference
from src.domain.notifications.ports import NotificationRepository


class InMemoryNotificationRepository(NotificationRepository):
    def __init__(self) -> None:
        self._notifications: dict[UUID, Notification] = {}
        self._preferences: dict[UUID, NotificationPreference] = {}
        self._user_ids: list[UUID] = []  # Simulates the users table
        self._admin_ids: list[UUID] = []

    def seed_users(self, user_ids: list[UUID]) -> None:
        self._user_ids = list(user_ids)

    def seed_admins(self, user_ids: list[UUID]) -> None:
        self._admin_ids = list(user_ids)
        # Admins are also regular users — keep both lists consistent
        for uid in user_ids:
            if uid not in self._user_ids:
                self._user_ids.append(uid)

    async def create(self, notification: Notification) -> Notification:
        self._notifications[notification.id] = notification
        return notification

    async def get(self, notification_id: UUID) -> Notification | None:
        return self._notifications.get(notification_id)

    async def list_for_user(
        self,
        user_id: UUID,
        unread_only: bool = False,
        notification_type: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> tuple[list[Notification], str | None]:
        items = [
            n for n in self._notifications.values()
            if n.user_id == user_id
            and (not unread_only or n.read_at is None)
            and (notification_type is None or n.type == notification_type)
        ]
        items.sort(key=lambda n: n.created_at, reverse=True)
        # Simple cursor: offset-based for testing
        offset = int(cursor) if cursor else 0
        page = items[offset : offset + limit]
        next_cursor = str(offset + limit) if offset + limit < len(items) else None
        return page, next_cursor

    async def mark_read(self, notification_id: UUID, read_at: datetime) -> Notification:
        n = self._notifications[notification_id]
        n.read_at = read_at
        return n

    async def mark_all_read(self, user_id: UUID, read_at: datetime) -> int:
        count = 0
        for n in self._notifications.values():
            if n.user_id == user_id and n.read_at is None:
                n.read_at = read_at
                count += 1
        return count

    async def get_unread_count(self, user_id: UUID) -> int:
        return sum(
            1 for n in self._notifications.values()
            if n.user_id == user_id and n.read_at is None
        )

    async def get_preferences(self, user_id: UUID) -> NotificationPreference | None:
        return self._preferences.get(user_id)

    async def upsert_preferences(
        self, preferences: NotificationPreference
    ) -> NotificationPreference:
        self._preferences[preferences.user_id] = preferences
        return preferences

    async def list_all_user_ids(self) -> list[UUID]:
        return list(self._user_ids)

    async def list_admin_user_ids(self) -> list[UUID]:
        return list(self._admin_ids)
