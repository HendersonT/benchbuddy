from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from src.domain.wiki.entities import Backlink, EntityLink, WikiSuggestion


class EntitySearchPort(ABC):
    """Searches across all linkable entity types by name."""

    @abstractmethod
    async def suggest(self, query: str, limit: int = 10) -> list[WikiSuggestion]: ...

    @abstractmethod
    async def resolve_exact(self, text: str) -> WikiSuggestion | None:
        """Resolve a [[wiki-link]] to a single entity (case-insensitive exact match).

        Returns None if no match or multiple matches across types.
        """


class EntityLinkRepository(ABC):
    @abstractmethod
    async def replace_links_for_source(
        self, source_type: str, source_id: UUID, links: list[EntityLink]
    ) -> None:
        """Replace all entity_links rows for a (source_type, source_id) atomically."""

    @abstractmethod
    async def list_outgoing(self, source_type: str, source_id: UUID) -> list[EntityLink]: ...

    @abstractmethod
    async def list_backlinks(self, target_type: str, target_id: UUID) -> list[Backlink]: ...
