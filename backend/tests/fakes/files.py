from __future__ import annotations

from uuid import UUID

from src.domain.files.entities import Folder, LabFile
from src.domain.files.ports import FileRepository, FileStoragePort, FolderRepository


class InMemoryFileRepository(FileRepository):
    def __init__(self) -> None:
        self.files: dict[UUID, LabFile] = {}

    async def get_file(self, file_id: UUID) -> LabFile | None:
        f = self.files.get(file_id)
        if f and f.is_archived:
            return None
        return f

    async def list_files(
        self,
        folder_id: UUID | None = None,
        search: str | None = None,
        mime_type: str | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[LabFile], int]:
        items = [f for f in self.files.values() if not f.is_archived]

        if folder_id is not None:
            items = [f for f in items if f.folder_id == folder_id]

        if search:
            q = search.lower()
            items = [
                f
                for f in items
                if q in f.filename.lower() or q in f.description.lower()
            ]

        if mime_type:
            items = [f for f in items if f.mime_type == mime_type]

        if tag:
            items = [f for f in items if tag in f.tags]

        total = len(items)
        items = items[offset : offset + limit]
        return items, total

    async def create_file(self, f: LabFile) -> LabFile:
        self.files[f.id] = f
        return f

    async def update_file(self, f: LabFile) -> LabFile:
        self.files[f.id] = f
        return f

    async def delete_file(self, file_id: UUID) -> None:
        if file_id in self.files:
            self.files[file_id].is_archived = True

    async def get_tags(self) -> list[str]:
        all_tags: set[str] = set()
        for f in self.files.values():
            if not f.is_archived:
                all_tags.update(f.tags)
        return sorted(all_tags)


class InMemoryFolderRepository(FolderRepository):
    def __init__(self) -> None:
        self.folders: dict[UUID, Folder] = {}

    async def get_folder(self, folder_id: UUID) -> Folder | None:
        folder = self.folders.get(folder_id)
        if folder and folder.is_archived:
            return None
        return folder

    async def list_folders(self, parent_id: UUID | None = None) -> list[Folder]:
        items = [f for f in self.folders.values() if not f.is_archived]
        if parent_id is not None:
            items = [f for f in items if f.parent_id == parent_id]
        else:
            items = [f for f in items if f.parent_id is None]
        items.sort(key=lambda f: f.name)
        return items

    async def create_folder(self, folder: Folder) -> Folder:
        self.folders[folder.id] = folder
        return folder

    async def update_folder(self, folder: Folder) -> Folder:
        self.folders[folder.id] = folder
        return folder

    async def delete_folder(self, folder_id: UUID) -> None:
        if folder_id in self.folders:
            self.folders[folder_id].is_archived = True

    async def get_folder_path(self, folder_id: UUID) -> list[Folder]:
        path: list[Folder] = []
        current_id: UUID | None = folder_id
        while current_id is not None:
            folder = self.folders.get(current_id)
            if folder is None or folder.is_archived:
                break
            path.append(folder)
            current_id = folder.parent_id
        path.reverse()
        return path


class InMemoryFileStorage(FileStoragePort):
    def __init__(self) -> None:
        self.stored: dict[str, bytes] = {}
        self._counter = 0

    def _next_path(self, filename: str) -> str:
        self._counter += 1
        return f"2026/03/{self._counter}_{filename}"

    async def store(self, filename: str, content: bytes) -> str:
        path = self._next_path(filename)
        self.stored[path] = content
        return path

    async def store_stream(
        self,
        filename: str,
        chunks,
        max_bytes: int | None = None,
    ):
        from src.domain.files.errors import FileTooLargeError

        path = self._next_path(filename)
        buf = bytearray()
        async for chunk in chunks:
            if not chunk:
                continue
            buf.extend(chunk)
            if max_bytes is not None and len(buf) > max_bytes:
                raise FileTooLargeError()
        self.stored[path] = bytes(buf)
        return path, len(buf)

    async def retrieve(self, storage_path: str) -> bytes:
        return self.stored[storage_path]

    async def delete(self, storage_path: str) -> None:
        self.stored.pop(storage_path, None)

    async def get_url(self, storage_path: str) -> str:
        return f"/data/uploads/{storage_path}"
