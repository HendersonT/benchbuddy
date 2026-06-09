from __future__ import annotations

import os
from pathlib import Path

from src.domain.plasmids.ports import SequenceFileStore


def _sanitize_name(name: str) -> str:
    """Strip path separators and `..` segments from a plasmid name.

    Same shape as the LocalFileStorage fix (F-04-01): even though we suffix
    `.gb`, a plasmid name like `../../etc/cron.d/evil` resolves to a write
    outside `_base_dir` once the kernel processes the path.
    """
    base = os.path.basename(name.replace("\\", "/"))
    if base in ("", ".", ".."):
        return "unnamed"
    return base


class FilesystemSequenceStore(SequenceFileStore):
    def __init__(self, base_dir: str = "data/genbank") -> None:
        self._base_dir = Path(base_dir).resolve()
        self._base_dir.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, filename: str) -> Path:
        """Resolve `filename` under `_base_dir`; refuse any escape."""
        candidate = (self._base_dir / filename).resolve()
        if not (candidate == self._base_dir or self._base_dir in candidate.parents):
            raise ValueError(f"sequence path escapes genbank root: {filename!r}")
        return candidate

    async def store(self, plasmid_name: str, genbank_content: str) -> str:
        filename = f"{_sanitize_name(plasmid_name)}.gb"
        filepath = self._safe_path(filename)
        filepath.write_text(genbank_content, encoding="utf-8")
        return filename

    async def retrieve(self, filename: str) -> str | None:
        filepath = self._safe_path(filename)
        if not filepath.is_file():
            return None
        return filepath.read_text(encoding="utf-8")

    async def list_files(self) -> list[str]:
        if not self._base_dir.is_dir():
            return []
        return sorted(f.name for f in self._base_dir.iterdir() if f.suffix == ".gb")

    async def delete(self, filename: str) -> None:
        filepath = self._safe_path(filename)
        if filepath.is_file():
            os.remove(filepath)
