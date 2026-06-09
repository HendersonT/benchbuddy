from __future__ import annotations

from uuid import UUID


class JournalEntryNotFoundError(Exception):
    def __init__(self, entry_id: UUID):
        self.entry_id = entry_id
        super().__init__(f"Journal entry not found: {entry_id}")


class JournalLinkNotFoundError(Exception):
    def __init__(self, link_id: UUID):
        self.link_id = link_id
        super().__init__(f"Journal entry link not found: {link_id}")


class DuplicateJournalLinkError(Exception):
    def __init__(self, entry_id: UUID, entity_type: str, entity_id: UUID):
        self.entry_id = entry_id
        self.entity_type = entity_type
        self.entity_id = entity_id
        super().__init__(
            f"Link already exists on entry {entry_id}: "
            f"{entity_type}/{entity_id}"
        )
