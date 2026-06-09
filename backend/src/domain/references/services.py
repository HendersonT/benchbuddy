from __future__ import annotations

from uuid import UUID

from src.domain.references.entities import Collection, Reference
from src.domain.references.errors import CollectionNotFoundError, ReferenceNotFoundError
from src.domain.references.ports import CollectionRepository, ReferenceRepository


class ReferenceService:
    def __init__(
        self,
        ref_repo: ReferenceRepository,
        collection_repo: CollectionRepository,
    ) -> None:
        self._ref_repo = ref_repo
        self._collection_repo = collection_repo

    # ------------------------------------------------------------------
    # References
    # ------------------------------------------------------------------

    async def get_reference(self, ref_id: UUID) -> Reference | None:
        return await self._ref_repo.get_reference(ref_id)

    async def list_references(
        self,
        search: str | None = None,
        reference_type: str | None = None,
        collection_id: UUID | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Reference], int]:
        return await self._ref_repo.list_references(
            search=search,
            reference_type=reference_type,
            collection_id=collection_id,
            tag=tag,
            limit=limit,
            offset=offset,
        )

    async def create_reference(self, ref: Reference) -> Reference:
        return await self._ref_repo.create_reference(ref)

    async def update_reference(self, ref_id: UUID, **fields) -> Reference:
        existing = await self._ref_repo.get_reference(ref_id)
        if existing is None:
            raise ReferenceNotFoundError()
        for key, value in fields.items():
            if value is not None and hasattr(existing, key):
                setattr(existing, key, value)
        return await self._ref_repo.update_reference(existing)

    async def delete_reference(self, ref_id: UUID) -> None:
        existing = await self._ref_repo.get_reference(ref_id)
        if existing is None:
            raise ReferenceNotFoundError()
        await self._ref_repo.delete_reference(ref_id)

    async def get_all_tags(self) -> list[str]:
        return await self._ref_repo.get_tags()

    # ------------------------------------------------------------------
    # Collections
    # ------------------------------------------------------------------

    async def get_collection(self, col_id: UUID) -> Collection | None:
        return await self._collection_repo.get_collection(col_id)

    async def list_collections(self, limit: int = 50) -> list[Collection]:
        return await self._collection_repo.list_collections(limit=limit)

    async def create_collection(self, col: Collection) -> Collection:
        return await self._collection_repo.create_collection(col)

    async def update_collection(self, col_id: UUID, **fields) -> Collection:
        existing = await self._collection_repo.get_collection(col_id)
        if existing is None:
            raise CollectionNotFoundError()
        for key, value in fields.items():
            if value is not None and hasattr(existing, key):
                setattr(existing, key, value)
        return await self._collection_repo.update_collection(existing)

    async def delete_collection(self, col_id: UUID) -> None:
        existing = await self._collection_repo.get_collection(col_id)
        if existing is None:
            raise CollectionNotFoundError()
        await self._collection_repo.delete_collection(col_id)

    async def add_to_collection(self, ref_id: UUID, col_id: UUID) -> None:
        ref = await self._ref_repo.get_reference(ref_id)
        if ref is None:
            raise ReferenceNotFoundError()
        col = await self._collection_repo.get_collection(col_id)
        if col is None:
            raise CollectionNotFoundError()
        await self._collection_repo.add_reference_to_collection(ref_id, col_id)

    async def remove_from_collection(self, ref_id: UUID, col_id: UUID) -> None:
        await self._collection_repo.remove_reference_from_collection(ref_id, col_id)

    async def get_collection_references(self, col_id: UUID) -> list[Reference]:
        col = await self._collection_repo.get_collection(col_id)
        if col is None:
            raise CollectionNotFoundError()
        return await self._collection_repo.get_collection_references(col_id)
