from __future__ import annotations

from uuid import UUID

from src.domain.plasmids.entities import Plasmid, Primer
from src.domain.plasmids.ports import PlasmidRepository, PrimerRepository, SequenceFileStore


class InMemoryPlasmidRepository(PlasmidRepository):
    def __init__(self):
        self.plasmids: dict[UUID, Plasmid] = {}

    async def get(self, plasmid_id: UUID) -> Plasmid | None:
        return self.plasmids.get(plasmid_id)

    async def get_by_name(self, name: str) -> Plasmid | None:
        for p in self.plasmids.values():
            if p.name == name:
                return p
        return None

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
    ) -> tuple[list[Plasmid], int]:
        items = list(self.plasmids.values())
        if not include_archived:
            items = [p for p in items if not p.is_archived]
        if resistance:
            items = [p for p in items if p.resistance == resistance]
        if status:
            items = [p for p in items if p.status == status]
        if exclude_tag:
            items = [p for p in items if exclude_tag not in (p.tags or [])]
        if search:
            q = search.lower()
            items = [
                p for p in items
                if q in p.name.lower()
                or q in p.description.lower()
                or q in p.backbone.lower()
                or q in (p.lab_id or "").lower()
            ]

        allowed_sorts = {"lab_id", "name", "status", "size_bp", "created_at"}
        col = sort_by if sort_by in allowed_sorts else "lab_id"
        reverse = sort_dir == "desc"
        if col == "lab_id":
            def _key(p: Plasmid) -> tuple[int, str]:
                lab = p.lab_id or ""
                digits = "".join(ch for ch in lab if ch.isdigit())
                return (int(digits) if digits else 999_999, lab)
            items.sort(key=_key, reverse=reverse)
        else:
            items.sort(key=lambda p: getattr(p, col, "") or "", reverse=reverse)

        total = len(items)
        offset = (max(page, 1) - 1) * limit
        return items[offset:offset + limit], total

    async def create(self, plasmid: Plasmid) -> Plasmid:
        self.plasmids[plasmid.id] = plasmid
        return plasmid

    async def update(self, plasmid: Plasmid) -> Plasmid:
        self.plasmids[plasmid.id] = plasmid
        return plasmid

    async def get_primers_for_plasmid(self, plasmid_id: UUID) -> list[Primer]:
        # This requires access to primers — will be bridged through the service
        return []


class InMemoryPrimerRepository(PrimerRepository):
    def __init__(self):
        self.primers: dict[UUID, Primer] = {}

    async def get_primer(self, primer_id: UUID) -> Primer | None:
        return self.primers.get(primer_id)

    async def list_primers(
        self, search: str | None = None, plasmid_id: UUID | None = None, limit: int = 50,
    ) -> list[Primer]:
        items = list(self.primers.values())
        if plasmid_id is not None:
            items = [p for p in items if p.plasmid_id == plasmid_id]
        if search:
            q = search.lower()
            items = [
                p for p in items
                if q in p.name.lower()
                or q in p.sequence.lower()
                or q in p.description.lower()
            ]
        return items[:limit]

    async def create_primer(self, primer: Primer) -> Primer:
        self.primers[primer.id] = primer
        return primer

    async def update_primer(self, primer: Primer) -> Primer:
        self.primers[primer.id] = primer
        return primer


class InMemorySequenceFileStore(SequenceFileStore):
    def __init__(self):
        self.files: dict[str, str] = {}

    async def store(self, plasmid_name: str, genbank_content: str) -> str:
        filename = f"{plasmid_name}.gb"
        self.files[filename] = genbank_content
        return filename

    async def retrieve(self, filename: str) -> str | None:
        return self.files.get(filename)

    async def list_files(self) -> list[str]:
        return list(self.files.keys())

    async def delete(self, filename: str) -> None:
        self.files.pop(filename, None)
