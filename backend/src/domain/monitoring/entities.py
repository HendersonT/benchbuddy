from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4


@dataclass
class HostMetrics:
    cpu_percent: float | None = None
    load_1: float | None = None
    mem_total_bytes: int | None = None
    mem_used_bytes: int | None = None
    mem_cached_bytes: int | None = None
    swap_used_bytes: int | None = None
    disk_total_bytes: int | None = None
    disk_used_bytes: int | None = None


@dataclass
class ContainerMetrics:
    container_name: str
    cpu_percent: float | None = None
    mem_used_bytes: int | None = None
    mem_limit_bytes: int | None = None


@dataclass
class StorageBreakdown:
    # Mapping of bucket name → size in bytes.
    # Buckets: "postgres", "uploads", "genbank", "logs", "docker_overhead", "other".
    buckets: dict[str, int] = field(default_factory=dict)


@dataclass
class TableSize:
    name: str
    size_bytes: int
    row_estimate: int


@dataclass
class SystemSample:
    sampled_at: datetime
    host: HostMetrics
    storage: StorageBreakdown
    id: UUID = field(default_factory=uuid4)


@dataclass
class ContainerSample:
    sampled_at: datetime
    container: ContainerMetrics
    id: UUID = field(default_factory=uuid4)


@dataclass
class HistorySeries:
    window: str  # "1h" | "24h" | "7d"
    interval_seconds: int
    series: list[dict]
        # Each entry: {"name": str, "points": [[iso_timestamp, value | None], ...]}


@dataclass
class SamplerStatus:
    running: bool
    last_sample_at: datetime | None
    sample_count: int
    retention_days: int
    reader_errors: dict[str, str]
        # Mapping reader name → last error message (empty if none).


@dataclass
class LiveSnapshot:
    sampled_at: datetime
    host: HostMetrics
    containers: list[ContainerMetrics]
    storage: StorageBreakdown
    top_tables: list[TableSize]


@dataclass
class StorageView:
    disk_total_bytes: int
    disk_used_bytes: int
    disk_free_bytes: int
    breakdown: StorageBreakdown
    top_tables: list[TableSize]
