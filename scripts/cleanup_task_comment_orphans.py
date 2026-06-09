"""Delete orphan entity_links rows where source_type = 'task_comment'.

task_comment is not in KNOWN_ENTITY_TYPES / SEARCH_SPECS so any rows
produced by backfill_entity_links.py with that source_type are orphans
that no resolver can render.  This script removes them once.

Idempotent: running a second time deletes 0 rows and exits successfully.

Run from <install-dir>/backend with the host venv:

    cd <install-dir>/backend
    DATABASE_URL=postgresql+asyncpg://benchbuddy:<pwd>@<host>:5432/benchbuddy \\
        AGENT_API_KEY=<key> SECRET_KEY=<secret> \\
        .venv/bin/python ../scripts/cleanup_task_comment_orphans.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

from src.config import settings


async def main() -> None:
    engine = create_async_engine(settings.database_url, echo=False)
    try:
        async with engine.begin() as conn:
            # Report what is present before deletion
            count_row = await conn.execute(
                sa.text(
                    "SELECT COUNT(*) FROM entity_links WHERE source_type = 'task_comment'"
                )
            )
            pre_count: int = count_row.scalar_one()
            print(f"task_comment rows before cleanup: {pre_count}")

            if pre_count == 0:
                print("Nothing to delete — already clean.")
                return

            # Delete the orphan rows
            result = await conn.execute(
                sa.text(
                    "DELETE FROM entity_links WHERE source_type = 'task_comment'"
                )
            )
            deleted = result.rowcount
            print(f"Deleted {deleted} orphan row(s) from entity_links.")

        # Verify
        async with engine.connect() as conn:
            post_row = await conn.execute(
                sa.text(
                    "SELECT COUNT(*) FROM entity_links WHERE source_type = 'task_comment'"
                )
            )
            post_count: int = post_row.scalar_one()
            print(f"task_comment rows after cleanup:  {post_count}")
            assert post_count == 0, "Expected 0 rows after cleanup"
            print("Cleanup complete.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
