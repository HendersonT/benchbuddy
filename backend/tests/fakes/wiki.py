from __future__ import annotations

from uuid import UUID

from src.domain.wiki.entities import Backlink, EntityLink, WikiSuggestion
from src.domain.wiki.ports import EntityLinkRepository, EntitySearchPort


class FakeEntitySearch(EntitySearchPort):
    def __init__(self, entities: list[WikiSuggestion] | None = None) -> None:
        # Caller-provided list of entities, in priority order. resolve_exact
        # returns the first case-insensitive match.
        self.entities = list(entities or [])

    async def suggest(self, query: str, limit: int = 10) -> list[WikiSuggestion]:
        q = query.strip().lower()
        if not q:
            return []
        hits = [e for e in self.entities if q in e.name.lower()]

        def rank(e: WikiSuggestion) -> tuple[int, int, int]:
            name = e.name.lower()
            return (
                0 if name == q else 1,
                0 if name.startswith(q) else 1,
                len(name),
            )

        hits.sort(key=rank)
        return hits[:limit]

    async def resolve_exact(self, text: str) -> WikiSuggestion | None:
        t = text.strip().lower()
        for e in self.entities:
            if e.name.lower() == t:
                return e
        return None


class FakeEntityLinkRepository(EntityLinkRepository):
    def __init__(self) -> None:
        self.links: list[EntityLink] = []

    async def replace_links_for_source(
        self, source_type: str, source_id: UUID, links: list[EntityLink]
    ) -> None:
        self.links = [
            l
            for l in self.links
            if not (l.source_type == source_type and l.source_id == source_id)
        ]
        self.links.extend(links)

    async def list_outgoing(
        self, source_type: str, source_id: UUID
    ) -> list[EntityLink]:
        return [
            l
            for l in self.links
            if l.source_type == source_type and l.source_id == source_id
        ]

    async def list_backlinks(
        self, target_type: str, target_id: UUID
    ) -> list[Backlink]:
        return [
            Backlink(
                source_type=l.source_type,
                source_id=l.source_id,
                source_name=str(l.source_id),
                target_text=l.target_text,
            )
            for l in self.links
            if l.target_type == target_type and l.target_id == target_id
        ]
