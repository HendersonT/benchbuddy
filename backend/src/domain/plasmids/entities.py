from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from src.domain.common.entities import BaseEntity


@dataclass
class Plasmid(BaseEntity):
    name: str = ""
    description: str = ""
    backbone: str = ""
    resistance: str = ""
    insert_description: str = ""
    creator: str = ""
    size_bp: int | None = None
    genbank_filename: str | None = None
    location_id: UUID | None = None
    is_archived: bool = False
    tags: list[str] = field(default_factory=list)
    lab_id: str | None = None
    status: str = "unknown"


@dataclass
class Primer(BaseEntity):
    name: str = ""
    sequence: str = ""
    description: str = ""
    melting_temp: float | None = None
    plasmid_id: UUID | None = None
    direction: str | None = None  # forward, reverse
    purpose: str = ""  # sequencing, cloning, diagnostic
