from __future__ import annotations

import asyncio
import logging
import os
import time
from pathlib import Path

from src.domain.monitoring.entities import StorageBreakdown
from src.domain.monitoring.ports import FilesystemInspector

logger = logging.getLogger(__name__)


def _parse_paths(spec: str) -> list[tuple[str, str]]:
    """Parse "path:bucket,path:bucket" → [(path, bucket), ...]."""
    pairs: list[tuple[str, str]] = []
    for entry in (s.strip() for s in spec.split(",") if s.strip()):
        if ":" not in entry:
            continue
        path, bucket = entry.split(":", 1)
        pairs.append((path.strip(), bucket.strip()))
    return pairs


def _du(path: str) -> int:
    """Sum sizes of all files under path. Returns 0 on missing or unreadable."""
    total = 0
    try:
        for root, _dirs, files in os.walk(path):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    total += os.path.getsize(fp)
                except OSError:
                    continue
    except OSError:
        return 0
    return total


class LocalFilesystemInspector(FilesystemInspector):
    def __init__(self, storage_paths_spec: str, disk_root: str = "/",
                 cache_seconds: int = 600):
        self.paths: list[tuple[str, str]] = _parse_paths(storage_paths_spec)
        self.disk_root = disk_root
        self.cache_seconds = cache_seconds
        self._cache: dict[str, tuple[float, int]] = {}  # bucket → (timestamp, bytes)

    async def breakdown(self) -> StorageBreakdown:
        return await asyncio.to_thread(self._breakdown_sync)

    def _breakdown_sync(self) -> StorageBreakdown:
        out: dict[str, int] = {}
        now = time.time()
        for path, bucket in self.paths:
            cached = self._cache.get(bucket)
            if cached and (now - cached[0] < self.cache_seconds):
                out[bucket] = cached[1]
                continue
            size = _du(path) if Path(path).exists() else 0
            self._cache[bucket] = (now, size)
            out[bucket] = size
        return StorageBreakdown(buckets=out)

    async def disk_usage(self) -> tuple[int, int, int]:
        return await asyncio.to_thread(self._disk_usage_sync)

    def _disk_usage_sync(self) -> tuple[int, int, int]:
        st = os.statvfs(self.disk_root)
        total = st.f_frsize * st.f_blocks
        free = st.f_frsize * st.f_bavail
        used = total - free
        return total, used, free
