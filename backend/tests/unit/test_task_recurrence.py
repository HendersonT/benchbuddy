from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.domain.tasks.entities import (
    RECURRENCE_BIWEEKLY,
    RECURRENCE_CUSTOM_DAYS,
    RECURRENCE_DAILY,
    RECURRENCE_MONTHLY,
    RECURRENCE_NONE,
    RECURRENCE_WEEKLY,
)
from src.domain.tasks.recurrence import advance_rotation, compute_next_due


UTC = timezone.utc


def test_compute_next_due_returns_none_for_no_recurrence():
    base = datetime(2026, 5, 16, tzinfo=UTC)
    assert compute_next_due(base, RECURRENCE_NONE, None) is None


def test_compute_next_due_daily_adds_one_day():
    base = datetime(2026, 5, 16, 12, 0, tzinfo=UTC)
    assert compute_next_due(base, RECURRENCE_DAILY, None) == base + timedelta(days=1)


def test_compute_next_due_weekly_adds_seven_days():
    base = datetime(2026, 5, 16, tzinfo=UTC)
    assert compute_next_due(base, RECURRENCE_WEEKLY, None) == base + timedelta(days=7)


def test_compute_next_due_biweekly_adds_fourteen_days():
    base = datetime(2026, 5, 16, tzinfo=UTC)
    assert compute_next_due(base, RECURRENCE_BIWEEKLY, None) == base + timedelta(days=14)


def test_compute_next_due_monthly_advances_calendar_month():
    base = datetime(2026, 5, 16, tzinfo=UTC)
    assert compute_next_due(base, RECURRENCE_MONTHLY, None) == datetime(2026, 6, 16, tzinfo=UTC)


def test_compute_next_due_monthly_handles_end_of_month():
    base = datetime(2026, 1, 31, tzinfo=UTC)
    # February has 28 days in 2026 — clamp to last day of month
    assert compute_next_due(base, RECURRENCE_MONTHLY, None) == datetime(2026, 2, 28, tzinfo=UTC)


def test_compute_next_due_custom_days_requires_interval():
    base = datetime(2026, 5, 16, tzinfo=UTC)
    with pytest.raises(ValueError):
        compute_next_due(base, RECURRENCE_CUSTOM_DAYS, None)


def test_compute_next_due_custom_days_rejects_zero():
    base = datetime(2026, 5, 16, tzinfo=UTC)
    with pytest.raises(ValueError):
        compute_next_due(base, RECURRENCE_CUSTOM_DAYS, 0)


def test_compute_next_due_custom_days_rejects_negative():
    base = datetime(2026, 5, 16, tzinfo=UTC)
    with pytest.raises(ValueError):
        compute_next_due(base, RECURRENCE_CUSTOM_DAYS, -5)


def test_compute_next_due_custom_days_adds_interval():
    base = datetime(2026, 5, 16, tzinfo=UTC)
    assert compute_next_due(base, RECURRENCE_CUSTOM_DAYS, 10) == base + timedelta(days=10)


def test_advance_rotation_empty_returns_none():
    assert advance_rotation([], 0) == (None, 0)


def test_advance_rotation_wraps():
    a, b, c = uuid4(), uuid4(), uuid4()
    assert advance_rotation([a, b, c], 2) == (a, 0)


def test_advance_rotation_normal_advance():
    a, b, c = uuid4(), uuid4(), uuid4()
    assert advance_rotation([a, b, c], 0) == (b, 1)
