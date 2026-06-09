"""Nightly entity_links self-heal worker.

Re-derives entity_links rows from current markdown surfaces so that any
drift caused by a failed sync_links_from_markdown call (second-transaction
failure after the entity save succeeded) is automatically corrected.

The job is idempotent: each source row's links are atomically replaced with
the freshly-parsed set, so running it twice produces the same result.

Default schedule: once every 86 400 seconds (24 h).  Override via the
ENTITY_LINKS_SELF_HEAL_INTERVAL_SECONDS environment variable (mainly useful
in tests to trigger the job quickly).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncEngine

from src.domain.wiki.backfill import backfill_all

logger = logging.getLogger(__name__)


class EntityLinksSelfHealWorker:
    """Periodic worker that re-syncs entity_links from markdown content.

    Matches the TaskScheduler / MonitoringSampler pattern:
      - Constructor receives dependencies and an interval.
      - Call `asyncio.create_task(worker.run())` to start.
      - Call `worker.stop()` before shutdown.
    """

    def __init__(
        self,
        engine: AsyncEngine,
        interval_seconds: int = 86_400,
    ) -> None:
        self._engine = engine
        self._interval = interval_seconds
        self._stop = asyncio.Event()

    async def run(self) -> None:
        logger.info(
            "entity_links self-heal worker started, interval=%ss", self._interval
        )
        while not self._stop.is_set():
            try:
                started = datetime.now(timezone.utc)
                summary = await backfill_all(self._engine)
                elapsed = (datetime.now(timezone.utc) - started).total_seconds()
                logger.info(
                    "entity_links self-heal complete: %d sources in %.1fs — %s",
                    summary["total"],
                    elapsed,
                    {k: v for k, v in summary.items() if k != "total" and v > 0},
                )
            except Exception:
                logger.exception("entity_links self-heal tick failed")
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self._interval)
            except asyncio.TimeoutError:
                pass

    def stop(self) -> None:
        self._stop.set()


async def self_heal_entity_links(engine: AsyncEngine) -> dict:
    """One-shot helper: run the backfill once and return the summary dict.

    Useful for:
      - Smoke-testing from the CLI (see module docstring in backfill.py).
      - Forced runs from the admin API or test suite.
    """
    return await backfill_all(engine)
