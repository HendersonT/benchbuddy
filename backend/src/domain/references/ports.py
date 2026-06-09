from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from src.domain.references.entities import Collection, Reference


class ReferenceRepository(ABC):
    @abstractmethod
    async def get_reference(self, ref_id: UUID) -> Reference | None: ...

    @abstractmethod
    async def list_references(
        self,
        search: str | None = None,
        reference_type: str | None = None,
        collection_id: UUID | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Reference], int]: ...

    @abstractmethod
    async def create_reference(self, ref: Reference) -> Reference: ...

    @abstractmethod
    async def update_reference(self, ref: Reference) -> Reference: ...

    @abstractmethod
    async def delete_reference(self, ref_id: UUID) -> None: ...

    @abstractmethod
    async def get_tags(self) -> list[str]: ...


class CollectionRepository(ABC):
    @abstractmethod
    async def get_collection(self, col_id: UUID) -> Collection | None: ...

    @abstractmethod
    async def list_collections(self, limit: int = 50) -> list[Collection]: ...

    @abstractmethod
    async def create_collection(self, col: Collection) -> Collection: ...

    @abstractmethod
    async def update_collection(self, col: Collection) -> Collection: ...

    @abstractmethod
    async def delete_collection(self, col_id: UUID) -> None: ...

    @abstractmethod
    async def add_reference_to_collection(
        self, ref_id: UUID, col_id: UUID
    ) -> None: ...

    @abstractmethod
    async def remove_reference_from_collection(
        self, ref_id: UUID, col_id: UUID
    ) -> None: ...

    @abstractmethod
    async def get_collection_references(self, col_id: UUID) -> list[Reference]: ...
