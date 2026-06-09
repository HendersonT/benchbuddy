from __future__ import annotations

from abc import ABC, abstractmethod
from typing import AsyncIterator
from uuid import UUID

from src.domain.files.entities import Folder, LabFile


class FileRepository(ABC):
    @abstractmethod
    async def get_file(self, file_id: UUID) -> LabFile | None: ...

    @abstractmethod
    async def list_files(
        self,
        folder_id: UUID | None = None,
        search: str | None = None,
        mime_type: str | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[LabFile], int]: ...

    @abstractmethod
    async def create_file(self, f: LabFile) -> LabFile: ...

    @abstractmethod
    async def update_file(self, f: LabFile) -> LabFile: ...

    @abstractmethod
    async def delete_file(self, file_id: UUID) -> None: ...

    @abstractmethod
    async def get_tags(self) -> list[str]: ...


class FolderRepository(ABC):
    @abstractmethod
    async def get_folder(self, folder_id: UUID) -> Folder | None: ...

    @abstractmethod
    async def list_folders(self, parent_id: UUID | None = None) -> list[Folder]: ...

    @abstractmethod
    async def create_folder(self, folder: Folder) -> Folder: ...

    @abstractmethod
    async def update_folder(self, folder: Folder) -> Folder: ...

    @abstractmethod
    async def delete_folder(self, folder_id: UUID) -> None: ...

    @abstractmethod
    async def get_folder_path(self, folder_id: UUID) -> list[Folder]: ...


class FileStoragePort(ABC):
    """Filesystem storage abstraction (local disk now, S3 later)."""

    @abstractmethod
    async def store(self, filename: str, content: bytes) -> str: ...

    @abstractmethod
    async def store_stream(
        self,
        filename: str,
        chunks: AsyncIterator[bytes],
        max_bytes: int | None = None,
    ) -> tuple[str, int]:
        """Store a file by streaming chunks. Returns (storage_path, bytes_written).

        If max_bytes is set and the stream exceeds it, the partial file is
        deleted and FileTooLargeError is raised.
        """
        ...

    @abstractmethod
    async def retrieve(self, storage_path: str) -> bytes: ...

    @abstractmethod
    async def delete(self, storage_path: str) -> None: ...

    @abstractmethod
    async def get_url(self, storage_path: str) -> str: ...
