from __future__ import annotations

from uuid import UUID

from src.domain.wiki.entities import (
    Backlink,
    EntityLink,
    WikiSuggestion,
    extract_wiki_links,
)
from src.domain.wiki.ports import EntityLinkRepository, EntitySearchPort


class WikiService:
    def __init__(
        self,
        search: EntitySearchPort,
        links: EntityLinkRepository,
    ) -> None:
        self._search = search
        self._links = links

    async def suggest(self, query: str, limit: int = 10) -> list[WikiSuggestion]:
        query = (query or "").strip()
        if not query:
            return []
        return await self._search.suggest(query, limit=limit)

    async def resolve(self, text: str) -> WikiSuggestion | None:
        text = (text or "").strip()
        if not text:
            return None
        return await self._search.resolve_exact(text)

    async def backlinks(self, target_type: str, target_id: UUID) -> list[Backlink]:
        return await self._links.list_backlinks(target_type, target_id)

    async def find_entity_id_by_name(
        self, type_name: str, name: str
    ) -> UUID | None:
        """Return the UUID of the first entity of *type_name* whose name
        matches *name* exactly (case-insensitive), or None if not found.

        Uses suggest() with the full name as query, then filters to exact
        name match of the requested type.
        """
        name = (name or "").strip()
        if not name or not type_name:
            return None
        hits = await self._search.suggest(name, limit=20)
        for hit in hits:
            if hit.type == type_name and hit.name.lower() == name.lower():
                return hit.id
        return None

    async def sync_links_from_markdown(
        self,
        source_type: str,
        source_id: UUID,
        markdown: str,
    ) -> list[EntityLink]:
        """Extract [[wiki-links]] from markdown and replace stored links for this source."""
        targets = extract_wiki_links(markdown)
        rows: list[EntityLink] = []
        for target_text in targets:
            hit = await self._search.resolve_exact(target_text)
            rows.append(
                EntityLink(
                    source_type=source_type,
                    source_id=source_id,
                    target_text=target_text,
                    target_type=hit.type if hit else None,
                    target_id=hit.id if hit else None,
                )
            )
        await self._links.replace_links_for_source(source_type, source_id, rows)
        return rows
