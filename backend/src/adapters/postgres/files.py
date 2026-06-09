from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import folders, lab_files
from src.domain.files.entities import Folder, LabFile
from src.domain.files.ports import FileRepository, FolderRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PostgresFileRepository(FileRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_file(row) -> LabFile:
        return LabFile(
            id=row.id,
            filename=row.filename,
            storage_path=row.storage_path,
            file_size=row.file_size,
            mime_type=row.mime_type or "",
            description=row.description or "",
            folder_id=row.folder_id,
            tags=row.tags if row.tags else [],
            is_archived=row.is_archived,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get_file(self, file_id: UUID) -> LabFile | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(lab_files).where(
                    lab_files.c.id == file_id,
                    lab_files.c.is_archived == sa.false(),
                )
            )
            row = result.first()
            return self._row_to_file(row) if row else None

    async def list_files(
        self,
        folder_id: UUID | None = None,
        search: str | None = None,
        mime_type: str | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[LabFile], int]:
        query = sa.select(lab_files).where(lab_files.c.is_archived == sa.false())
        count_query = sa.select(sa.func.count()).select_from(lab_files).where(
            lab_files.c.is_archived == sa.false()
        )

        if folder_id is not None:
            query = query.where(lab_files.c.folder_id == folder_id)
            count_query = count_query.where(lab_files.c.folder_id == folder_id)

        if search:
            pattern = f"%{search}%"
            search_filter = sa.or_(
                lab_files.c.filename.ilike(pattern),
                lab_files.c.description.ilike(pattern),
            )
            query = query.where(search_filter)
            count_query = count_query.where(search_filter)

        if mime_type:
            query = query.where(lab_files.c.mime_type == mime_type)
            count_query = count_query.where(lab_files.c.mime_type == mime_type)

        if tag:
            tag_filter = lab_files.c.tags.op("@>")(
                sa.cast([tag], JSONB)
            )
            query = query.where(tag_filter)
            count_query = count_query.where(tag_filter)

        query = query.order_by(lab_files.c.created_at.desc()).limit(limit).offset(offset)

        async with self._engine.connect() as conn:
            total_result = await conn.execute(count_query)
            total = total_result.scalar() or 0

            result = await conn.execute(query)
            items = [self._row_to_file(r) for r in result.fetchall()]

        return items, total

    async def create_file(self, f: LabFile) -> LabFile:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(lab_files).values(
                    id=f.id,
                    filename=f.filename,
                    storage_path=f.storage_path,
                    file_size=f.file_size,
                    mime_type=f.mime_type,
                    description=f.description,
                    folder_id=f.folder_id,
                    tags=f.tags,
                    is_archived=f.is_archived,
                    created_at=now,
                    updated_at=now,
                    created_by=f.created_by,
                    updated_by=f.updated_by,
                )
            )
        f.created_at = now
        f.updated_at = now
        return f

    async def update_file(self, f: LabFile) -> LabFile:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(lab_files)
                .where(lab_files.c.id == f.id)
                .values(
                    filename=f.filename,
                    description=f.description,
                    folder_id=f.folder_id,
                    tags=f.tags,
                    updated_at=now,
                    updated_by=f.updated_by,
                )
            )
        f.updated_at = now
        return f

    async def delete_file(self, file_id: UUID) -> None:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(lab_files)
                .where(lab_files.c.id == file_id)
                .values(is_archived=True, updated_at=now)
            )

    async def get_tags(self) -> list[str]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(lab_files.c.tags).where(
                    lab_files.c.is_archived == sa.false()
                )
            )
            all_tags: set[str] = set()
            for row in result.fetchall():
                if row.tags:
                    all_tags.update(row.tags)
            return sorted(all_tags)


class PostgresFolderRepository(FolderRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_folder(row) -> Folder:
        return Folder(
            id=row.id,
            name=row.name,
            parent_id=row.parent_id,
            description=row.description or "",
            is_archived=row.is_archived,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get_folder(self, folder_id: UUID) -> Folder | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(folders).where(
                    folders.c.id == folder_id,
                    folders.c.is_archived == sa.false(),
                )
            )
            row = result.first()
            return self._row_to_folder(row) if row else None

    async def list_folders(self, parent_id: UUID | None = None) -> list[Folder]:
        query = sa.select(folders).where(folders.c.is_archived == sa.false())
        if parent_id is not None:
            query = query.where(folders.c.parent_id == parent_id)
        else:
            query = query.where(folders.c.parent_id.is_(None))
        query = query.order_by(folders.c.name)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_folder(r) for r in result.fetchall()]

    async def create_folder(self, folder: Folder) -> Folder:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(folders).values(
                    id=folder.id,
                    name=folder.name,
                    parent_id=folder.parent_id,
                    description=folder.description,
                    is_archived=folder.is_archived,
                    created_at=now,
                    updated_at=now,
                    created_by=folder.created_by,
                    updated_by=folder.updated_by,
                )
            )
        folder.created_at = now
        folder.updated_at = now
        return folder

    async def update_folder(self, folder: Folder) -> Folder:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(folders)
                .where(folders.c.id == folder.id)
                .values(
                    name=folder.name,
                    description=folder.description,
                    parent_id=folder.parent_id,
                    updated_at=now,
                    updated_by=folder.updated_by,
                )
            )
        folder.updated_at = now
        return folder

    async def delete_folder(self, folder_id: UUID) -> None:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(folders)
                .where(folders.c.id == folder_id)
                .values(is_archived=True, updated_at=now)
            )

    async def get_folder_path(self, folder_id: UUID) -> list[Folder]:
        """Walk up the parent chain to build a breadcrumb path (root first)."""
        path: list[Folder] = []
        current_id: UUID | None = folder_id
        async with self._engine.connect() as conn:
            while current_id is not None:
                result = await conn.execute(
                    sa.select(folders).where(folders.c.id == current_id)
                )
                row = result.first()
                if row is None:
                    break
                path.append(self._row_to_folder(row))
                current_id = row.parent_id
        path.reverse()
        return path
