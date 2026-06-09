from __future__ import annotations

import asyncio
import logging
import os

import psutil

from src.domain.monitoring.entities import HostMetrics
from src.domain.monitoring.ports import HostMetricsReader

logger = logging.getLogger(__name__)


class PsutilHostMetricsReader(HostMetricsReader):
    """Reads host metrics via psutil. PROCFS_PATH / SYSFS_PATH let psutil
    read the host's /proc and /sys when run inside a container."""

    def __init__(self, host_proc: str | None = None, host_sys: str | None = None,
                 disk_root: str = "/"):
        if host_proc and os.path.isdir(host_proc):
            psutil.PROCFS_PATH = host_proc
        if host_sys and os.path.isdir(host_sys):
            # PSutil reads from /sys mainly for sensor info, not used here; harmless if absent.
            os.environ["SYSFS_PATH"] = host_sys
        self.disk_root = disk_root

    async def read(self) -> HostMetrics:
        # psutil is sync — offload to a thread so we don't block the loop.
        return await asyncio.to_thread(self._read_sync)

    def _read_sync(self) -> HostMetrics:
        try:
            cpu = psutil.cpu_percent(interval=None)
        except Exception:
            logger.exception("cpu_percent failed")
            cpu = None
        try:
            load_1 = psutil.getloadavg()[0]
        except (OSError, AttributeError):
            load_1 = None

        vm = psutil.virtual_memory()
        sm = psutil.swap_memory()
        du = psutil.disk_usage(self.disk_root)

        return HostMetrics(
            cpu_percent=cpu,
            load_1=load_1,
            mem_total_bytes=int(vm.total),
            mem_used_bytes=int(vm.used),
            mem_cached_bytes=int(getattr(vm, "cached", 0) or 0),
            swap_used_bytes=int(sm.used),
            disk_total_bytes=int(du.total),
            disk_used_bytes=int(du.used),
        )
