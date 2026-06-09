from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.domain.monitoring.entities import (
    ContainerMetrics,
    ContainerSample,
    HistorySeries,
    HostMetrics,
    SamplerStatus,
    StorageBreakdown,
    SystemSample,
    TableSize,
)
from src.domain.monitoring.ports import (
    ContainerMetricsReader,
    DatabaseInspector,
    FilesystemInspector,
    HostMetricsReader,
    SampleRepository,
)


class FakeHostMetricsReader(HostMetricsReader):
    def __init__(self, metrics: HostMetrics | None = None, raise_exc: Exception | None = None):
        self.metrics = metrics or HostMetrics(
            cpu_percent=10.0,
            load_1=0.5,
            mem_total_bytes=8_000_000_000,
            mem_used_bytes=4_000_000_000,
            mem_cached_bytes=1_000_000_000,
            swap_used_bytes=0,
            disk_total_bytes=80_000_000_000,
            disk_used_bytes=20_000_000_000,
        )
        self.raise_exc = raise_exc

    async def read(self) -> HostMetrics:
        if self.raise_exc:
            raise self.raise_exc
        return self.metrics


class FakeContainerMetricsReader(ContainerMetricsReader):
    def __init__(self, by_name: dict[str, ContainerMetrics] | None = None,
                 raise_exc: Exception | None = None,
                 docker_disk_bytes: int = 0):
        self.by_name = by_name or {}
        self.raise_exc = raise_exc
        self.docker_disk_bytes = docker_disk_bytes

    async def read(self, container_names: list[str]) -> list[ContainerMetrics]:
        if self.raise_exc:
            raise self.raise_exc
        out = []
        for n in container_names:
            out.append(self.by_name.get(n, ContainerMetrics(container_name=n)))
        return out

    async def docker_disk_usage(self) -> int:
        if self.raise_exc:
            raise self.raise_exc
        return self.docker_disk_bytes


class FakeFilesystemInspector(FilesystemInspector):
    def __init__(self,
                 buckets: dict[str, int] | None = None,
                 disk: tuple[int, int, int] = (80_000_000_000, 20_000_000_000, 60_000_000_000),
                 raise_exc: Exception | None = None):
        self.buckets = buckets if buckets is not None else {"uploads": 1, "genbank": 1}
        self.disk = disk
        self.raise_exc = raise_exc

    async def breakdown(self) -> StorageBreakdown:
        if self.raise_exc:
            raise self.raise_exc
        return StorageBreakdown(buckets=dict(self.buckets))

    async def disk_usage(self) -> tuple[int, int, int]:
        if self.raise_exc:
            raise self.raise_exc
        return self.disk


class FakeDatabaseInspector(DatabaseInspector):
    def __init__(self,
                 tables: list[TableSize] | None = None,
                 db_size: int = 1_000_000_000,
                 raise_exc: Exception | None = None):
        self.tables = tables or [TableSize(name="parts", size_bytes=10_000, row_estimate=100)]
        self.db_size = db_size
        self.raise_exc = raise_exc

    async def top_tables(self, limit: int = 20) -> list[TableSize]:
        if self.raise_exc:
            raise self.raise_exc
        return list(self.tables[:limit])

    async def database_size(self) -> int:
        if self.raise_exc:
            raise self.raise_exc
        return self.db_size


class InMemorySampleRepository(SampleRepository):
    def __init__(self):
        self.samples: list[SystemSample] = []
        self.container_samples: list[ContainerSample] = []
        self.trimmed_count: int = 0

    async def insert_sample(self, sample, containers):
        self.samples.append(sample)
        self.container_samples.extend(containers)

    async def history(self, window: str, metric: str) -> HistorySeries:
        interval = {"1h": 60, "24h": 300, "7d": 1800}[window]
        # Trivial fake: return one series per metric kind with current samples.
        points = []
        for s in self.samples:
            value = None
            if metric == "cpu":
                value = s.host.cpu_percent
            elif metric == "memory":
                value = s.host.mem_used_bytes
            elif metric == "disk":
                value = s.host.disk_used_bytes
            points.append([s.sampled_at.isoformat(), value])
        series = [{"name": metric, "points": points}]
        if metric == "containers":
            grouped: dict[str, list] = {}
            for cs in self.container_samples:
                grouped.setdefault(cs.container.container_name, []).append(
                    [cs.sampled_at.isoformat(), cs.container.cpu_percent]
                )
            series = [{"name": n, "points": pts} for n, pts in grouped.items()]
        return HistorySeries(window=window, interval_seconds=interval, series=series)

    async def trim(self, older_than_days: int = 7) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
        before = len(self.samples)
        self.samples = [s for s in self.samples if s.sampled_at >= cutoff]
        self.container_samples = [c for c in self.container_samples if c.sampled_at >= cutoff]
        deleted = before - len(self.samples)
        self.trimmed_count += deleted
        return deleted

    async def status(self) -> SamplerStatus:
        return SamplerStatus(
            running=False,
            last_sample_at=self.samples[-1].sampled_at if self.samples else None,
            sample_count=len(self.samples),
            retention_days=7,
            reader_errors={},
        )

    async def latest_sample(self) -> SystemSample | None:
        return self.samples[-1] if self.samples else None
