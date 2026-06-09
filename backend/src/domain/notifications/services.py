from __future__ import annotations

import logging
from datetime import datetime, time, timezone
from typing import TYPE_CHECKING, Any, Callable, Coroutine
from uuid import UUID, uuid4

from src.domain.notifications.entities import (
    DEFAULT_PREFERENCES,
    Notification,
    NotificationPreference,
)
from src.domain.notifications.errors import NotificationNotFoundError
from src.domain.notifications.ports import NotificationRepository

if TYPE_CHECKING:
    from src.domain.telegram.service import TelegramService

logger = logging.getLogger(__name__)


def _is_in_quiet_hours(
    start: time | None,
    end: time | None,
    now: time,
) -> bool:
    """Return True if ``now`` falls inside the [start, end) quiet-hours window.

    Server UTC throughout — no per-user TZ in this iteration (F-07-02).
    Window is inclusive of ``start`` and exclusive of ``end``. Wrap-around
    (e.g., 22:00 → 06:00) is handled.

    If either endpoint is None, or start == end, no quiet hours configured →
    returns False.
    """
    if start is None or end is None or start == end:
        return False
    if start < end:
        # Non-wrapping: 09:00 → 17:00
        return start <= now < end
    # Wrapping: 22:00 → 06:00 (crosses midnight)
    return now >= start or now < end


# Type alias for the push callback
WsPushCallback = Callable[[UUID, dict[str, Any]], Coroutine[Any, Any, None]]


class NotificationService:
    def __init__(
        self,
        repo: NotificationRepository,
        ws_push: WsPushCallback | None = None,
        telegram_service: "TelegramService | None" = None,
    ) -> None:
        self._repo = repo
        self._ws_push = ws_push
        self._telegram = telegram_service

    async def _push_ws(
        self,
        notification: Notification,
        prefs: NotificationPreference | None = None,
    ) -> None:
        """Push a notification to connected WebSocket clients.

        Skipped during the user's quiet-hours window (in-app row persists)."""
        if self._ws_push is None:
            return
        if prefs is not None and _is_in_quiet_hours(
            prefs.quiet_hours_start,
            prefs.quiet_hours_end,
            datetime.now(timezone.utc).time(),
        ):
            return
        try:
            unread_count = await self._repo.get_unread_count(notification.user_id)
            payload = {
                "type": "notification",
                "notification": {
                    "id": str(notification.id),
                    "user_id": str(notification.user_id),
                    "type": notification.type,
                    "title": notification.title,
                    "message": notification.message,
                    "channel": notification.channel,
                    "related_entity_type": notification.related_entity_type,
                    "related_entity_id": str(notification.related_entity_id) if notification.related_entity_id else None,
                    "sent_at": notification.sent_at.isoformat() if notification.sent_at else None,
                    "is_read": notification.read_at is not None,
                    "created_at": notification.created_at.isoformat() if notification.created_at else None,
                },
                "unread_count": unread_count,
            }
            await self._ws_push(notification.user_id, payload)
        except Exception:
            pass  # WebSocket push is best-effort

    async def create_notification(
        self,
        user_id: UUID,
        type: str,
        title: str,
        message: str,
        channel: str = "in_app",
        related_entity_type: str | None = None,
        related_entity_id: UUID | None = None,
    ) -> Notification | None:
        """Create a single notification for one user. Returns ``None`` when the
        user has opted out of the in_app channel for this type (F-07-04)."""
        prefs = await self._repo.get_preferences(user_id)
        type_prefs_source = (
            prefs.preferences if prefs is not None else DEFAULT_PREFERENCES
        )
        type_prefs = type_prefs_source.get(type, {})
        if not type_prefs.get("in_app", True):
            # User opted out of in_app for this type. Skip the row + WS push.
            # Telegram fan-out is implicitly skipped because it operates on the
            # created Notification — no row, no fan-out.
            return None

        now = datetime.now(timezone.utc)
        notification = Notification(
            id=uuid4(),
            user_id=user_id,
            type=type,
            title=title,
            message=message,
            channel=channel,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            sent_at=now,
            read_at=None,
            created_at=now,
            updated_at=now,
        )
        created = await self._repo.create(notification)
        await self._push_ws(created, prefs=prefs)
        await self._fan_out_telegram(created, prefs=prefs)
        return created

    async def _fan_out_telegram(
        self,
        notification: Notification,
        prefs: NotificationPreference | None = None,
    ) -> None:
        """Best-effort Telegram delivery when the user's prefs allow it.

        Skipped during the user's quiet-hours window."""
        if self._telegram is None:
            return
        try:
            if prefs is None:
                prefs = await self._repo.get_preferences(notification.user_id)
            type_prefs_source = (
                prefs.preferences if prefs is not None else DEFAULT_PREFERENCES
            )
            type_prefs = type_prefs_source.get(notification.type, {})
            if not type_prefs.get("telegram"):
                return
            if prefs is not None and _is_in_quiet_hours(
                prefs.quiet_hours_start,
                prefs.quiet_hours_end,
                datetime.now(timezone.utc).time(),
            ):
                return
            text = (
                f"{notification.title}\n\n{notification.message}"
                if notification.message
                else notification.title
            )
            await self._telegram.send_to_user(notification.user_id, text)
        except Exception:
            logger.exception(
                "Telegram fan-out failed for notification %s", notification.id,
            )

    async def list_notifications(
        self,
        user_id: UUID,
        unread_only: bool = False,
        notification_type: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> tuple[list[Notification], str | None]:
        return await self._repo.list_for_user(
            user_id=user_id,
            unread_only=unread_only,
            notification_type=notification_type,
            limit=limit,
            cursor=cursor,
        )

    async def mark_read(
        self, notification_id: UUID, user_id: UUID | None = None
    ) -> Notification:
        """Mark a notification as read. If ``user_id`` is supplied, raises
        :class:`NotificationNotFoundError` when the notification belongs to a
        different user — same response as "doesn't exist" so callers can't
        enumerate.
        """
        notification = await self._repo.get(notification_id)
        if notification is None:
            raise NotificationNotFoundError(notification_id)
        if user_id is not None and notification.user_id != user_id:
            # Don't leak existence to a non-owner.
            raise NotificationNotFoundError(notification_id)
        if notification.read_at is not None:
            return notification  # Already read — idempotent
        return await self._repo.mark_read(
            notification_id=notification_id,
            read_at=datetime.now(timezone.utc),
        )

    async def mark_all_read(self, user_id: UUID) -> int:
        return await self._repo.mark_all_read(
            user_id=user_id,
            read_at=datetime.now(timezone.utc),
        )

    async def get_unread_count(self, user_id: UUID) -> int:
        return await self._repo.get_unread_count(user_id)

    async def get_preferences(self, user_id: UUID) -> NotificationPreference:
        """Returns existing preferences or a default object (not yet persisted)."""
        prefs = await self._repo.get_preferences(user_id)
        if prefs is None:
            return NotificationPreference(
                id=uuid4(),
                user_id=user_id,
                preferences=dict(DEFAULT_PREFERENCES),
            )
        return prefs

    async def update_preferences(
        self,
        user_id: UUID,
        preferences: dict | None = None,
        quiet_hours_start=None,
        quiet_hours_end=None,
    ) -> NotificationPreference:
        """Upsert notification preferences for a user."""
        existing = await self._repo.get_preferences(user_id)
        now = datetime.now(timezone.utc)

        if existing is None:
            prefs = NotificationPreference(
                id=uuid4(),
                user_id=user_id,
                preferences=preferences if preferences is not None else dict(DEFAULT_PREFERENCES),
                quiet_hours_start=quiet_hours_start,
                quiet_hours_end=quiet_hours_end,
                created_at=now,
                updated_at=now,
            )
        else:
            prefs = existing
            if preferences is not None:
                prefs.preferences = preferences
            if quiet_hours_start is not None or quiet_hours_start == "":
                prefs.quiet_hours_start = quiet_hours_start if quiet_hours_start != "" else None
            if quiet_hours_end is not None or quiet_hours_end == "":
                prefs.quiet_hours_end = quiet_hours_end if quiet_hours_end != "" else None
            prefs.updated_at = now

        return await self._repo.upsert_preferences(prefs)

    async def notify_all(
        self,
        type: str,
        title: str,
        message: str,
        channel: str = "in_app",
        related_entity_type: str | None = None,
        related_entity_id: UUID | None = None,
    ) -> list[Notification]:
        """Create the same notification for every active user.

        Each call to create_notification already pushes via WebSocket.
        """
        user_ids = await self._repo.list_all_user_ids()
        return await self._fan_out(
            user_ids, type, title, message, channel,
            related_entity_type, related_entity_id,
        )

    async def notify_admins(
        self,
        type: str,
        title: str,
        message: str,
        channel: str = "in_app",
        related_entity_type: str | None = None,
        related_entity_id: UUID | None = None,
    ) -> list[Notification]:
        """Create the same notification for every active admin user."""
        user_ids = await self._repo.list_admin_user_ids()
        return await self._fan_out(
            user_ids, type, title, message, channel,
            related_entity_type, related_entity_id,
        )

    async def _fan_out(
        self,
        user_ids: list[UUID],
        type: str,
        title: str,
        message: str,
        channel: str,
        related_entity_type: str | None,
        related_entity_id: UUID | None,
    ) -> list[Notification]:
        results = []
        for user_id in user_ids:
            n = await self.create_notification(
                user_id=user_id,
                type=type,
                title=title,
                message=message,
                channel=channel,
                related_entity_type=related_entity_type,
                related_entity_id=related_entity_id,
            )
            if n is not None:
                results.append(n)
        return results
