from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from src.domain.protocols.entities import Protocol, ProtocolStep, ProtocolVersion
from src.domain.protocols.errors import ProtocolNotFoundError, ProtocolVersionNotFoundError
from src.domain.protocols.ports import ProtocolRepository


class ProtocolService:
    def __init__(self, repo: ProtocolRepository):
        self._repo = repo

    async def create_protocol(
        self,
        name: str,
        category: str,
        author: str,
        steps: list[dict],
        description: str = "",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> Protocol:
        protocol = Protocol(
            name=name,
            description=description,
            category=category,
            author=author,
            current_version=1,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        protocol = await self._repo.create(protocol)

        version = ProtocolVersion(
            protocol_id=protocol.id,
            version=1,
            changelog="Initial version",
            created_by=author,
        )
        step_entities = [
            ProtocolStep(
                protocol_version_id=version.id,
                step_order=s.get("step_order", i + 1),
                title=s.get("title", ""),
                description=s.get("description", ""),
                duration_minutes=s.get("duration_minutes"),
                warnings=s.get("warnings", ""),
                expected_materials=s.get("expected_materials", []),
                expected_equipment=s.get("expected_equipment", []),
            )
            for i, s in enumerate(steps)
        ]
        await self._repo.create_version(version, step_entities)

        return protocol

    async def update_protocol(
        self,
        protocol_id: UUID,
        changelog: str,
        steps: list[dict],
        updated_by: str,
    ) -> Protocol:
        protocol = await self._repo.get(protocol_id)
        if protocol is None:
            raise ProtocolNotFoundError(protocol_id)

        new_version_number = protocol.current_version + 1
        protocol.current_version = new_version_number
        protocol.updated_at = datetime.now(timezone.utc)
        protocol.updated_by = updated_by
        await self._repo.update(protocol)

        version = ProtocolVersion(
            protocol_id=protocol.id,
            version=new_version_number,
            changelog=changelog,
            created_by=updated_by,
        )
        step_entities = [
            ProtocolStep(
                protocol_version_id=version.id,
                step_order=s.get("step_order", i + 1),
                title=s.get("title", ""),
                description=s.get("description", ""),
                duration_minutes=s.get("duration_minutes"),
                warnings=s.get("warnings", ""),
                expected_materials=s.get("expected_materials", []),
                expected_equipment=s.get("expected_equipment", []),
            )
            for i, s in enumerate(steps)
        ]
        await self._repo.create_version(version, step_entities)

        return protocol

    async def get_protocol_with_steps(
        self,
        protocol_id: UUID,
        version_id: UUID | None = None,
    ) -> tuple[Protocol, ProtocolVersion, list[ProtocolStep]]:
        protocol = await self._repo.get(protocol_id)
        if protocol is None:
            raise ProtocolNotFoundError(protocol_id)

        if version_id is not None:
            version = await self._repo.get_version(version_id)
            if version is None or version.protocol_id != protocol_id:
                raise ProtocolVersionNotFoundError(version_id)
        else:
            version = await self._repo.get_latest_version(protocol_id)
            if version is None:
                raise ProtocolVersionNotFoundError(protocol_id)

        steps = await self._repo.get_steps(version.id)
        return protocol, version, steps

    async def archive_protocol(
        self, protocol_id: UUID, updated_by: str | None = None
    ) -> Protocol:
        protocol = await self._repo.get(protocol_id)
        if protocol is None:
            raise ProtocolNotFoundError(protocol_id)

        protocol.is_archived = True
        protocol.updated_at = datetime.now(timezone.utc)
        if updated_by is not None:
            protocol.updated_by = updated_by
        return await self._repo.update(protocol)

    # ------------------------------------------------------------------
    # Read operations — delegate to repo
    # ------------------------------------------------------------------

    async def get_protocol(self, protocol_id: UUID) -> Protocol | None:
        return await self._repo.get(protocol_id)

    async def list_protocols(
        self,
        category: str | None = None,
        search: str | None = None,
        author: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Protocol], str | None]:
        return await self._repo.list(
            category=category,
            search=search,
            author=author,
            include_archived=include_archived,
            cursor=cursor,
            limit=limit,
        )

    async def get_latest_version(self, protocol_id: UUID) -> ProtocolVersion | None:
        return await self._repo.get_latest_version(protocol_id)

    async def get_versions(self, protocol_id: UUID) -> list[ProtocolVersion]:
        return await self._repo.get_versions(protocol_id)

    async def get_steps(self, version_id: UUID) -> list[ProtocolStep]:
        return await self._repo.get_steps(version_id)
