from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID, uuid4

from src.domain.common.entities import BaseEntity


@dataclass
class Reference(BaseEntity):
    title: str = ""
    authors: str = ""
    year: int | None = None
    journal: str = ""
    doi: str = ""
    pubmed_id: str = ""
    abstract: str = ""
    reference_type: str = "paper"
    url: str = ""
    notes: str = ""
    tags: list[str] = field(default_factory=list)
    is_archived: bool = False


@dataclass
class Collection(BaseEntity):
    name: str = ""
    description: str = ""
    is_archived: bool = False


@dataclass
class ReferenceCollectionLink(BaseEntity):
    reference_id: UUID = field(default_factory=uuid4)
    collection_id: UUID = field(default_factory=uuid4)
