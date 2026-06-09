from __future__ import annotations

from uuid import UUID


class ProtocolNotFoundError(Exception):
    def __init__(self, protocol_id: UUID):
        self.protocol_id = protocol_id
        super().__init__(f"Protocol not found: {protocol_id}")


class ProtocolVersionNotFoundError(Exception):
    def __init__(self, version_id: UUID):
        self.version_id = version_id
        super().__init__(f"Protocol version not found: {version_id}")
