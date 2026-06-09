from __future__ import annotations

import asyncio
import logging

from src.domain.monitoring.services import MonitoringService

logger = logging.getLogger(__name__)


class MonitoringSampler:
    def __init__(self, service: MonitoringService, interval_seconds: float = 60):
        self.service = service
        self.interval_seconds = interval_seconds
        self._stop = asyncio.Event()
        self._running = False

    @property
    def running(self) -> bool:
        return self._running

    def stop(self) -> None:
        self._stop.set()

    async def run(self) -> None:
        self._running = True
        self._stop.clear()
        try:
            while not self._stop.is_set():
                try:
                    await self.service.collect_sample()
                except Exception:
                    logger.exception("monitoring sample failed; continuing")
                try:
                    await asyncio.wait_for(
                        self._stop.wait(), timeout=self.interval_seconds
                    )
                except asyncio.TimeoutError:
                    pass
        finally:
            self._running = False
