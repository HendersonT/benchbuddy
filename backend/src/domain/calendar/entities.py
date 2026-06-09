from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity, _utcnow

# Stored native event types. Derived occurrences use their source name as the
# type (e.g. "chore", "milestone", "experiment", "equipment_cert",
# "equipment_warranty") so the UI can filter both kinds with one set of toggles.
NATIVE_EVENT_TYPES = (
    "vacation",
    "meeting",
    "experiment_planned",
    "training",
    "conference",
    "maintenance_planned",
    "general",
)

DERIVED_SOURCES = (
    "native",
    "chore",
    "milestone",
    "experiment",
    "equipment_cert",
    "equipment_warranty",
)


@dataclass
class CalendarEvent(BaseEntity):
    """A user-scheduled calendar entry (vacations, meetings, planned work)."""

    title: str = ""
    description: str = ""
    start_at: datetime = field(default_factory=_utcnow)
    end_at: datetime | None = None
    all_day: bool = False
    event_type: str = "general"
    tags: list[str] = field(default_factory=list)
    owner: str = ""
    attendees: list[str] = field(default_factory=list)
    project_id: UUID | None = None
    experiment_id: UUID | None = None
    milestone_id: UUID | None = None
    location_id: UUID | None = None
    notes: str = ""
    is_cancelled: bool = False


@dataclass(frozen=True)
class CalendarOccurrence:
    """Unified view item — either a native event or a derived item from
    another module (chore due, milestone deadline, experiment date,
    equipment cert/warranty expiry)."""

    id: str  # Native: stringified event UUID. Derived: "<source>:<source_id>"
    title: str
    start_at: datetime
    end_at: datetime | None
    all_day: bool
    event_type: str
    source: str  # one of DERIVED_SOURCES
    source_id: UUID | None = None  # The originating entity id for derived items
    tags: tuple[str, ...] = ()
    owner: str = ""
    attendees: tuple[str, ...] = ()
    description: str = ""
    project_id: UUID | None = None
    experiment_id: UUID | None = None
    milestone_id: UUID | None = None
    location_id: UUID | None = None
    is_cancelled: bool = False
