from __future__ import annotations

from datetime import datetime, time as dt_time, timezone
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from src.domain.notifications.entities import (
    DEFAULT_PREFERENCES,
    NotificationPreference,
)
from src.domain.notifications.services import (
    NotificationService,
    _is_in_quiet_hours,
)
from tests.fakes.notifications import InMemoryNotificationRepository


def test_default_preferences_telegram_off_for_every_type() -> None:
    """Telegram is opt-in: every type's default for the telegram channel must be False.

    Privacy: a user who bound Telegram for one notification type shouldn't be
    silently enrolled in every other default-true type.
    """
    for type_name, channels in DEFAULT_PREFERENCES.items():
        assert channels.get("telegram") is False, (
            f"DEFAULT_PREFERENCES[{type_name!r}]['telegram'] must default to False; "
            f"got {channels.get('telegram')!r}"
        )


def test_default_preferences_in_app_on_for_every_type() -> None:
    """In-app remains on-by-default for every type."""
    for type_name, channels in DEFAULT_PREFERENCES.items():
        assert channels.get("in_app") is True, (
            f"DEFAULT_PREFERENCES[{type_name!r}]['in_app'] must default to True; "
            f"got {channels.get('in_app')!r}"
        )


def test_default_preferences_includes_task_types() -> None:
    """Task notification types must be present so F-07-04 has something to look up."""
    for required in ("task_assigned", "task_due_soon", "task_overdue", "task_mention"):
        assert required in DEFAULT_PREFERENCES, (
            f"DEFAULT_PREFERENCES is missing required key {required!r}"
        )


def test_default_preferences_sms_off_for_every_type():
    """SMS channel was dropped during Phase 4 — every type must default to False."""
    for type_name, channels in DEFAULT_PREFERENCES.items():
        assert channels.get("sms") is False, (
            f"{type_name}: sms should default to False, got {channels.get('sms')!r}"
        )


@pytest.mark.asyncio
async def test_create_notification_suppressed_when_in_app_disabled():
    """F-07-04: If the user has in_app=False for a type, create_notification
    must return None and not persist a row."""
    repo = InMemoryNotificationRepository()
    user_id = uuid4()
    now = datetime.now(timezone.utc)
    prefs = NotificationPreference(
        id=uuid4(),
        user_id=user_id,
        preferences={"task_assigned": {"in_app": False, "telegram": False, "sms": False}},
        created_at=now,
        updated_at=now,
    )
    await repo.upsert_preferences(prefs)
    svc = NotificationService(repo)

    result = await svc.create_notification(
        user_id=user_id,
        type="task_assigned",
        title="Test",
        message="msg",
    )

    assert result is None
    items, _ = await repo.list_for_user(user_id)
    assert items == []


@pytest.mark.asyncio
async def test_create_notification_persists_when_in_app_enabled():
    """Default path — in_app=True (default) means the row gets created."""
    repo = InMemoryNotificationRepository()
    user_id = uuid4()
    svc = NotificationService(repo)

    result = await svc.create_notification(
        user_id=user_id,
        type="task_assigned",
        title="Test",
        message="msg",
    )

    assert result is not None
    assert result.title == "Test"
    items, _ = await repo.list_for_user(user_id)
    assert len(items) == 1


# ---------------------------------------------------------------------------
# F-07-02: quiet-hours helper (_is_in_quiet_hours) — pure-function tests
# ---------------------------------------------------------------------------


def test_quiet_hours_none_means_never_quiet():
    """No prefs configured -> never quiet."""
    assert _is_in_quiet_hours(None, None, dt_time(3, 0)) is False
    assert _is_in_quiet_hours(dt_time(22, 0), None, dt_time(3, 0)) is False
    assert _is_in_quiet_hours(None, dt_time(6, 0), dt_time(3, 0)) is False


def test_quiet_hours_inside_wrapping_window_returns_true():
    """22:00 -> 06:00, now is 03:00 -> quiet."""
    assert _is_in_quiet_hours(dt_time(22, 0), dt_time(6, 0), dt_time(3, 0)) is True


def test_quiet_hours_outside_wrapping_window_returns_false():
    """22:00 -> 06:00, now is 14:00 -> not quiet."""
    assert _is_in_quiet_hours(dt_time(22, 0), dt_time(6, 0), dt_time(14, 0)) is False


def test_quiet_hours_non_wrapping_window():
    """09:00 -> 17:00 (daytime quiet, unusual but valid), now is 10:00 -> quiet."""
    assert _is_in_quiet_hours(dt_time(9, 0), dt_time(17, 0), dt_time(10, 0)) is True
    assert _is_in_quiet_hours(dt_time(9, 0), dt_time(17, 0), dt_time(20, 0)) is False


def test_quiet_hours_edge_at_start_inclusive():
    """22:00 -> 06:00, now is exactly 22:00 -> quiet (inclusive start)."""
    assert _is_in_quiet_hours(dt_time(22, 0), dt_time(6, 0), dt_time(22, 0)) is True


def test_quiet_hours_edge_at_end_exclusive():
    """22:00 -> 06:00, now is exactly 06:00 -> not quiet (exclusive end)."""
    assert _is_in_quiet_hours(dt_time(22, 0), dt_time(6, 0), dt_time(6, 0)) is False


def test_quiet_hours_zero_width_window_returns_false():
    """22:00 -> 22:00 means no quiet hours configured (start == end)."""
    assert _is_in_quiet_hours(dt_time(22, 0), dt_time(22, 0), dt_time(22, 0)) is False


@pytest.mark.asyncio
async def test_create_notification_skips_ws_push_in_quiet_hours():
    """During quiet hours the in_app row still persists but WS push is skipped."""
    repo = InMemoryNotificationRepository()
    user_id = uuid4()
    now = datetime.now(timezone.utc)
    # Window covers any time the test runs
    prefs = NotificationPreference(
        id=uuid4(),
        user_id=user_id,
        preferences=dict(DEFAULT_PREFERENCES),
        quiet_hours_start=dt_time(0, 0),
        quiet_hours_end=dt_time(23, 59),
        created_at=now,
        updated_at=now,
    )
    await repo.upsert_preferences(prefs)

    ws_push = AsyncMock()
    svc = NotificationService(repo, ws_push=ws_push)
    result = await svc.create_notification(
        user_id=user_id,
        type="task_assigned",
        title="Test",
        message="msg",
    )

    assert result is not None  # row persisted
    ws_push.assert_not_called()  # no live push
