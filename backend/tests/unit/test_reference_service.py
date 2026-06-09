from __future__ import annotations

import pytest
from uuid import uuid4

from src.domain.references.entities import Collection, Reference
from src.domain.references.errors import CollectionNotFoundError, ReferenceNotFoundError
from src.domain.references.services import ReferenceService
from tests.fakes.references import InMemoryCollectionRepository, InMemoryReferenceRepository


@pytest.fixture
def ref_repo():
    return InMemoryReferenceRepository()


@pytest.fixture
def col_repo(ref_repo):
    repo = InMemoryCollectionRepository()
    repo.set_ref_store(ref_repo.references)
    return repo


@pytest.fixture
def service(ref_repo, col_repo):
    return ReferenceService(ref_repo, col_repo)


# ---------------------------------------------------------------------------
# Reference CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_reference(service):
    ref = Reference(title="CAR-T longevity paper", authors="Smith J, Doe A", year=2024)
    created = await service.create_reference(ref)
    assert created.title == "CAR-T longevity paper"

    fetched = await service.get_reference(created.id)
    assert fetched is not None
    assert fetched.title == "CAR-T longevity paper"
    assert fetched.authors == "Smith J, Doe A"


async def test_list_references_returns_non_archived(service):
    ref1 = Reference(title="Paper A")
    ref2 = Reference(title="Paper B", is_archived=True)
    await service.create_reference(ref1)
    await service.create_reference(ref2)

    refs, total = await service.list_references()
    assert total == 1
    assert refs[0].title == "Paper A"


async def test_list_references_search(service):
    await service.create_reference(Reference(title="CAR-T review", authors="Lee D"))
    await service.create_reference(Reference(title="CRISPR methods", authors="Zhang F"))

    refs, total = await service.list_references(search="CAR-T")
    assert total == 1
    assert refs[0].title == "CAR-T review"


async def test_list_references_filter_by_type(service):
    await service.create_reference(Reference(title="Paper A", reference_type="paper"))
    await service.create_reference(Reference(title="Grant B", reference_type="grant"))

    refs, total = await service.list_references(reference_type="grant")
    assert total == 1
    assert refs[0].title == "Grant B"


async def test_list_references_filter_by_tag(service):
    await service.create_reference(Reference(title="Paper A", tags=["immunology", "CAR-T"]))
    await service.create_reference(Reference(title="Paper B", tags=["genomics"]))

    refs, total = await service.list_references(tag="immunology")
    assert total == 1
    assert refs[0].title == "Paper A"


async def test_update_reference(service):
    ref = Reference(title="Draft Title")
    created = await service.create_reference(ref)

    updated = await service.update_reference(created.id, title="Final Title", year=2025)
    assert updated.title == "Final Title"
    assert updated.year == 2025


async def test_update_nonexistent_reference_raises_error(service):
    with pytest.raises(ReferenceNotFoundError):
        await service.update_reference(uuid4(), title="Nope")


async def test_delete_reference_soft_archives(service, ref_repo):
    ref = Reference(title="To Delete")
    created = await service.create_reference(ref)

    await service.delete_reference(created.id)

    # Direct repo check shows archived
    assert ref_repo.references[created.id].is_archived is True
    # Service returns None (filtered)
    assert await service.get_reference(created.id) is None


async def test_delete_nonexistent_reference_raises_error(service):
    with pytest.raises(ReferenceNotFoundError):
        await service.delete_reference(uuid4())


async def test_get_all_tags_returns_distinct_tags(service):
    await service.create_reference(Reference(title="A", tags=["x", "y"]))
    await service.create_reference(Reference(title="B", tags=["y", "z"]))

    tags = await service.get_all_tags()
    assert tags == ["x", "y", "z"]


# ---------------------------------------------------------------------------
# Collection CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_collection(service):
    col = Collection(name="CAR-T Papers")
    created = await service.create_collection(col)
    assert created.name == "CAR-T Papers"

    fetched = await service.get_collection(created.id)
    assert fetched is not None
    assert fetched.name == "CAR-T Papers"


async def test_list_collections(service):
    await service.create_collection(Collection(name="Alpha"))
    await service.create_collection(Collection(name="Beta"))

    cols = await service.list_collections()
    assert len(cols) == 2
    assert cols[0].name == "Alpha"


async def test_update_collection(service):
    col = Collection(name="Old Name")
    created = await service.create_collection(col)

    updated = await service.update_collection(created.id, name="New Name")
    assert updated.name == "New Name"


async def test_update_nonexistent_collection_raises_error(service):
    with pytest.raises(CollectionNotFoundError):
        await service.update_collection(uuid4(), name="Nope")


async def test_delete_collection_soft_archives(service, col_repo):
    col = Collection(name="To Delete")
    created = await service.create_collection(col)

    await service.delete_collection(created.id)
    assert col_repo.collections[created.id].is_archived is True


async def test_delete_nonexistent_collection_raises_error(service):
    with pytest.raises(CollectionNotFoundError):
        await service.delete_collection(uuid4())


# ---------------------------------------------------------------------------
# Collection <-> Reference linking
# ---------------------------------------------------------------------------


async def test_add_and_get_collection_references(service):
    ref = Reference(title="Paper X")
    ref = await service.create_reference(ref)
    col = Collection(name="My Collection")
    col = await service.create_collection(col)

    await service.add_to_collection(ref.id, col.id)

    refs = await service.get_collection_references(col.id)
    assert len(refs) == 1
    assert refs[0].id == ref.id


async def test_remove_from_collection(service):
    ref = Reference(title="Paper Y")
    ref = await service.create_reference(ref)
    col = Collection(name="Temp Collection")
    col = await service.create_collection(col)

    await service.add_to_collection(ref.id, col.id)
    await service.remove_from_collection(ref.id, col.id)

    refs = await service.get_collection_references(col.id)
    assert len(refs) == 0


async def test_add_to_collection_nonexistent_reference_raises_error(service):
    col = Collection(name="My Collection")
    await service.create_collection(col)

    with pytest.raises(ReferenceNotFoundError):
        await service.add_to_collection(uuid4(), col.id)


async def test_add_to_collection_nonexistent_collection_raises_error(service):
    ref = Reference(title="Paper Z")
    await service.create_reference(ref)

    with pytest.raises(CollectionNotFoundError):
        await service.add_to_collection(ref.id, uuid4())


async def test_get_collection_references_nonexistent_collection_raises_error(service):
    with pytest.raises(CollectionNotFoundError):
        await service.get_collection_references(uuid4())
