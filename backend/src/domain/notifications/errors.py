from __future__ import annotations

from uuid import UUID


class NotificationNotFoundError(Exception):
    def __init__(self, notification_id: UUID) -> None:
        super().__init__(f"Notification {notification_id} not found")
        self.notification_id = notification_id


class NotificationPreferenceNotFoundError(Exception):
    def __init__(self, user_id: UUID) -> None:
        super().__init__(f"Notification preferences for user {user_id} not found")
        self.user_id = user_id
