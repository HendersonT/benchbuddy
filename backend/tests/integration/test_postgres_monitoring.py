from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.monitoring import PostgresSampleRepository
from src.adapters.postgres.tables import container_samples, metadata, system_samples
from src.config import settings
from src.domain.monitoring.entities import (
    ContainerMetrics,
    ContainerSample,
    HostMetrics,
    StorageBreakdown,
    SystemSample,
)


@pytest.fixture
async def engine():
    eng = create_async_engine(settings.database_url, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(metadata.drop_all)
        await conn.run_sync(metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(metadata.drop_all)
    await eng.dispose()


async def test_insert_sample_writes_one_system_and_n_container_rows(engine):
    repo = PostgresSampleRepository(engine)
    now = datetime.now(timezone.utc)
    sample = SystemSample(
        sampled_at=now,
        host=HostMetrics(cpu_percent=12.5, mem_used_bytes=100, load_1=0.3),
        storage=StorageBreakdown(buckets={"uploads": 1234}),
    )
    cs = [
        ContainerSample(sampled_at=now, container=ContainerMetrics(
            container_name="benchbuddy-api", cpu_percent=2.0, mem_used_bytes=10,
        )),
        ContainerSample(sampled_at=now, container=ContainerMetrics(
            container_name="benchbuddy-db", cpu_percent=4.0, mem_used_bytes=50,
        )),
    ]

    await repo.insert_sample(sample, cs)

    async with engine.connect() as conn:
        sys_count = (await conn.execute(sa.select(sa.func.count()).select_from(system_samples))).scalar()
        ctr_count = (await conn.execute(sa.select(sa.func.count()).select_from(container_samples))).scalar()
    assert sys_count == 1
    assert ctr_count == 2


async def test_latest_sample_returns_most_recent(engine):
    repo = PostgresSampleRepository(engine)
    now = datetime.now(timezone.utc)
    earlier = SystemSample(
        sampled_at=now - timedelta(minutes=5),
        host=HostMetrics(cpu_percent=1.0),
        storage=StorageBreakdown(),
    )
    later = SystemSample(
        sampled_at=now,
        host=HostMetrics(cpu_percent=99.0),
        storage=StorageBreakdown(),
    )
    await repo.insert_sample(earlier, [])
    await repo.insert_sample(later, [])

    latest = await repo.latest_sample()
    assert latest is not None
    assert latest.host.cpu_percent == 99.0


async def test_trim_deletes_old_rows(engine):
    repo = PostgresSampleRepository(engine)
    old = SystemSample(
        sampled_at=datetime.now(timezone.utc) - timedelta(days=10),
        host=HostMetrics(),
        storage=StorageBreakdown(),
    )
    new = SystemSample(
        sampled_at=datetime.now(timezone.utc),
        host=HostMetrics(),
        storage=StorageBreakdown(),
    )
    await repo.insert_sample(old, [
        ContainerSample(sampled_at=old.sampled_at, container=ContainerMetrics(container_name="x")),
    ])
    await repo.insert_sample(new, [])

    deleted = await repo.trim(older_than_days=7)
    assert deleted == 1

    async with engine.connect() as conn:
        ctr_count = (await conn.execute(sa.select(sa.func.count()).select_from(container_samples))).scalar()
    assert ctr_count == 0
