from __future__ import annotations

import asyncio

import pytest

from src.domain.monitoring.services import MonitoringService
from src.workers.monitoring_sampler import MonitoringSampler
from tests.fakes.monitoring import (
    FakeContainerMetricsReader,
    FakeDatabaseInspector,
    FakeFilesystemInspector,
    FakeHostMetricsReader,
    InMemorySampleRepository,
)


def _make_service():
    return MonitoringService(
        host_reader=FakeHostMetricsReader(),
        container_reader=FakeContainerMetricsReader(),
        fs_inspector=FakeFilesystemInspector(),
        db_inspector=FakeDatabaseInspector(),
        sample_repo=InMemorySampleRepository(),
        container_names=["benchbuddy-api"],
    )


async def test_sampler_collects_samples_on_each_tick():
    service = _make_service()
    sampler = MonitoringSampler(service=service, interval_seconds=0.01)
    task = asyncio.create_task(sampler.run())
    await asyncio.sleep(0.05)
    sampler.stop()
    await task
    repo: InMemorySampleRepository = service.sample_repo  # type: ignore[assignment]
    assert len(repo.samples) >= 2


async def test_sampler_running_flag_reflects_state():
    service = _make_service()
    sampler = MonitoringSampler(service=service, interval_seconds=0.01)
    assert sampler.running is False
    task = asyncio.create_task(sampler.run())
    await asyncio.sleep(0.01)
    assert sampler.running is True
    sampler.stop()
    await task
    assert sampler.running is False


async def test_sampler_continues_after_collect_failure(monkeypatch):
    service = _make_service()
    call_count = {"n": 0}
    original = service.collect_sample

    async def flaky():
        call_count["n"] += 1
        if call_count["n"] == 1:
            raise RuntimeError("boom")
        await original()

    monkeypatch.setattr(service, "collect_sample", flaky)
    sampler = MonitoringSampler(service=service, interval_seconds=0.01)
    task = asyncio.create_task(sampler.run())
    await asyncio.sleep(0.05)
    sampler.stop()
    await task
    repo: InMemorySampleRepository = service.sample_repo  # type: ignore[assignment]
    assert call_count["n"] >= 2
    assert len(repo.samples) >= 1
