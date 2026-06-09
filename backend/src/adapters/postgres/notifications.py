from __future__ import annotations

from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import notifications, notification_preferences, users
from src.domain.notifications.entities import Notification, NotificationPreference
from src.domain.notifications.ports import NotificationRepository


def _row_to_notification(row) -> Notification:
    return Notification(
        id=row.id,
        user_id=row.user_id,
        type=row.type,
        title=row.title,
        message=row.message,
        channel=row.channel,
        related_entity_type=row.related_entity_type,
        related_entity_id=row.related_entity_id,
        sent_at=row.sent_at,
        read_at=row.read_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
        created_by=row.created_by,
        updated_by=row.updated_by,
    )


def _row_to_preference(row) -> NotificationPreference:
    return NotificationPreference(
        id=row.id,
        user_id=row.user_id,
        preferences=row.preferences or {},
        quiet_hours_start=row.quiet_hours_start,
        quiet_hours_end=row.quiet_hours_end,
        created_at=row.created_at,
        updated_at=row.updated_at,
        created_by=row.created_by,
        updated_by=row.updated_by,
    )


class PostgresNotificationRepository(NotificationRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def create(self, notification: Notification) -> Notification:
        async with self._engine.begin() as conn:
            await conn.execute(
                notifications.insert().values(
                    id=notification.id,
                    user_id=notification.user_id,
                    type=notification.type,
                    title=notification.title,
                    message=notification.message,
                    channel=notification.channel,
                    related_entity_type=notification.related_entity_type,
                    related_entity_id=notification.related_entity_id,
                    sent_at=notification.sent_at,
                    read_at=notification.read_at,
                    created_at=notification.created_at,
                    updated_at=notification.updated_at,
                    created_by=notification.created_by,
                    updated_by=notification.updated_by,
                )
            )
        return notification

    async def get(self, notification_id: UUID) -> Notification | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                notifications.select().where(notifications.c.id == notification_id)
            )
            row = result.fetchone()
        return _row_to_notification(row) if row else None

    async def list_for_user(
        self,
        user_id: UUID,
        unread_only: bool = False,
        notification_type: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> tuple[list[Notification], str | None]:
        query = (
            notifications.select()
            .where(notifications.c.user_id == user_id)
            .order_by(notifications.c.created_at.desc())
            .limit(limit + 1)
        )
        if unread_only:
            query = query.where(notifications.c.read_at.is_(None))
        if notification_type:
            query = query.where(notifications.c.type == notification_type)
        if cursor:
            # cursor = ISO timestamp of last item's created_at
            query = query.where(
                notifications.c.created_at < datetime.fromisoformat(cursor)
            )

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        items = [_row_to_notification(r) for r in rows[:limit]]
        next_cursor = rows[limit - 1].created_at.isoformat() if len(rows) > limit else None
        return items, next_cursor

    async def mark_read(self, notification_id: UUID, read_at: datetime) -> Notification:
        async with self._engine.begin() as conn:
            await conn.execute(
                notifications.update()
                .where(notifications.c.id == notification_id)
                .values(read_at=read_at, updated_at=read_at)
            )
        updated = await self.get(notification_id)
        return updated  # type: ignore[return-value]

    async def mark_all_read(self, user_id: UUID, read_at: datetime) -> int:
        async with self._engine.begin() as conn:
            result = await conn.execute(
                notifications.update()
                .where(
                    notifications.c.user_id == user_id,
                    notifications.c.read_at.is_(None),
                )
                .values(read_at=read_at, updated_at=read_at)
            )
        return result.rowcount

    async def get_unread_count(self, user_id: UUID) -> int:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(sa.func.count())
                .select_from(notifications)
                .where(
                    notifications.c.user_id == user_id,
                    notifications.c.read_at.is_(None),
                )
            )
        return result.scalar() or 0

    async def get_preferences(self, user_id: UUID) -> NotificationPreference | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                notification_preferences.select().where(
                    notification_preferences.c.user_id == user_id
                )
            )
            row = result.fetchone()
        return _row_to_preference(row) if row else None

    async def upsert_preferences(
        self, preferences: NotificationPreference
    ) -> NotificationPreference:
        async with self._engine.begin() as conn:
            stmt = (
                pg_insert(notification_preferences)
                .values(
                    id=preferences.id,
                    user_id=preferences.user_id,
                    preferences=preferences.preferences,
                    quiet_hours_start=preferences.quiet_hours_start,
                    quiet_hours_end=preferences.quiet_hours_end,
                    created_at=preferences.created_at,
                    updated_at=preferences.updated_at,
                    created_by=preferences.created_by,
                    updated_by=preferences.updated_by,
                )
                .on_conflict_do_update(
                    index_elements=["user_id"],
                    set_={
                        "preferences": preferences.preferences,
                        "quiet_hours_start": preferences.quiet_hours_start,
                        "quiet_hours_end": preferences.quiet_hours_end,
                        "updated_at": preferences.updated_at,
                    },
                )
            )
            await conn.execute(stmt)
        return preferences

    async def list_all_user_ids(self) -> list[UUID]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(users.c.id).where(users.c.is_active == True)  # noqa: E712
            )
            rows = result.fetchall()
        return [row.id for row in rows]

    async def list_admin_user_ids(self) -> list[UUID]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(users.c.id).where(
                    sa.and_(
                        users.c.is_active == True,  # noqa: E712
                        users.c.role == "admin",
                    )
                )
            )
            rows = result.fetchall()
        return [row.id for row in rows]
