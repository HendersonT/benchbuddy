"""F-15-01b — created_by / updated_by audit-field population for plasmids + primers."""
from __future__ import annotations

import pytest
from uuid import uuid4

from src.domain.plasmids.services import PlasmidService
from tests.fakes.plasmids import (
    InMemoryPlasmidRepository,
    InMemoryPrimerRepository,
    InMemorySequenceFileStore,
)


@pytest.fixture
def plasmid_repo():
    return InMemoryPlasmidRepository()


@pytest.fixture
def primer_repo():
    return InMemoryPrimerRepository()


@pytest.fixture
def sequence_store():
    return InMemorySequenceFileStore()


@pytest.fixture
def service(plasmid_repo, primer_repo, sequence_store):
    return PlasmidService(plasmid_repo, primer_repo, sequence_store)


# ---------------------------------------------------------------------------
# Plasmid create
# ---------------------------------------------------------------------------


async def test_create_plasmid_populates_audit_fields(service):
    plasmid = await service.create_plasmid(
        name="p109",
        creator="grace",
        created_by="user-1",
        updated_by="user-1",
    )
    assert plasmid.created_by == "user-1"
    assert plasmid.updated_by == "user-1"


async def test_create_plasmid_defaults_updated_by_to_created_by(service):
    plasmid = await service.create_plasmid(
        name="p110",
        creator="ada",
        created_by="user-2",
    )
    assert plasmid.created_by == "user-2"
    assert plasmid.updated_by == "user-2"


async def test_create_plasmid_none_audit_fields_by_default(service):
    """Backward-compat: seed scripts pass no audit kwargs — should not raise."""
    plasmid = await service.create_plasmid(name="p111", creator="seed")
    assert plasmid.created_by is None
    assert plasmid.updated_by is None


# ---------------------------------------------------------------------------
# Plasmid upload_genbank
# ---------------------------------------------------------------------------


async def test_upload_genbank_populates_updated_by(service):
    plasmid = await service.create_plasmid(name="p109", creator="grace", created_by="user-1")
    genbank = "LOCUS p109 100 bp\nORIGIN\n//"
    updated = await service.upload_genbank(plasmid.id, genbank, updated_by="user-1")
    assert updated.updated_by == "user-1"


# ---------------------------------------------------------------------------
# ingest_genbank (create path)
# ---------------------------------------------------------------------------


async def test_ingest_genbank_create_path_populates_audit_fields(service, plasmid_repo):
    genbank = "LOCUS p200 200 bp\nORIGIN\n//"
    result = await service.ingest_genbank(genbank, actor="user-3")
    assert result["status"] == "created"
    stored = await plasmid_repo.get_by_name("p200")
    assert stored is not None
    assert stored.created_by == "user-3"


# ---------------------------------------------------------------------------
# ingest_genbank (update path)
# ---------------------------------------------------------------------------


async def test_ingest_genbank_update_path_populates_updated_by(service, plasmid_repo):
    genbank_v1 = "LOCUS p200 200 bp\nORIGIN\n//"
    genbank_v2 = "LOCUS p200 200 bp\nORIGIN\nATCG\n//"
    await service.ingest_genbank(genbank_v1, actor="user-3")
    result = await service.ingest_genbank(genbank_v2, actor="user-4")
    assert result["status"] == "updated"
    stored = await plasmid_repo.get_by_name("p200")
    assert stored is not None
    assert stored.updated_by == "user-4"


# ---------------------------------------------------------------------------
# Primer create
# ---------------------------------------------------------------------------


async def test_create_primer_populates_audit_fields(service):
    primer = await service.create_primer(
        name="PRM_0001",
        sequence="ATCG",
        created_by="user-4",
        updated_by="user-4",
    )
    assert primer.created_by == "user-4"
    assert primer.updated_by == "user-4"


async def test_create_primer_defaults_updated_by_to_created_by(service):
    primer = await service.create_primer(
        name="PRM_0002",
        sequence="GCTA",
        created_by="user-5",
    )
    assert primer.created_by == "user-5"
    assert primer.updated_by == "user-5"
