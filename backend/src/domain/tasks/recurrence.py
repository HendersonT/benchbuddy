from __future__ import annotations

import calendar
from datetime import datetime, timedelta
from uuid import UUID

from src.domain.tasks.entities import (
    RECURRENCE_BIWEEKLY,
    RECURRENCE_CUSTOM_DAYS,
    RECURRENCE_DAILY,
    RECURRENCE_MONTHLY,
    RECURRENCE_NONE,
    RECURRENCE_WEEKLY,
)


def compute_next_due(
    base: datetime, kind: str, interval_days: int | None
) -> datetime | None:
    """Return the next due date after `base` for the given recurrence kind."""
    if kind == RECURRENCE_NONE:
        return None
    if kind == RECURRENCE_DAILY:
        return base + timedelta(days=1)
    if kind == RECURRENCE_WEEKLY:
        return base + timedelta(days=7)
    if kind == RECURRENCE_BIWEEKLY:
        return base + timedelta(days=14)
    if kind == RECURRENCE_MONTHLY:
        return _add_one_month(base)
    if kind == RECURRENCE_CUSTOM_DAYS:
        if interval_days is None or interval_days <= 0:
            raise ValueError("custom_days recurrence requires positive interval_days")
        return base + timedelta(days=interval_days)
    raise ValueError(f"unknown recurrence kind: {kind!r}")


def _add_one_month(base: datetime) -> datetime:
    year = base.year + (1 if base.month == 12 else 0)
    month = 1 if base.month == 12 else base.month + 1
    last_day_of_target_month = calendar.monthrange(year, month)[1]
    day = min(base.day, last_day_of_target_month)
    return base.replace(year=year, month=month, day=day)


def advance_rotation(
    rotation: list[UUID], current_index: int
) -> tuple[UUID | None, int]:
    """Return (next_assignee, new_index). Returns (None, 0) if rotation is empty."""
    if not rotation:
        return None, 0
    new_index = (current_index + 1) % len(rotation)
    return rotation[new_index], new_index
