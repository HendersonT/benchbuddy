from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from src.domain.common.events import EventBus
from src.domain.tasks.ports import TaskRepository
from src.domain.tasks.scheduler import emit_due_events

logger = logging.getLogger(__name__)


class TaskScheduler:
    def __init__(
        self,
        repo: TaskRepository,
        bus: EventBus,
        interval_seconds: int = 300,
    ) -> None:
        self._repo = repo
        self._bus = bus
        self._interval = interval_seconds
        self._stop = asyncio.Event()

    async def run(self) -> None:
        logger.info("task scheduler started, interval=%ss", self._interval)
        while not self._stop.is_set():
            try:
                await emit_due_events(self._repo, self._bus, datetime.now(timezone.utc))
            except Exception:
                logger.exception("task scheduler tick failed")
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self._interval)
            except asyncio.TimeoutError:
                pass

    def stop(self) -> None:
        self._stop.set()
