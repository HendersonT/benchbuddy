from __future__ import annotations

"""Unit tests for NotificationPreferenceUpdate schema validation.

F-07-08: quiet_hours_start / quiet_hours_end must be validated at the
schema level so invalid inputs yield 422 (not 500).
"""

import pytest
from datetime import time
from pydantic import ValidationError

from src.api.schemas import NotificationPreferenceUpdate


# ---------------------------------------------------------------------------
# Acceptance cases — these should all be valid
# ---------------------------------------------------------------------------


def test_none_is_accepted_for_quiet_hours_start():
    m = NotificationPreferenceUpdate(quiet_hours_start=None)
    assert m.quiet_hours_start is None


def test_none_is_accepted_for_quiet_hours_end():
    m = NotificationPreferenceUpdate(quiet_hours_end=None)
    assert m.quiet_hours_end is None


def test_midnight_string_accepted():
    m = NotificationPreferenceUpdate(quiet_hours_start="00:00")
    assert m.quiet_hours_start == time(0, 0)


def test_last_valid_minute_accepted():
    m = NotificationPreferenceUpdate(quiet_hours_start="23:59")
    assert m.quiet_hours_start == time(23, 59)


def test_mid_day_time_accepted():
    m = NotificationPreferenceUpdate(quiet_hours_start="08:30")
    assert m.quiet_hours_start == time(8, 30)


def test_both_fields_none_is_accepted():
    m = NotificationPreferenceUpdate(quiet_hours_start=None, quiet_hours_end=None)
    assert m.quiet_hours_start is None
    assert m.quiet_hours_end is None


def test_valid_end_field():
    m = NotificationPreferenceUpdate(quiet_hours_end="22:00")
    assert m.quiet_hours_end == time(22, 0)


# ---------------------------------------------------------------------------
# Rejection cases — these must raise ValidationError (422), not ValueError (500)
# ---------------------------------------------------------------------------


def test_hour_25_rejected():
    with pytest.raises(ValidationError):
        NotificationPreferenceUpdate(quiet_hours_start="25:00")


def test_minute_60_rejected():
    with pytest.raises(ValidationError):
        NotificationPreferenceUpdate(quiet_hours_start="12:60")


def test_hour_24_rejected():
    """24:00 is out of range for datetime.time (max hour is 23)."""
    with pytest.raises(ValidationError):
        NotificationPreferenceUpdate(quiet_hours_start="24:00")


def test_combined_out_of_range_rejected():
    with pytest.raises(ValidationError):
        NotificationPreferenceUpdate(quiet_hours_start="25:99")


def test_non_numeric_rejected():
    with pytest.raises(ValidationError):
        NotificationPreferenceUpdate(quiet_hours_start="abc")


def test_empty_string_rejected():
    with pytest.raises(ValidationError):
        NotificationPreferenceUpdate(quiet_hours_start="")


def test_missing_colon_rejected():
    with pytest.raises(ValidationError):
        NotificationPreferenceUpdate(quiet_hours_start="0800")


def test_end_field_out_of_range_rejected():
    with pytest.raises(ValidationError):
        NotificationPreferenceUpdate(quiet_hours_end="25:99")
