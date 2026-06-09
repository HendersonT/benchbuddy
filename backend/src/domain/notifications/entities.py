from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time
from uuid import UUID, uuid4


@dataclass
class Notification:
    id: UUID = field(default_factory=uuid4)
    user_id: UUID = field(default_factory=uuid4)
    type: str = ""
    # Known types (see DEFAULT_PREFERENCES below for the canonical list):
    # "order_status" | "chore_reminder" | "experiment_milestone" | "low_stock" | "system"
    # | "task_assigned" | "task_due_soon" | "task_overdue" | "task_mention"
    title: str = ""
    message: str = ""
    channel: str = "in_app"
    # "in_app" | "telegram" | "sms"
    related_entity_type: str | None = None
    # "order_request" | "chore" | "experiment" | "part" | None
    related_entity_id: UUID | None = None
    sent_at: datetime = field(default_factory=datetime.utcnow)
    read_at: datetime | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    created_by: str | None = None
    updated_by: str | None = None

    @property
    def is_read(self) -> bool:
        return self.read_at is not None


# Default per-type channel settings applied when no preferences exist for a user.
# Telegram defaults to opt-in (False) for every type: binding Telegram for one
# notification type must not silently enroll the user in every other type.
DEFAULT_PREFERENCES: dict[str, dict[str, bool]] = {
    "order_status":         {"in_app": True, "telegram": False, "sms": False},
    "chore_reminder":       {"in_app": True, "telegram": False, "sms": False},
    "experiment_milestone": {"in_app": True, "telegram": False, "sms": False},
    "low_stock":            {"in_app": True, "telegram": False, "sms": False},
    "system":               {"in_app": True, "telegram": False, "sms": False},
    "task_assigned":        {"in_app": True, "telegram": False, "sms": False},
    "task_due_soon":        {"in_app": True, "telegram": False, "sms": False},
    "task_overdue":         {"in_app": True, "telegram": False, "sms": False},
    "task_mention":         {"in_app": True, "telegram": False, "sms": False},
}


@dataclass
class NotificationPreference:
    id: UUID = field(default_factory=uuid4)
    user_id: UUID = field(default_factory=uuid4)
    preferences: dict = field(default_factory=lambda: dict(DEFAULT_PREFERENCES))
    # Nested dict: {type: {channel: bool}}
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    created_by: str | None = None
    updated_by: str | None = None
