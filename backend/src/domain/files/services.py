from __future__ import annotations

from typing import AsyncIterator
from uuid import UUID

from src.domain.files.entities import Folder, LabFile
from src.domain.files.errors import FileNotFoundError_, FolderNotFoundError
from src.domain.files.ports import FileRepository, FileStoragePort, FolderRepository


class FileService:
    def __init__(
        self,
        file_repo: FileRepository,
        folder_repo: FolderRepository,
        storage: FileStoragePort,
    ) -> None:
        self._file_repo = file_repo
        self._folder_repo = folder_repo
        self._storage = storage

    # ------------------------------------------------------------------
    # Files
    # ------------------------------------------------------------------

    async def upload_file(
        self,
        filename: str,
        content: bytes,
        mime_type: str = "",
        folder_id: UUID | None = None,
        description: str = "",
        tags: list[str] | None = None,
        created_by: str | None = None,
    ) -> LabFile:
        if folder_id is not None:
            folder = await self._folder_repo.get_folder(folder_id)
            if folder is None:
                raise FolderNotFoundError()

        storage_path = await self._storage.store(filename, content)

        lab_file = LabFile(
            filename=filename,
            storage_path=storage_path,
            file_size=len(content),
            mime_type=mime_type,
            description=description,
            folder_id=folder_id,
            tags=tags or [],
            created_by=created_by,
            updated_by=created_by,
        )
        return await self._file_repo.create_file(lab_file)

    async def upload_file_stream(
        self,
        filename: str,
        chunks: AsyncIterator[bytes],
        mime_type: str = "",
        folder_id: UUID | None = None,
        description: str = "",
        tags: list[str] | None = None,
        created_by: str | None = None,
        max_bytes: int | None = None,
    ) -> LabFile:
        """Streaming upload: storage decides byte limit; nothing buffers in RAM.

        Validates folder existence before opening the stream so we don't write
        bytes to disk for an upload that would fail validation.
        """
        if folder_id is not None:
            folder = await self._folder_repo.get_folder(folder_id)
            if folder is None:
                raise FolderNotFoundError()

        storage_path, bytes_written = await self._storage.store_stream(
            filename, chunks, max_bytes=max_bytes
        )

        lab_file = LabFile(
            filename=filename,
            storage_path=storage_path,
            file_size=bytes_written,
            mime_type=mime_type,
            description=description,
            folder_id=folder_id,
            tags=tags or [],
            created_by=created_by,
            updated_by=created_by,
        )
        return await self._file_repo.create_file(lab_file)

    async def get_file(self, file_id: UUID) -> LabFile | None:
        return await self._file_repo.get_file(file_id)

    async def download_file(self, file_id: UUID) -> tuple[bytes, LabFile]:
        lab_file = await self._file_repo.get_file(file_id)
        if lab_file is None:
            raise FileNotFoundError_()
        content = await self._storage.retrieve(lab_file.storage_path)
        return content, lab_file

    async def list_files(
        self,
        folder_id: UUID | None = None,
        search: str | None = None,
        mime_type: str | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[LabFile], int]:
        return await self._file_repo.list_files(
            folder_id=folder_id,
            search=search,
            mime_type=mime_type,
            tag=tag,
            limit=limit,
            offset=offset,
        )

    async def update_file(self, file_id: UUID, **fields) -> LabFile:
        existing = await self._file_repo.get_file(file_id)
        if existing is None:
            raise FileNotFoundError_()
        for key, value in fields.items():
            if value is not None and hasattr(existing, key):
                setattr(existing, key, value)
        return await self._file_repo.update_file(existing)

    async def delete_file(self, file_id: UUID) -> None:
        existing = await self._file_repo.get_file(file_id)
        if existing is None:
            raise FileNotFoundError_()
        await self._file_repo.delete_file(file_id)

    async def move_file(
        self,
        file_id: UUID,
        new_folder_id: UUID | None,
        updated_by: str | None = None,
    ) -> LabFile:
        existing = await self._file_repo.get_file(file_id)
        if existing is None:
            raise FileNotFoundError_()
        if new_folder_id is not None:
            folder = await self._folder_repo.get_folder(new_folder_id)
            if folder is None:
                raise FolderNotFoundError()
        existing.folder_id = new_folder_id
        if updated_by is not None:
            existing.updated_by = updated_by
        return await self._file_repo.update_file(existing)

    async def get_all_tags(self) -> list[str]:
        return await self._file_repo.get_tags()

    # ------------------------------------------------------------------
    # Folders
    # ------------------------------------------------------------------

    async def get_folder(self, folder_id: UUID) -> Folder | None:
        return await self._folder_repo.get_folder(folder_id)

    async def list_folders(self, parent_id: UUID | None = None) -> list[Folder]:
        return await self._folder_repo.list_folders(parent_id=parent_id)

    async def create_folder(
        self,
        name: str,
        parent_id: UUID | None = None,
        description: str = "",
        created_by: str | None = None,
    ) -> Folder:
        if parent_id is not None:
            parent = await self._folder_repo.get_folder(parent_id)
            if parent is None:
                raise FolderNotFoundError("Parent folder not found")
        folder = Folder(
            name=name,
            parent_id=parent_id,
            description=description,
            created_by=created_by,
            updated_by=created_by,
        )
        return await self._folder_repo.create_folder(folder)

    async def update_folder(self, folder_id: UUID, **fields) -> Folder:
        existing = await self._folder_repo.get_folder(folder_id)
        if existing is None:
            raise FolderNotFoundError()
        for key, value in fields.items():
            if value is not None and hasattr(existing, key):
                setattr(existing, key, value)
        return await self._folder_repo.update_folder(existing)

    async def delete_folder(self, folder_id: UUID) -> None:
        existing = await self._folder_repo.get_folder(folder_id)
        if existing is None:
            raise FolderNotFoundError()
        await self._folder_repo.delete_folder(folder_id)

    async def get_folder_contents(
        self, folder_id: UUID
    ) -> tuple[list[Folder], list[LabFile]]:
        folder = await self._folder_repo.get_folder(folder_id)
        if folder is None:
            raise FolderNotFoundError()
        subfolders = await self._folder_repo.list_folders(parent_id=folder_id)
        files, _ = await self._file_repo.list_files(
            folder_id=folder_id, limit=1000
        )
        return subfolders, files

    async def get_breadcrumbs(self, folder_id: UUID) -> list[Folder]:
        return await self._folder_repo.get_folder_path(folder_id)
