from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from src.domain.protocols.entities import Protocol, ProtocolStep, ProtocolVersion


class ProtocolRepository(ABC):
    @abstractmethod
    async def get(self, protocol_id: UUID) -> Protocol | None: ...

    @abstractmethod
    async def list(
        self,
        category: str | None = None,
        search: str | None = None,
        author: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Protocol], str | None]: ...

    @abstractmethod
    async def create(self, protocol: Protocol) -> Protocol: ...

    @abstractmethod
    async def update(self, protocol: Protocol) -> Protocol: ...

    @abstractmethod
    async def get_version(self, version_id: UUID) -> ProtocolVersion | None: ...

    @abstractmethod
    async def get_versions(self, protocol_id: UUID) -> list[ProtocolVersion]: ...

    @abstractmethod
    async def create_version(
        self, version: ProtocolVersion, steps: list[ProtocolStep],
    ) -> ProtocolVersion: ...

    @abstractmethod
    async def get_steps(self, version_id: UUID) -> list[ProtocolStep]: ...

    @abstractmethod
    async def get_latest_version(self, protocol_id: UUID) -> ProtocolVersion | None: ...
