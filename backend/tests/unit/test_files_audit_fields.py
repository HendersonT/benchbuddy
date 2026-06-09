"""F-15-01b — created_by / updated_by audit-field population for files."""
from __future__ import annotations

import pytest
from uuid import uuid4

from src.domain.files.entities import Folder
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
# File upload (already wired, just verifying the pattern holds)
# ---------------------------------------------------------------------------


async def test_upload_file_populates_audit_fields(service):
    lab_file = await service.upload_file(
        filename="gel.png",
        content=b"fake",
        created_by="user-1",
    )
    assert lab_file.created_by == "user-1"
    assert lab_file.updated_by == "user-1"


# ---------------------------------------------------------------------------
# File move
# ---------------------------------------------------------------------------


async def test_move_file_populates_updated_by(service, folder_repo):
    folder = Folder(name="results")
    await folder_repo.create_folder(folder)

    lab_file = await service.upload_file(
        filename="gel.png", content=b"x", created_by="user-1"
    )
    moved = await service.move_file(lab_file.id, folder.id, updated_by="user-2")
    assert moved.updated_by == "user-2"
    assert moved.folder_id == folder.id


async def test_move_file_none_updated_by_does_not_overwrite(service, folder_repo):
    """If updated_by is not passed, existing updated_by is preserved."""
    folder = Folder(name="archive")
    await folder_repo.create_folder(folder)

    lab_file = await service.upload_file(
        filename="report.pdf", content=b"x", created_by="user-1"
    )
    # First move sets updated_by
    await service.move_file(lab_file.id, folder.id, updated_by="user-3")
    # Second move without updated_by — existing value should stay
    moved = await service.move_file(lab_file.id, None)
    assert moved.updated_by == "user-3"


# ---------------------------------------------------------------------------
# Folder create (already wired, verify)
# ---------------------------------------------------------------------------


async def test_create_folder_populates_audit_fields(service):
    folder = await service.create_folder(
        name="sequences",
        created_by="user-4",
    )
    assert folder.created_by == "user-4"
    assert folder.updated_by == "user-4"


# ---------------------------------------------------------------------------
# Folder update (uses **fields pattern — updated_by is threaded by caller)
# ---------------------------------------------------------------------------


async def test_update_folder_sets_updated_by(service):
    folder = await service.create_folder(name="raw", created_by="user-5")
    updated = await service.update_folder(
        folder.id, name="raw-2026", updated_by="user-6"
    )
    assert updated.updated_by == "user-6"
    assert updated.name == "raw-2026"
