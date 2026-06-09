from __future__ import annotations

import os
from uuid import UUID

from src.domain.plasmids.entities import Plasmid, Primer
from src.domain.plasmids.errors import PlasmidNotFoundError
from src.domain.plasmids.ports import PlasmidRepository, PrimerRepository, SequenceFileStore


def _validate_genbank(content: str) -> None:
    """Assert *content* looks like a GenBank file.

    Strips leading blank lines / whitespace before checking so files with an
    accidental blank line or BOM at the top are still accepted.

    Raises ValueError if the first non-empty line does not start with ``LOCUS``.
    """
    for line in content.splitlines():
        stripped = line.strip()
        if stripped:
            if not stripped.startswith("LOCUS"):
                raise ValueError("Not a valid GenBank file (missing LOCUS header)")
            return
    # Empty content — nothing to validate against
    raise ValueError("Not a valid GenBank file (missing LOCUS header)")


def _sanitize_name(name: str) -> str:
    """Strip path-traversal characters from a plasmid name.

    Mirrors the helper in ``adapters/filesystem/sequences.py`` so that the
    domain service can sanitise the fallback filename used in
    :meth:`ingest_genbank` before it becomes a plasmid name in the DB.
    """
    base = os.path.basename(name.replace("\\", "/"))
    if base in ("", ".", ".."):
        return "unnamed"
    return base


class PlasmidService:
    def __init__(
        self,
        plasmid_repo: PlasmidRepository,
        primer_repo: PrimerRepository,
        sequence_store: SequenceFileStore,
    ):
        self._plasmid_repo = plasmid_repo
        self._primer_repo = primer_repo
        self._sequence_store = sequence_store

    # ------------------------------------------------------------------
    # Plasmid operations
    # ------------------------------------------------------------------

    async def create_plasmid(
        self,
        name: str,
        backbone: str = "",
        resistance: str = "",
        description: str = "",
        insert_description: str = "",
        creator: str = "",
        size_bp: int | None = None,
        location_id: UUID | None = None,
        tags: list[str] | None = None,
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> Plasmid:
        plasmid = Plasmid(
            name=name,
            description=description,
            backbone=backbone,
            resistance=resistance,
            insert_description=insert_description,
            creator=creator,
            size_bp=size_bp,
            location_id=location_id,
            tags=tags or [],
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._plasmid_repo.create(plasmid)

    async def get_plasmid(self, plasmid_id: UUID) -> Plasmid | None:
        return await self._plasmid_repo.get(plasmid_id)

    async def get_plasmid_by_name(self, name: str) -> Plasmid | None:
        return await self._plasmid_repo.get_by_name(name)

    async def list_plasmids(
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
        return await self._plasmid_repo.list(
            search=search, resistance=resistance, status=status,
            include_archived=include_archived, limit=limit,
            page=page, sort_by=sort_by, sort_dir=sort_dir,
            exclude_tag=exclude_tag,
        )

    async def update_plasmid(self, plasmid: Plasmid) -> Plasmid:
        return await self._plasmid_repo.update(plasmid)

    async def archive_plasmid(self, plasmid_id: UUID) -> Plasmid:
        plasmid = await self._plasmid_repo.get(plasmid_id)
        if plasmid is None:
            raise PlasmidNotFoundError(plasmid_id)
        plasmid.is_archived = True
        return await self._plasmid_repo.update(plasmid)

    # ------------------------------------------------------------------
    # GenBank file operations
    # ------------------------------------------------------------------

    async def upload_genbank(
        self,
        plasmid_id: UUID,
        genbank_content: str,
        updated_by: str | None = None,
    ) -> Plasmid:
        _validate_genbank(genbank_content)

        plasmid = await self._plasmid_repo.get(plasmid_id)
        if plasmid is None:
            raise PlasmidNotFoundError(plasmid_id)

        filename = await self._sequence_store.store(plasmid.name, genbank_content)
        plasmid.genbank_filename = filename
        if updated_by is not None:
            plasmid.updated_by = updated_by
        return await self._plasmid_repo.update(plasmid)

    async def get_plasmid_with_sequence(
        self, plasmid_id: UUID,
    ) -> tuple[Plasmid, str | None]:
        plasmid = await self._plasmid_repo.get(plasmid_id)
        if plasmid is None:
            raise PlasmidNotFoundError(plasmid_id)

        sequence = None
        if plasmid.genbank_filename:
            sequence = await self._sequence_store.retrieve(plasmid.genbank_filename)
        return plasmid, sequence

    # ------------------------------------------------------------------
    # Primer operations
    # ------------------------------------------------------------------

    async def create_primer(
        self,
        name: str,
        sequence: str = "",
        description: str = "",
        melting_temp: float | None = None,
        plasmid_id: UUID | None = None,
        direction: str | None = None,
        purpose: str = "",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> Primer:
        primer = Primer(
            name=name,
            sequence=sequence,
            description=description,
            melting_temp=melting_temp,
            plasmid_id=plasmid_id,
            direction=direction,
            purpose=purpose,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._primer_repo.create_primer(primer)

    async def get_primer(self, primer_id: UUID) -> Primer | None:
        return await self._primer_repo.get_primer(primer_id)

    async def list_primers(
        self, search: str | None = None, plasmid_id: UUID | None = None, limit: int = 50,
    ) -> list[Primer]:
        return await self._primer_repo.list_primers(
            search=search, plasmid_id=plasmid_id, limit=limit,
        )

    async def update_primer(self, primer: Primer) -> Primer:
        return await self._primer_repo.update_primer(primer)

    async def get_primers_for_plasmid(self, plasmid_id: UUID) -> list[Primer]:
        return await self._primer_repo.list_primers(plasmid_id=plasmid_id)

    # ------------------------------------------------------------------
    # GenBank ingest (bulk)
    # ------------------------------------------------------------------

    async def ingest_genbank(
        self,
        genbank_content: str,
        filename: str = "",
        actor: str | None = None,
    ) -> dict[str, str]:
        """Ingest a single GenBank file: create or update plasmid.

        Returns {"status": "created"|"updated"|"unchanged", "name": str}

        *actor* is the user who triggered the ingest; it is used as
        ``created_by`` / ``updated_by`` on the respective path.
        """
        import re

        # Parse plasmid name from LOCUS line
        locus_match = re.search(r"^LOCUS\s+(\S+)", genbank_content, re.MULTILINE)
        if locus_match:
            name = locus_match.group(1)
        else:
            # No LOCUS line — fall back to the filename but sanitise it first
            # to prevent path-traversal characters ending up in the DB.
            raw = filename.replace(".gb", "").replace(".gbk", "")
            name = _sanitize_name(raw)
        if not name:
            return {"status": "error", "name": "", "detail": "Could not determine plasmid name"}

        # Parse size from LOCUS line
        size_match = re.search(r"^LOCUS\s+\S+\s+(\d+)\s+bp", genbank_content, re.MULTILINE)
        size_bp = int(size_match.group(1)) if size_match else None

        # Check if plasmid exists
        existing = await self._plasmid_repo.get_by_name(name)

        if existing is None:
            # Create new plasmid
            plasmid = await self.create_plasmid(
                name=name, size_bp=size_bp, created_by=actor, updated_by=actor,
            )
            await self._sequence_store.store(name, genbank_content)
            plasmid.genbank_filename = f"{name}.gb"
            await self._plasmid_repo.update(plasmid)
            return {"status": "created", "name": name}

        # Compare sequences
        existing_seq = None
        if existing.genbank_filename:
            existing_seq = await self._sequence_store.retrieve(existing.genbank_filename)

        if existing_seq == genbank_content:
            return {"status": "unchanged", "name": name}

        # Update
        await self._sequence_store.store(name, genbank_content)
        if size_bp:
            existing.size_bp = size_bp
        existing.genbank_filename = f"{name}.gb"
        if actor is not None:
            existing.updated_by = actor
        await self._plasmid_repo.update(existing)
        return {"status": "updated", "name": name}
