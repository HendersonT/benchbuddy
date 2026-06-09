from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from src.domain.common.entities import _utcnow

# Entity types we know how to resolve. The strings are stable identifiers used
# in URLs, in entity_links rows, and in the frontend resolver — keep them short
# and url-friendly.
KNOWN_ENTITY_TYPES = (
    "plasmid",
    "part",
    "protocol",
    "person",
    "project",
    "experiment",
    "journal",
    "file",
    "equipment",
    "supplier",
    "primer",
    "location",
    "reference",
    "collection",
    "order",
    "purchase_order",
    "chore",
    "checklist",
    "calendar_event",
    "task",
)


@dataclass
class EntityLink:
    """A parsed [[wiki-link]] from one entity's markdown to another."""

    id: UUID = field(default_factory=uuid4)
    source_type: str = ""
    source_id: UUID = field(default_factory=uuid4)
    target_type: str | None = None  # None => unresolved
    target_id: UUID | None = None
    target_text: str = ""
    created_at: datetime = field(default_factory=_utcnow)


@dataclass(frozen=True)
class WikiSuggestion:
    """A search hit returned by the resolver."""

    type: str
    id: UUID
    name: str
    subtitle: str = ""  # Optional disambiguator (e.g., IPN, lot)


@dataclass(frozen=True)
class Backlink:
    """An incoming wiki-link from another entity."""

    source_type: str
    source_id: UUID
    source_name: str
    target_text: str


# [[Page Name]] or [[Page Name|display label]] — we use only the page name.
WIKI_LINK_RE = re.compile(r"\[\[([^\[\]\n|]+?)(?:\|[^\[\]\n]+)?\]\]")

# Match the API surface (`/wiki/suggestions?q=...` caps at 200 chars) so the
# parser can't generate target_text rows beyond what the resolver could
# ever match.
_MAX_TARGET_LEN = 200


def extract_wiki_links(text: str) -> list[str]:
    """Return ordered, de-duplicated link targets parsed from markdown."""
    if not text:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for match in WIKI_LINK_RE.finditer(text):
        target = match.group(1).strip()
        if not target or len(target) > _MAX_TARGET_LEN:
            continue
        key = target.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(target)
    return out
