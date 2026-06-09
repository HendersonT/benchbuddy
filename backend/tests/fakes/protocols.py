from __future__ import annotations

import base64
import json
from uuid import UUID

from src.domain.protocols.entities import Protocol, ProtocolStep, ProtocolVersion
from src.domain.protocols.ports import ProtocolRepository


class InMemoryProtocolRepository(ProtocolRepository):
    def __init__(self):
        self.protocols: dict[UUID, Protocol] = {}
        self.versions: dict[UUID, ProtocolVersion] = {}
        self.steps: dict[UUID, ProtocolStep] = {}

    async def get(self, protocol_id: UUID) -> Protocol | None:
        return self.protocols.get(protocol_id)

    async def list(
        self,
        category: str | None = None,
        search: str | None = None,
        author: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Protocol], str | None]:
        protos = list(self.protocols.values())
        if not include_archived:
            protos = [p for p in protos if not p.is_archived]
        if category:
            protos = [p for p in protos if p.category == category]
        if author:
            protos = [p for p in protos if p.author == author]
        if search:
            q = search.lower()
            protos = [
                p for p in protos
                if q in p.name.lower() or q in p.description.lower()
            ]
        protos.sort(key=lambda p: str(p.id))
        start = 0
        if cursor:
            cursor_id = json.loads(base64.b64decode(cursor))["id"]
            for i, p in enumerate(protos):
                if str(p.id) == cursor_id:
                    start = i + 1
                    break
        page = protos[start : start + limit]
        next_cursor = None
        if start + limit < len(protos):
            next_cursor = base64.b64encode(
                json.dumps({"id": str(page[-1].id)}).encode()
            ).decode()
        return page, next_cursor

    async def create(self, protocol: Protocol) -> Protocol:
        self.protocols[protocol.id] = protocol
        return protocol

    async def update(self, protocol: Protocol) -> Protocol:
        self.protocols[protocol.id] = protocol
        return protocol

    async def get_version(self, version_id: UUID) -> ProtocolVersion | None:
        return self.versions.get(version_id)

    async def get_versions(self, protocol_id: UUID) -> list[ProtocolVersion]:
        return sorted(
            [v for v in self.versions.values() if v.protocol_id == protocol_id],
            key=lambda v: v.version,
        )

    async def create_version(
        self, version: ProtocolVersion, steps: list[ProtocolStep],
    ) -> ProtocolVersion:
        self.versions[version.id] = version
        for step in steps:
            self.steps[step.id] = step
        return version

    async def get_steps(self, version_id: UUID) -> list[ProtocolStep]:
        return sorted(
            [s for s in self.steps.values() if s.protocol_version_id == version_id],
            key=lambda s: s.step_order,
        )

    async def get_latest_version(self, protocol_id: UUID) -> ProtocolVersion | None:
        versions = await self.get_versions(protocol_id)
        return versions[-1] if versions else None
