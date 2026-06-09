from __future__ import annotations

from abc import ABC, abstractmethod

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


class HostMetricsReader(ABC):
    @abstractmethod
    async def read(self) -> HostMetrics: ...


class ContainerMetricsReader(ABC):
    @abstractmethod
    async def read(self, container_names: list[str]) -> list[ContainerMetrics]: ...

    @abstractmethod
    async def docker_disk_usage(self) -> int:
        """Total Docker disk usage in bytes (image layers + container writable
        layers + local volumes + build cache). Returns 0 on failure."""


class FilesystemInspector(ABC):
    @abstractmethod
    async def breakdown(self) -> StorageBreakdown: ...

    @abstractmethod
    async def disk_usage(self) -> tuple[int, int, int]:
        """Return (total_bytes, used_bytes, free_bytes) for the root filesystem."""


class DatabaseInspector(ABC):
    @abstractmethod
    async def top_tables(self, limit: int = 20) -> list[TableSize]: ...

    @abstractmethod
    async def database_size(self) -> int:
        """pg_database_size(current_database()) in bytes."""


class SampleRepository(ABC):
    @abstractmethod
    async def insert_sample(
        self,
        sample: SystemSample,
        containers: list[ContainerSample],
    ) -> None: ...

    @abstractmethod
    async def history(self, window: str, metric: str) -> HistorySeries: ...

    @abstractmethod
    async def trim(self, older_than_days: int = 7) -> int: ...

    @abstractmethod
    async def status(self) -> SamplerStatus: ...

    @abstractmethod
    async def latest_sample(self) -> SystemSample | None: ...
