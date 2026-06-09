from __future__ import annotations

import pytest
from uuid import uuid4

from src.domain.files.entities import Folder, LabFile
from src.domain.files.errors import FileNotFoundError_, FileTooLargeError, FolderNotFoundError
from src.domain.files.services import FileService
from tests.fakes.files import (
    InMemoryFileRepository,
    InMemoryFileStorage,
    InMemoryFolderRepository,
)


@pytest.fixture
def file_repo():
    return InMemoryFileRepository()


@pytest.fixture
def folder_repo():
    return InMemoryFolderRepository()


@pytest.fixture
def storage():
    return InMemoryFileStorage()


@pytest.fixture
def service(file_repo, folder_repo, storage):
    return FileService(file_repo, folder_repo, storage)


# ---------------------------------------------------------------------------
# File upload / download
# ---------------------------------------------------------------------------


async def test_upload_file_creates_record_and_stores_content(service, file_repo, storage):
    lab_file = await service.upload_file(
        filename="gel_image.png",
        content=b"fake-png-data",
        mime_type="image/png",
        description="Gel photo from experiment 42",
        tags=["gel", "experiment-42"],
    )

    assert lab_file.filename == "gel_image.png"
    assert lab_file.file_size == len(b"fake-png-data")
    assert lab_file.mime_type == "image/png"
    assert lab_file.tags == ["gel", "experiment-42"]
    assert lab_file.storage_path in storage.stored
    assert storage.stored[lab_file.storage_path] == b"fake-png-data"


async def test_upload_file_to_folder(service, folder_repo):
    folder = Folder(name="Flow Cytometry")
    await folder_repo.create_folder(folder)

    lab_file = await service.upload_file(
        filename="data.fcs",
        content=b"fcs-data",
        folder_id=folder.id,
    )
    assert lab_file.folder_id == folder.id


async def test_upload_file_to_nonexistent_folder_raises_error(service):
    with pytest.raises(FolderNotFoundError):
        await service.upload_file(
            filename="data.fcs",
            content=b"fcs-data",
            folder_id=uuid4(),
        )


async def test_download_file_returns_content(service):
    lab_file = await service.upload_file(
        filename="report.pdf",
        content=b"pdf-content",
        mime_type="application/pdf",
    )

    content, metadata = await service.download_file(lab_file.id)
    assert content == b"pdf-content"
    assert metadata.filename == "report.pdf"


async def test_download_nonexistent_file_raises_error(service):
    with pytest.raises(FileNotFoundError_):
        await service.download_file(uuid4())


# ---------------------------------------------------------------------------
# Streaming uploads
# ---------------------------------------------------------------------------


async def _aiter(parts):
    for p in parts:
        yield p


async def test_upload_file_stream_writes_chunks_and_records_size(service, storage):
    parts = [b"hello ", b"streamed ", b"world"]
    lab_file = await service.upload_file_stream(
        filename="big.fcs",
        chunks=_aiter(parts),
        mime_type="application/octet-stream",
    )

    assert lab_file.file_size == sum(len(p) for p in parts)
    assert storage.stored[lab_file.storage_path] == b"".join(parts)


async def test_upload_file_stream_raises_when_exceeds_max_bytes(service, storage):
    async def gen():
        yield b"x" * 10
        yield b"y" * 10

    with pytest.raises(FileTooLargeError):
        await service.upload_file_stream(
            filename="too_big.bin",
            chunks=gen(),
            max_bytes=15,
        )


# ---------------------------------------------------------------------------
# File listing / search
# ---------------------------------------------------------------------------


async def test_list_files_returns_non_archived(service, file_repo):
    f1 = await service.upload_file(filename="a.txt", content=b"a")
    f2 = await service.upload_file(filename="b.txt", content=b"b")
    file_repo.files[f2.id].is_archived = True

    files, total = await service.list_files()
    assert total == 1
    assert files[0].filename == "a.txt"


async def test_list_files_filter_by_tag(service):
    await service.upload_file(filename="a.txt", content=b"a", tags=["important"])
    await service.upload_file(filename="b.txt", content=b"b", tags=["draft"])

    files, total = await service.list_files(tag="important")
    assert total == 1
    assert files[0].filename == "a.txt"


async def test_list_files_search(service):
    await service.upload_file(
        filename="gel_image.png", content=b"x", description="Gel photo"
    )
    await service.upload_file(filename="notes.txt", content=b"y", description="Meeting notes")

    files, total = await service.list_files(search="gel")
    assert total == 1
    assert files[0].filename == "gel_image.png"


# ---------------------------------------------------------------------------
# File update / delete / move
# ---------------------------------------------------------------------------


async def test_update_file_metadata(service):
    lab_file = await service.upload_file(filename="img.png", content=b"x")

    updated = await service.update_file(lab_file.id, description="Updated desc", tags=["new"])
    assert updated.description == "Updated desc"
    assert updated.tags == ["new"]


async def test_update_nonexistent_file_raises_error(service):
    with pytest.raises(FileNotFoundError_):
        await service.update_file(uuid4(), description="nope")


async def test_delete_file_soft_archives(service, file_repo):
    lab_file = await service.upload_file(filename="old.txt", content=b"x")

    await service.delete_file(lab_file.id)
    assert file_repo.files[lab_file.id].is_archived is True
    assert await service.get_file(lab_file.id) is None


async def test_delete_nonexistent_file_raises_error(service):
    with pytest.raises(FileNotFoundError_):
        await service.delete_file(uuid4())


async def test_move_file_to_folder(service, folder_repo):
    folder = Folder(name="Destination")
    await folder_repo.create_folder(folder)

    lab_file = await service.upload_file(filename="moveme.txt", content=b"x")
    moved = await service.move_file(lab_file.id, folder.id)
    assert moved.folder_id == folder.id


async def test_move_file_to_root(service, folder_repo):
    folder = Folder(name="Source")
    await folder_repo.create_folder(folder)

    lab_file = await service.upload_file(
        filename="moveme.txt", content=b"x", folder_id=folder.id
    )
    moved = await service.move_file(lab_file.id, None)
    assert moved.folder_id is None


async def test_move_file_to_nonexistent_folder_raises_error(service):
    lab_file = await service.upload_file(filename="x.txt", content=b"x")
    with pytest.raises(FolderNotFoundError):
        await service.move_file(lab_file.id, uuid4())


async def test_get_all_tags(service):
    await service.upload_file(filename="a.txt", content=b"a", tags=["x", "y"])
    await service.upload_file(filename="b.txt", content=b"b", tags=["y", "z"])

    tags = await service.get_all_tags()
    assert tags == ["x", "y", "z"]


# ---------------------------------------------------------------------------
# Folder operations
# ---------------------------------------------------------------------------


async def test_create_and_get_folder(service):
    folder = await service.create_folder(name="Protocols")
    assert folder.name == "Protocols"

    fetched = await service.get_folder(folder.id)
    assert fetched is not None
    assert fetched.name == "Protocols"


async def test_create_subfolder(service):
    parent = await service.create_folder(name="Root")
    child = await service.create_folder(name="Child", parent_id=parent.id)

    assert child.parent_id == parent.id


async def test_create_folder_with_nonexistent_parent_raises_error(service):
    with pytest.raises(FolderNotFoundError):
        await service.create_folder(name="Orphan", parent_id=uuid4())


async def test_list_root_folders(service):
    await service.create_folder(name="Alpha")
    await service.create_folder(name="Beta")

    folders = await service.list_folders()
    assert len(folders) == 2
    assert folders[0].name == "Alpha"


async def test_list_subfolders(service):
    parent = await service.create_folder(name="Parent")
    await service.create_folder(name="Child A", parent_id=parent.id)
    await service.create_folder(name="Child B", parent_id=parent.id)

    subfolders = await service.list_folders(parent_id=parent.id)
    assert len(subfolders) == 2


async def test_update_folder(service):
    folder = await service.create_folder(name="Old Name")
    updated = await service.update_folder(folder.id, name="New Name")
    assert updated.name == "New Name"


async def test_update_nonexistent_folder_raises_error(service):
    with pytest.raises(FolderNotFoundError):
        await service.update_folder(uuid4(), name="Nope")


async def test_delete_folder_soft_archives(service, folder_repo):
    folder = await service.create_folder(name="To Delete")
    await service.delete_folder(folder.id)
    assert folder_repo.folders[folder.id].is_archived is True


async def test_delete_nonexistent_folder_raises_error(service):
    with pytest.raises(FolderNotFoundError):
        await service.delete_folder(uuid4())


async def test_get_folder_contents(service):
    folder = await service.create_folder(name="My Folder")
    await service.create_folder(name="Subfolder", parent_id=folder.id)
    await service.upload_file(filename="in_folder.txt", content=b"x", folder_id=folder.id)

    subfolders, files = await service.get_folder_contents(folder.id)
    assert len(subfolders) == 1
    assert len(files) == 1


async def test_get_folder_contents_nonexistent_raises_error(service):
    with pytest.raises(FolderNotFoundError):
        await service.get_folder_contents(uuid4())


async def test_get_breadcrumbs(service):
    root = await service.create_folder(name="Root")
    mid = await service.create_folder(name="Mid", parent_id=root.id)
    leaf = await service.create_folder(name="Leaf", parent_id=mid.id)

    breadcrumbs = await service.get_breadcrumbs(leaf.id)
    assert len(breadcrumbs) == 3
    assert breadcrumbs[0].name == "Root"
    assert breadcrumbs[1].name == "Mid"
    assert breadcrumbs[2].name == "Leaf"
