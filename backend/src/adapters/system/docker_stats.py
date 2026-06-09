from __future__ import annotations

import asyncio
import logging

import docker

from src.domain.monitoring.entities import ContainerMetrics
from src.domain.monitoring.ports import ContainerMetricsReader

logger = logging.getLogger(__name__)


class DockerContainerMetricsReader(ContainerMetricsReader):
    """Reads per-container CPU% and memory from the Docker socket.

    CPU% is computed from cumulative cpu_usage deltas, matching the
    behavior of `docker stats` — Docker's HTTP /stats endpoint returns
    raw counters so we have to take two readings and diff them.
    Calling stream=False makes the SDK pause server-side for one tick,
    so a single `.stats(stream=False)` call already gives us pre + post
    in one response."""

    def __init__(self):
        self._client: docker.DockerClient | None = None

    def _get_client(self) -> docker.DockerClient:
        if self._client is None:
            self._client = docker.from_env()
        return self._client

    async def read(self, container_names: list[str]) -> list[ContainerMetrics]:
        return await asyncio.to_thread(self._read_sync, container_names)

    async def docker_disk_usage(self) -> int:
        return await asyncio.to_thread(self._docker_disk_usage_sync)

    def _docker_disk_usage_sync(self) -> int:
        try:
            df = self._get_client().df()
        except Exception:
            logger.exception("docker df failed")
            return 0
        total = int(df.get("LayersSize") or 0)
        for cont in df.get("Containers") or []:
            total += int(cont.get("SizeRw") or 0)
        for vol in df.get("Volumes") or []:
            usage = vol.get("UsageData") or {}
            size = usage.get("Size")
            if size is not None and size >= 0:
                total += int(size)
        for bc in df.get("BuildCache") or []:
            total += int(bc.get("Size") or 0)
        return total

    def _read_sync(self, container_names: list[str]) -> list[ContainerMetrics]:
        out: list[ContainerMetrics] = []
        client = self._get_client()
        existing = {c.name: c for c in client.containers.list(all=False)}
        for name in container_names:
            cont = existing.get(name)
            if cont is None:
                out.append(ContainerMetrics(container_name=name))
                continue
            try:
                stats = cont.stats(stream=False)
                out.append(ContainerMetrics(
                    container_name=name,
                    cpu_percent=_cpu_percent(stats),
                    mem_used_bytes=int(stats.get("memory_stats", {}).get("usage") or 0),
                    mem_limit_bytes=int(stats.get("memory_stats", {}).get("limit") or 0) or None,
                ))
            except Exception:
                logger.exception("stats failed for %s", name)
                out.append(ContainerMetrics(container_name=name))
        return out


def _cpu_percent(stats: dict) -> float | None:
    try:
        cpu_now = stats["cpu_stats"]["cpu_usage"]["total_usage"]
        cpu_pre = stats["precpu_stats"]["cpu_usage"]["total_usage"]
        sys_now = stats["cpu_stats"]["system_cpu_usage"]
        sys_pre = stats["precpu_stats"]["system_cpu_usage"]
        online = stats["cpu_stats"].get("online_cpus") or len(
            stats["cpu_stats"]["cpu_usage"].get("percpu_usage") or []
        ) or 1
        cpu_delta = cpu_now - cpu_pre
        sys_delta = sys_now - sys_pre
        if sys_delta > 0 and cpu_delta >= 0:
            return (cpu_delta / sys_delta) * online * 100.0
    except (KeyError, TypeError):
        return None
    return None
