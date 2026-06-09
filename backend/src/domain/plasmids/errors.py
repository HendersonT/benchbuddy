from __future__ import annotations

from uuid import UUID


class PlasmidNotFoundError(Exception):
    def __init__(self, plasmid_id: UUID):
        self.plasmid_id = plasmid_id
        super().__init__(f"Plasmid not found: {plasmid_id}")


class PrimerNotFoundError(Exception):
    def __init__(self, primer_id: UUID):
        self.primer_id = primer_id
        super().__init__(f"Primer not found: {primer_id}")
