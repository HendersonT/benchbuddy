from __future__ import annotations

from uuid import UUID

from src.domain.references.entities import Collection, Reference, ReferenceCollectionLink
from src.domain.references.ports import CollectionRepository, ReferenceRepository


class InMemoryReferenceRepository(ReferenceRepository):
    def __init__(self) -> None:
        self.references: dict[UUID, Reference] = {}

    async def get_reference(self, ref_id: UUID) -> Reference | None:
        ref = self.references.get(ref_id)
        if ref and ref.is_archived:
            return None
        return ref

    async def list_references(
        self,
        search: str | None = None,
        reference_type: str | None = None,
        collection_id: UUID | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Reference], int]:
        refs = [r for r in self.references.values() if not r.is_archived]

        if search:
            q = search.lower()
            refs = [
                r
                for r in refs
                if q in r.title.lower()
                or q in r.authors.lower()
                or q in r.doi.lower()
                or q in r.abstract.lower()
            ]

        if reference_type:
            refs = [r for r in refs if r.reference_type == reference_type]

        if tag:
            refs = [r for r in refs if tag in r.tags]

        # collection_id filtering is handled via link repo — skip here
        # (in a real impl the repo does a JOIN; in-memory we need the
        # collection repo for this, but the service doesn't pass it.)
        # We'll handle it in the test setup if needed.

        total = len(refs)
        refs = refs[offset : offset + limit]
        return refs, total

    async def create_reference(self, ref: Reference) -> Reference:
        self.references[ref.id] = ref
        return ref

    async def update_reference(self, ref: Reference) -> Reference:
        self.references[ref.id] = ref
        return ref

    async def delete_reference(self, ref_id: UUID) -> None:
        if ref_id in self.references:
            self.references[ref_id].is_archived = True

    async def get_tags(self) -> list[str]:
        all_tags: set[str] = set()
        for r in self.references.values():
            if not r.is_archived:
                all_tags.update(r.tags)
        return sorted(all_tags)


class InMemoryCollectionRepository(CollectionRepository):
    def __init__(self) -> None:
        self.collections: dict[UUID, Collection] = {}
        self.links: list[tuple[UUID, UUID]] = []  # (reference_id, collection_id)

    async def get_collection(self, col_id: UUID) -> Collection | None:
        col = self.collections.get(col_id)
        if col and col.is_archived:
            return None
        return col

    async def list_collections(self, limit: int = 50) -> list[Collection]:
        cols = [c for c in self.collections.values() if not c.is_archived]
        cols.sort(key=lambda c: c.name)
        return cols[:limit]

    async def create_collection(self, col: Collection) -> Collection:
        self.collections[col.id] = col
        return col

    async def update_collection(self, col: Collection) -> Collection:
        self.collections[col.id] = col
        return col

    async def delete_collection(self, col_id: UUID) -> None:
        if col_id in self.collections:
            self.collections[col_id].is_archived = True

    async def add_reference_to_collection(
        self, ref_id: UUID, col_id: UUID
    ) -> None:
        pair = (ref_id, col_id)
        if pair not in self.links:
            self.links.append(pair)

    async def remove_reference_from_collection(
        self, ref_id: UUID, col_id: UUID
    ) -> None:
        pair = (ref_id, col_id)
        if pair in self.links:
            self.links.remove(pair)

    async def get_collection_references(
        self, col_id: UUID
    ) -> list[Reference]:
        # This requires access to reference data — but the in-memory
        # collection repo doesn't have it. We'll inject a ref_store externally.
        ref_ids = {ref_id for ref_id, cid in self.links if cid == col_id}
        return [
            r
            for r in self._ref_store.values()
            if r.id in ref_ids and not r.is_archived
        ]

    # Helper to inject the reference store for cross-lookup
    _ref_store: dict[UUID, Reference] = {}

    def set_ref_store(self, store: dict[UUID, Reference]) -> None:
        self._ref_store = store
