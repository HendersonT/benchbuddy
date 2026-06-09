from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity, _utcnow


@dataclass
class Chore(BaseEntity):
    name: str = ""
    description: str = ""
    category: str = ""  # cleaning, maintenance, safety, admin
    frequency: str = ""  # daily, weekly, biweekly, monthly, custom
    custom_interval_days: int | None = None
    rotation: list[str] = field(default_factory=list)
    current_assignee_index: int = 0
    is_active: bool = True
    last_completed_at: datetime | None = None
    last_completed_by: str | None = None


@dataclass
class ChoreCompletion(BaseEntity):
    chore_id: UUID = field(default_factory=uuid4)
    completed_by: str = ""
    completed_at: datetime = field(default_factory=_utcnow)
    notes: str = ""


@dataclass
class Equipment(BaseEntity):
    name: str = ""
    model: str = ""
    serial_number: str | None = None
    manufacturer: str = ""
    location_id: UUID | None = None
    status: str = "operational"  # operational, needs_maintenance, out_of_service, decommissioned
    purchase_date: datetime | None = None
    warranty_expiry: datetime | None = None
    certification_expiry: datetime | None = None
    notes: str = ""
    is_archived: bool = False


@dataclass
class MaintenanceLog(BaseEntity):
    equipment_id: UUID = field(default_factory=uuid4)
    maintenance_type: str = ""  # preventive, corrective, calibration, certification
    description: str = ""
    performed_by: str = ""
    performed_at: datetime = field(default_factory=_utcnow)
    next_due: datetime | None = None
    cost: float | None = None
    notes: str = ""
