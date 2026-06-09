from __future__ import annotations

import logging
from datetime import datetime, timezone

from src.domain.monitoring.entities import (
    ContainerSample,
    HistorySeries,
    HostMetrics,
    LiveSnapshot,
    SamplerStatus,
    StorageBreakdown,
    StorageView,
    SystemSample,
)
from src.domain.monitoring.errors import InvalidMetricError, InvalidWindowError
from src.domain.monitoring.ports import (
    ContainerMetricsReader,
    DatabaseInspector,
    FilesystemInspector,
    HostMetricsReader,
    SampleRepository,
)

logger = logging.getLogger(__name__)

ALLOWED_WINDOWS = {"1h", "24h", "7d"}
ALLOWED_METRICS = {"cpu", "memory", "disk", "containers"}


class MonitoringService:
    def __init__(
        self,
        host_reader: HostMetricsReader,
        container_reader: ContainerMetricsReader,
        fs_inspector: FilesystemInspector,
        db_inspector: DatabaseInspector,
        sample_repo: SampleRepository,
        container_names: list[str],
        retention_days: int = 7,
    ):
        self.host_reader = host_reader
        self.container_reader = container_reader
        self.fs_inspector = fs_inspector
        self.db_inspector = db_inspector
        self.sample_repo = sample_repo
        self.container_names = container_names
        self.retention_days = retention_days
        self._last_errors: dict[str, str] = {}

    async def _safe_read_host(self) -> HostMetrics:
        try:
            result = await self.host_reader.read()
            self._last_errors.pop("host", None)
            return result
        except Exception as e:
            logger.exception("host metrics read failed")
            self._last_errors["host"] = str(e)
            return HostMetrics()

    async def _safe_read_containers(self):
        try:
            result = await self.container_reader.read(self.container_names)
            self._last_errors.pop("containers", None)
            return result
        except Exception as e:
            logger.exception("container metrics read failed")
            self._last_errors["containers"] = str(e)
            return []

    async def _safe_read_storage(self) -> StorageBreakdown:
        try:
            result = await self.fs_inspector.breakdown()
            self._last_errors.pop("filesystem", None)
            return result
        except Exception as e:
            logger.exception("storage breakdown failed")
            self._last_errors["filesystem"] = str(e)
            return StorageBreakdown()

    async def _safe_db_size(self) -> int | None:
        try:
            result = await self.db_inspector.database_size()
            self._last_errors.pop("database", None)
            return result
        except Exception as e:
            logger.exception("database size read failed")
            self._last_errors["database"] = str(e)
            return None

    async def _safe_docker_disk_usage(self) -> int | None:
        try:
            result = await self.container_reader.docker_disk_usage()
            self._last_errors.pop("docker_disk", None)
            return result
        except Exception as e:
            logger.exception("docker disk usage read failed")
            self._last_errors["docker_disk"] = str(e)
            return None

    async def _enrich_breakdown(self, breakdown: StorageBreakdown) -> None:
        """Add postgres + docker buckets to the breakdown in place."""
        db_size = await self._safe_db_size()
        if db_size is not None:
            breakdown.buckets["postgres"] = db_size
        docker_size = await self._safe_docker_disk_usage()
        if docker_size is not None and docker_size > 0:
            breakdown.buckets["docker"] = docker_size

    async def collect_sample(self) -> None:
        now = datetime.now(timezone.utc)

        host = await self._safe_read_host()
        containers = await self._safe_read_containers()
        breakdown = await self._safe_read_storage()
        await self._enrich_breakdown(breakdown)

        sample = SystemSample(sampled_at=now, host=host, storage=breakdown)
        container_samples = [
            ContainerSample(sampled_at=now, container=cm) for cm in containers
        ]

        await self.sample_repo.insert_sample(sample, container_samples)
        await self.sample_repo.trim(older_than_days=self.retention_days)

    async def get_live(self) -> LiveSnapshot:
        now = datetime.now(timezone.utc)
        host = await self._safe_read_host()
        containers = await self._safe_read_containers()
        breakdown = await self._safe_read_storage()
        await self._enrich_breakdown(breakdown)
        try:
            tables = await self.db_inspector.top_tables(limit=20)
        except Exception as e:
            logger.exception("top tables read failed")
            self._last_errors["database"] = str(e)
            tables = []
        return LiveSnapshot(
            sampled_at=now,
            host=host,
            containers=containers,
            storage=breakdown,
            top_tables=tables,
        )

    async def get_history(self, window: str, metric: str) -> HistorySeries:
        if window not in ALLOWED_WINDOWS:
            raise InvalidWindowError(window)
        if metric not in ALLOWED_METRICS:
            raise InvalidMetricError(metric)
        return await self.sample_repo.history(window=window, metric=metric)

    async def get_storage(self) -> StorageView:
        total, used, free = 0, 0, 0
        try:
            total, used, free = await self.fs_inspector.disk_usage()
        except Exception as e:
            logger.exception("disk usage read failed")
            self._last_errors["filesystem"] = str(e)
        breakdown = await self._safe_read_storage()
        await self._enrich_breakdown(breakdown)
        try:
            tables = await self.db_inspector.top_tables(limit=20)
        except Exception as e:
            logger.exception("top tables read failed")
            self._last_errors["database"] = str(e)
            tables = []
        return StorageView(
            disk_total_bytes=total,
            disk_used_bytes=used,
            disk_free_bytes=free,
            breakdown=breakdown,
            top_tables=tables,
        )

    async def get_status(self) -> SamplerStatus:
        base = await self.sample_repo.status()
        return SamplerStatus(
            running=base.running,
            last_sample_at=base.last_sample_at,
            sample_count=base.sample_count,
            retention_days=self.retention_days,
            reader_errors=dict(self._last_errors),
        )
