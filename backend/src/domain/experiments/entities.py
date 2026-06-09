from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity, _utcnow


@dataclass
class Experiment(BaseEntity):
    title: str = ""
    date: datetime = field(default_factory=_utcnow)
    experimenter: str = ""
    protocol_version_id: UUID | None = None
    project_id: UUID | None = None
    status: str = "in_progress"  # in_progress, completed, failed, abandoned
    notes: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass
class ExperimentMaterial(BaseEntity):
    experiment_id: UUID = field(default_factory=uuid4)
    part_id: UUID = field(default_factory=uuid4)
    stock_item_id: UUID | None = None
    planned_quantity: float = 0
    actual_quantity: float = 0
    unit: str = "each"
    lot_number: str | None = None
    notes: str = ""


@dataclass
class ExperimentResult(BaseEntity):
    experiment_id: UUID = field(default_factory=uuid4)
    result_type: str = ""  # gel_image, flow_plot, measurement, text_note
    title: str = ""
    description: str = ""
    file_path: str | None = None
    data: dict | None = None
