from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity


@dataclass
class Protocol(BaseEntity):
    name: str = ""
    description: str = ""
    category: str = ""  # molecular_biology, cell_culture, assay, general
    author: str = ""
    is_archived: bool = False
    current_version: int = 0


@dataclass
class ProtocolVersion(BaseEntity):
    protocol_id: UUID = field(default_factory=uuid4)
    version: int = 1
    changelog: str = ""
    created_by: str = ""


@dataclass
class ProtocolStep(BaseEntity):
    protocol_version_id: UUID = field(default_factory=uuid4)
    step_order: int = 0
    title: str = ""
    description: str = ""
    duration_minutes: int | None = None
    warnings: str = ""
    expected_materials: list[dict] = field(default_factory=list)
    expected_equipment: list[str] = field(default_factory=list)
