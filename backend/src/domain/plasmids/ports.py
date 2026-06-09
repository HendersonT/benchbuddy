from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from src.domain.plasmids.entities import Plasmid, Primer


class PlasmidRepository(ABC):
    @abstractmethod
    async def get(self, plasmid_id: UUID) -> Plasmid | None: ...

    @abstractmethod
    async def get_by_name(self, name: str) -> Plasmid | None: ...

    @abstractmethod
    async def list(
        self,
        search: str | None = None,
        resistance: str | None = None,
        status: str | None = None,
        include_archived: bool = False,
        limit: int = 50,
        page: int = 1,
        sort_by: str = "lab_id",
        sort_dir: str = "asc",
        exclude_tag: str | None = None,
    ) -> tuple[list[Plasmid], int]: ...

    @abstractmethod
    async def create(self, plasmid: Plasmid) -> Plasmid: ...

    @abstractmethod
    async def update(self, plasmid: Plasmid) -> Plasmid: ...

    @abstractmethod
    async def get_primers_for_plasmid(self, plasmid_id: UUID) -> list[Primer]: ...


class SequenceFileStore(ABC):
    @abstractmethod
    async def store(self, plasmid_name: str, genbank_content: str) -> str: ...

    @abstractmethod
    async def retrieve(self, filename: str) -> str | None: ...

    @abstractmethod
    async def list_files(self) -> list[str]: ...

    @abstractmethod
    async def delete(self, filename: str) -> None: ...


class PrimerRepository(ABC):
    @abstractmethod
    async def get_primer(self, primer_id: UUID) -> Primer | None: ...

    @abstractmethod
    async def list_primers(
        self, search: str | None = None, plasmid_id: UUID | None = None, limit: int = 50,
    ) -> list[Primer]: ...

    @abstractmethod
    async def create_primer(self, primer: Primer) -> Primer: ...

    @abstractmethod
    async def update_primer(self, primer: Primer) -> Primer: ...
