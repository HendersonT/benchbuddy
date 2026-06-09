from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from src.domain.monitoring.entities import (
    ContainerMetrics,
    ContainerSample,
    HistorySeries,
    HostMetrics,
    LiveSnapshot,
    SamplerStatus,
    StorageBreakdown,
    StorageView,
    SystemSample,
    TableSize,
)


def test_entities_default_construct():
    hm = HostMetrics()
    assert hm.cpu_percent is None
    assert hm.mem_total_bytes is None

    cm = ContainerMetrics(container_name="benchbuddy-api")
    assert cm.cpu_percent is None
    assert cm.mem_used_bytes is None

    sb = StorageBreakdown()
    assert sb.buckets == {}

    ts = TableSize(name="parts", size_bytes=0, row_estimate=0)
    assert ts.name == "parts"

    sample = SystemSample(
        sampled_at=datetime.now(timezone.utc),
        host=HostMetrics(),
        storage=StorageBreakdown(),
    )
    assert isinstance(sample.id, UUID)

    cs = ContainerSample(
        sampled_at=datetime.now(timezone.utc),
        container=ContainerMetrics(container_name="x"),
    )
    assert isinstance(cs.id, UUID)

    hist = HistorySeries(window="1h", interval_seconds=60, series=[])
    assert hist.window == "1h"

    status = SamplerStatus(
        running=False,
        last_sample_at=None,
        sample_count=0,
        retention_days=7,
        reader_errors={},
    )
    assert status.running is False

    live = LiveSnapshot(
        sampled_at=datetime.now(timezone.utc),
        host=HostMetrics(),
        containers=[],
        storage=StorageBreakdown(),
        top_tables=[],
    )
    assert live.containers == []

    view = StorageView(
        disk_total_bytes=0,
        disk_used_bytes=0,
        disk_free_bytes=0,
        breakdown=StorageBreakdown(),
        top_tables=[],
    )
    assert view.disk_total_bytes == 0


import pytest

from src.domain.monitoring.entities import ContainerMetrics
from src.domain.monitoring.services import MonitoringService
from tests.fakes.monitoring import (
    FakeContainerMetricsReader,
    FakeDatabaseInspector,
    FakeFilesystemInspector,
    FakeHostMetricsReader,
    InMemorySampleRepository,
)


@pytest.fixture
def service():
    return MonitoringService(
        host_reader=FakeHostMetricsReader(),
        container_reader=FakeContainerMetricsReader(by_name={
            "benchbuddy-api": ContainerMetrics(
                container_name="benchbuddy-api", cpu_percent=2.0, mem_used_bytes=100,
            ),
        }),
        fs_inspector=FakeFilesystemInspector(buckets={"uploads": 1000}),
        db_inspector=FakeDatabaseInspector(),
        sample_repo=InMemorySampleRepository(),
        container_names=["benchbuddy-api"],
        retention_days=7,
    )


async def test_collect_sample_writes_one_system_sample(service):
    await service.collect_sample()

    repo: InMemorySampleRepository = service.sample_repo  # type: ignore[assignment]
    assert len(repo.samples) == 1
    assert repo.samples[0].host.cpu_percent == 10.0
    assert repo.samples[0].storage.buckets["uploads"] == 1000


async def test_collect_sample_writes_one_container_row_per_name(service):
    await service.collect_sample()

    repo: InMemorySampleRepository = service.sample_repo  # type: ignore[assignment]
    assert len(repo.container_samples) == 1
    assert repo.container_samples[0].container.container_name == "benchbuddy-api"


from src.domain.monitoring.errors import InvalidMetricError, InvalidWindowError


async def test_collect_sample_tolerates_host_reader_failure():
    service = MonitoringService(
        host_reader=FakeHostMetricsReader(raise_exc=RuntimeError("psutil down")),
        container_reader=FakeContainerMetricsReader(),
        fs_inspector=FakeFilesystemInspector(),
        db_inspector=FakeDatabaseInspector(),
        sample_repo=InMemorySampleRepository(),
        container_names=["benchbuddy-api"],
    )
    await service.collect_sample()

    repo: InMemorySampleRepository = service.sample_repo  # type: ignore[assignment]
    assert len(repo.samples) == 1
    assert repo.samples[0].host.cpu_percent is None
    assert "host" in service._last_errors


async def test_collect_sample_tolerates_docker_failure():
    service = MonitoringService(
        host_reader=FakeHostMetricsReader(),
        container_reader=FakeContainerMetricsReader(raise_exc=RuntimeError("no socket")),
        fs_inspector=FakeFilesystemInspector(),
        db_inspector=FakeDatabaseInspector(),
        sample_repo=InMemorySampleRepository(),
        container_names=["benchbuddy-api"],
    )
    await service.collect_sample()

    repo: InMemorySampleRepository = service.sample_repo  # type: ignore[assignment]
    assert len(repo.samples) == 1
    assert repo.container_samples == []
    assert "containers" in service._last_errors


async def test_get_live_returns_fresh_snapshot(service):
    snap = await service.get_live()
    assert snap.host.cpu_percent == 10.0
    assert snap.containers[0].container_name == "benchbuddy-api"
    assert snap.storage.buckets["postgres"] == 1_000_000_000  # from FakeDatabaseInspector default


async def test_get_history_rejects_unknown_window(service):
    with pytest.raises(InvalidWindowError):
        await service.get_history(window="2d", metric="cpu")


async def test_get_history_rejects_unknown_metric(service):
    with pytest.raises(InvalidMetricError):
        await service.get_history(window="1h", metric="nope")


async def test_get_storage_returns_disk_breakdown_and_tables(service):
    view = await service.get_storage()
    assert view.disk_total_bytes == 80_000_000_000
    assert view.disk_used_bytes == 20_000_000_000
    assert view.disk_free_bytes == 60_000_000_000
    assert view.breakdown.buckets["postgres"] == 1_000_000_000
    assert view.top_tables and view.top_tables[0].name == "parts"


async def test_get_status_reports_retention_and_errors(service):
    await service.collect_sample()
    status = await service.get_status()
    assert status.sample_count == 1
    assert status.retention_days == 7
