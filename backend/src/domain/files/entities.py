from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from src.domain.common.entities import BaseEntity


@dataclass
class LabFile(BaseEntity):
    filename: str = ""
    storage_path: str = ""
    file_size: int = 0
    mime_type: str = ""
    description: str = ""
    folder_id: UUID | None = None
    tags: list[str] = field(default_factory=list)
    is_archived: bool = False


@dataclass
class Folder(BaseEntity):
    name: str = ""
    parent_id: UUID | None = None
    description: str = ""
    is_archived: bool = False
