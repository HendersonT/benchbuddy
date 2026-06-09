from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator
from uuid import uuid4

from src.domain.files.errors import FileTooLargeError
from src.domain.files.ports import FileStoragePort


def _sanitize_filename(filename: str) -> str:
    """Drop path separators and `..` segments from a client-supplied filename.

    Even though we prefix with a UUID before storing, a filename like
    `../../../etc/cron.d/evil` still expands to enough `..` segments to
    escape `UPLOAD_DIR` once the kernel resolves the path. Strip to the
    basename so the resulting `unique_name` is always a single segment.
    """
    # os.path.basename handles both POSIX and Windows separators; then
    # belt-and-suspenders strip any leftover '..' / '.' segments.
    base = os.path.basename(filename.replace("\\", "/"))
    if base in ("", ".", ".."):
        return "unnamed"
    return base


class LocalFileStorage(FileStoragePort):
    """Stores files under a configurable base directory.

    Structure: {base_dir}/{year}/{month}/{uuid}_{filename}
    """

    def __init__(self, base_dir: str = "/data/uploads") -> None:
        self._base_dir = Path(base_dir).resolve()

    def _build_path(self, filename: str) -> str:
        now = datetime.now(timezone.utc)
        year = now.strftime("%Y")
        month = now.strftime("%m")
        unique_name = f"{uuid4()}_{_sanitize_filename(filename)}"
        return f"{year}/{month}/{unique_name}"

    def _safe_path(self, storage_path: str) -> Path:
        """Resolve `storage_path` under `_base_dir`, refusing any escape."""
        candidate = (self._base_dir / storage_path).resolve()
        if not (candidate == self._base_dir or self._base_dir in candidate.parents):
            raise ValueError(f"storage path escapes upload root: {storage_path!r}")
        return candidate

    async def store(self, filename: str, content: bytes) -> str:
        relative_path = self._build_path(filename)
        full_path = self._safe_path(relative_path)
        await asyncio.to_thread(full_path.parent.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(full_path.write_bytes, content)
        return relative_path

    async def store_stream(
        self,
        filename: str,
        chunks: AsyncIterator[bytes],
        max_bytes: int | None = None,
    ) -> tuple[str, int]:
        relative_path = self._build_path(filename)
        full_path = self._safe_path(relative_path)
        await asyncio.to_thread(full_path.parent.mkdir, parents=True, exist_ok=True)

        bytes_written = 0
        # Open in binary append-write mode via to_thread so the event loop
        # isn't blocked by disk writes for large files.
        fh = await asyncio.to_thread(open, full_path, "wb")
        try:
            async for chunk in chunks:
                if not chunk:
                    continue
                bytes_written += len(chunk)
                if max_bytes is not None and bytes_written > max_bytes:
                    await asyncio.to_thread(fh.close)
                    await asyncio.to_thread(full_path.unlink, missing_ok=True)
                    raise FileTooLargeError()
                await asyncio.to_thread(fh.write, chunk)
        except BaseException:
            # On any failure mid-stream, drop the partial file so we don't
            # leave orphaned bytes on disk.
            try:
                await asyncio.to_thread(fh.close)
            except Exception:
                pass
            await asyncio.to_thread(full_path.unlink, missing_ok=True)
            raise
        else:
            await asyncio.to_thread(fh.close)
        return relative_path, bytes_written

    async def retrieve(self, storage_path: str) -> bytes:
        full_path = self._safe_path(storage_path)
        return await asyncio.to_thread(full_path.read_bytes)

    async def delete(self, storage_path: str) -> None:
        full_path = self._safe_path(storage_path)
        if await asyncio.to_thread(full_path.exists):
            await asyncio.to_thread(full_path.unlink)

    async def get_url(self, storage_path: str) -> str:
        return f"/data/uploads/{storage_path}"
