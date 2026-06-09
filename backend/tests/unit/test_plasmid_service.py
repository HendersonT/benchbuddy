from __future__ import annotations

import pytest
from uuid import uuid4

from src.domain.plasmids.entities import Plasmid, Primer
from src.domain.plasmids.errors import PlasmidNotFoundError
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
# Plasmid CRUD
# ---------------------------------------------------------------------------


async def test_create_plasmid(service):
    plasmid = await service.create_plasmid(
        name="p109",
        description="CD22 construct",
        backbone="pLenti",
        resistance="ampicillin",
        insert_description="CD22 scFv",
        creator="grace",
    )
    assert plasmid.name == "p109"
    assert plasmid.backbone == "pLenti"
    assert plasmid.resistance == "ampicillin"
    assert plasmid.is_archived is False


async def test_get_plasmid(service):
    plasmid = await service.create_plasmid(
        name="p109", backbone="pLenti", resistance="amp", creator="grace",
    )
    fetched = await service.get_plasmid(plasmid.id)
    assert fetched is not None
    assert fetched.name == "p109"


async def test_get_plasmid_not_found(service):
    result = await service.get_plasmid(uuid4())
    assert result is None


async def test_get_plasmid_by_name(service):
    await service.create_plasmid(name="p154", backbone="pAAV", resistance="kan", creator="ada")
    plasmid = await service.get_plasmid_by_name("p154")
    assert plasmid is not None
    assert plasmid.name == "p154"


async def test_list_plasmids(service):
    await service.create_plasmid(name="p109", backbone="pLenti", resistance="amp", creator="grace")
    await service.create_plasmid(name="p154", backbone="pAAV", resistance="kan", creator="ada")

    plasmids, total = await service.list_plasmids()
    assert len(plasmids) == 2
    assert total == 2


async def test_list_plasmids_filter_by_resistance(service):
    await service.create_plasmid(name="p109", backbone="pLenti", resistance="amp", creator="grace")
    await service.create_plasmid(name="p154", backbone="pAAV", resistance="kan", creator="ada")

    plasmids, total = await service.list_plasmids(resistance="kan")
    assert total == 1
    assert plasmids[0].name == "p154"


async def test_list_plasmids_search(service):
    await service.create_plasmid(name="p109", backbone="pLenti", resistance="amp", creator="grace")
    await service.create_plasmid(name="p154", backbone="pAAV", resistance="kan", creator="ada")

    plasmids, total = await service.list_plasmids(search="p109")
    assert total == 1
    assert plasmids[0].name == "p109"


async def test_list_plasmids_excludes_archived(service, plasmid_repo):
    p = await service.create_plasmid(name="old", backbone="pLenti", resistance="amp", creator="grace")
    p.is_archived = True
    await plasmid_repo.update(p)

    plasmids, total = await service.list_plasmids()
    assert len(plasmids) == 0
    assert total == 0


async def test_archive_plasmid(service):
    plasmid = await service.create_plasmid(
        name="p109", backbone="pLenti", resistance="amp", creator="grace",
    )
    archived = await service.archive_plasmid(plasmid.id)
    assert archived.is_archived is True


async def test_archive_nonexistent_plasmid_fails(service):
    with pytest.raises(PlasmidNotFoundError):
        await service.archive_plasmid(uuid4())


# ---------------------------------------------------------------------------
# GenBank file operations
# ---------------------------------------------------------------------------


async def test_upload_genbank(service, sequence_store):
    plasmid = await service.create_plasmid(
        name="p109", backbone="pLenti", resistance="amp", creator="grace",
    )

    genbank_content = "LOCUS p109 5000 bp DNA circular\n//\n"
    updated = await service.upload_genbank(plasmid.id, genbank_content)
    assert updated.genbank_filename == "p109.gb"

    # File should be stored
    content = await sequence_store.retrieve("p109.gb")
    assert content == genbank_content


async def test_upload_genbank_nonexistent_plasmid_fails(service):
    with pytest.raises(PlasmidNotFoundError):
        await service.upload_genbank(uuid4(), "LOCUS test\n//\n")


async def test_get_plasmid_with_sequence(service):
    plasmid = await service.create_plasmid(
        name="p109", backbone="pLenti", resistance="amp", creator="grace",
    )
    genbank_content = "LOCUS p109 5000 bp DNA circular\n//\n"
    await service.upload_genbank(plasmid.id, genbank_content)

    p, sequence = await service.get_plasmid_with_sequence(plasmid.id)
    assert p.name == "p109"
    assert sequence == genbank_content


async def test_get_plasmid_with_sequence_no_file(service):
    plasmid = await service.create_plasmid(
        name="p109", backbone="pLenti", resistance="amp", creator="grace",
    )
    p, sequence = await service.get_plasmid_with_sequence(plasmid.id)
    assert p.name == "p109"
    assert sequence is None


async def test_get_plasmid_with_sequence_nonexistent_fails(service):
    with pytest.raises(PlasmidNotFoundError):
        await service.get_plasmid_with_sequence(uuid4())


# ---------------------------------------------------------------------------
# Primer operations (expanded with plasmid_id)
# ---------------------------------------------------------------------------


async def test_create_primer(service):
    primer = await service.create_primer(
        name="PRM_0001",
        sequence="ATCGATCG",
        description="Forward primer",
        melting_temp=65.0,
        direction="forward",
        purpose="sequencing",
    )
    assert primer.name == "PRM_0001"
    assert primer.direction == "forward"
    assert primer.purpose == "sequencing"


async def test_create_primer_linked_to_plasmid(service):
    plasmid = await service.create_plasmid(
        name="p109", backbone="pLenti", resistance="amp", creator="grace",
    )
    primer = await service.create_primer(
        name="PRM_0001",
        sequence="ATCGATCG",
        plasmid_id=plasmid.id,
        direction="forward",
        purpose="cloning",
    )
    assert primer.plasmid_id == plasmid.id


async def test_list_primers_filter_by_plasmid(service):
    plasmid = await service.create_plasmid(
        name="p109", backbone="pLenti", resistance="amp", creator="grace",
    )
    await service.create_primer(
        name="linked", sequence="ATCG", plasmid_id=plasmid.id,
    )
    await service.create_primer(
        name="unlinked", sequence="GCTA",
    )

    primers = await service.list_primers(plasmid_id=plasmid.id)
    assert len(primers) == 1
    assert primers[0].name == "linked"


async def test_list_primers_search(service):
    await service.create_primer(name="FWD_001", sequence="ATCG")
    await service.create_primer(name="REV_001", sequence="GCTA")

    primers = await service.list_primers(search="FWD")
    assert len(primers) == 1
    assert primers[0].name == "FWD_001"


async def test_get_primer(service):
    primer = await service.create_primer(name="PRM_0001", sequence="ATCG")
    fetched = await service.get_primer(primer.id)
    assert fetched is not None
    assert fetched.name == "PRM_0001"


async def test_get_primers_for_plasmid(service, primer_repo):
    plasmid = await service.create_plasmid(
        name="p109", backbone="pLenti", resistance="amp", creator="grace",
    )
    await service.create_primer(
        name="FWD", sequence="ATCG", plasmid_id=plasmid.id, direction="forward",
    )
    await service.create_primer(
        name="REV", sequence="GCTA", plasmid_id=plasmid.id, direction="reverse",
    )

    primers = await service.get_primers_for_plasmid(plasmid.id)
    assert len(primers) == 2
