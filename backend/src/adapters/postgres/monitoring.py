from __future__ import annotations

from datetime import datetime, timedelta, timezone

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import container_samples, system_samples
from src.domain.monitoring.entities import (
    ContainerSample,
    HistorySeries,
    HostMetrics,
    SamplerStatus,
    StorageBreakdown,
    SystemSample,
    TableSize,
)
from src.domain.monitoring.ports import DatabaseInspector, SampleRepository


def _row_to_sample(row) -> SystemSample:
    return SystemSample(
        id=row.id,
        sampled_at=row.sampled_at,
        host=HostMetrics(
            cpu_percent=row.cpu_percent,
            load_1=row.load_1,
            mem_total_bytes=row.mem_total_bytes,
            mem_used_bytes=row.mem_used_bytes,
            mem_cached_bytes=row.mem_cached_bytes,
            swap_used_bytes=row.swap_used_bytes,
            disk_total_bytes=row.disk_total_bytes,
            disk_used_bytes=row.disk_used_bytes,
        ),
        storage=StorageBreakdown(buckets=dict(row.storage_breakdown or {})),
    )


class PostgresSampleRepository(SampleRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def insert_sample(self, sample: SystemSample, containers: list[ContainerSample]) -> None:
        async with self.engine.begin() as conn:
            await conn.execute(
                sa.insert(system_samples).values(
                    id=sample.id,
                    sampled_at=sample.sampled_at,
                    cpu_percent=sample.host.cpu_percent,
                    load_1=sample.host.load_1,
                    mem_total_bytes=sample.host.mem_total_bytes,
                    mem_used_bytes=sample.host.mem_used_bytes,
                    mem_cached_bytes=sample.host.mem_cached_bytes,
                    swap_used_bytes=sample.host.swap_used_bytes,
                    disk_total_bytes=sample.host.disk_total_bytes,
                    disk_used_bytes=sample.host.disk_used_bytes,
                    storage_breakdown=sample.storage.buckets,
                )
            )
            if containers:
                await conn.execute(
                    sa.insert(container_samples),
                    [
                        {
                            "id": c.id,
                            "sampled_at": c.sampled_at,
                            "container_name": c.container.container_name,
                            "cpu_percent": c.container.cpu_percent,
                            "mem_used_bytes": c.container.mem_used_bytes,
                            "mem_limit_bytes": c.container.mem_limit_bytes,
                        }
                        for c in containers
                    ],
                )

    async def latest_sample(self) -> SystemSample | None:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(system_samples)
                    .order_by(system_samples.c.sampled_at.desc())
                    .limit(1)
                )
            ).first()
        return _row_to_sample(row) if row else None

    async def trim(self, older_than_days: int = 7) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
        async with self.engine.begin() as conn:
            # Delete container rows first (no FK, but keeps data consistent)
            await conn.execute(
                sa.delete(container_samples).where(container_samples.c.sampled_at < cutoff)
            )
            result_sys = await conn.execute(
                sa.delete(system_samples).where(system_samples.c.sampled_at < cutoff)
            )
        return result_sys.rowcount or 0

    async def status(self) -> SamplerStatus:
        async with self.engine.connect() as conn:
            count = (
                await conn.execute(
                    sa.select(sa.func.count()).select_from(system_samples)
                )
            ).scalar() or 0
            last_at = (
                await conn.execute(
                    sa.select(sa.func.max(system_samples.c.sampled_at))
                )
            ).scalar()
        return SamplerStatus(
            running=False,
            last_sample_at=last_at,
            sample_count=int(count),
            retention_days=7,
            reader_errors={},
        )

    async def history(self, window: str, metric: str) -> HistorySeries:
        now = datetime.now(timezone.utc)
        spec: dict[str, tuple[datetime, int]] = {
            "1h":  (now - timedelta(hours=1),   60),
            "24h": (now - timedelta(hours=24),  300),
            "7d":  (now - timedelta(days=7),    1800),
        }
        since, interval = spec[window]

        if metric in ("cpu", "memory", "disk"):
            column = {
                "cpu": system_samples.c.cpu_percent,
                "memory": system_samples.c.mem_used_bytes,
                "disk": system_samples.c.disk_used_bytes,
            }[metric]
            bucket = sa.func.to_timestamp(
                sa.func.floor(sa.extract("epoch", system_samples.c.sampled_at) / interval) * interval
            )
            stmt = (
                sa.select(bucket.label("t"), sa.func.avg(column).label("v"))
                .where(system_samples.c.sampled_at >= since)
                .group_by("t")
                .order_by("t")
            )
            async with self.engine.connect() as conn:
                rows = (await conn.execute(stmt)).all()
            points = [
                [r._mapping["t"].isoformat(), float(r._mapping["v"]) if r._mapping["v"] is not None else None]
                for r in rows
            ]
            return HistorySeries(
                window=window,
                interval_seconds=interval,
                series=[{"name": metric, "points": points}],
            )

        # Container CPU metric
        bucket = sa.func.to_timestamp(
            sa.func.floor(sa.extract("epoch", container_samples.c.sampled_at) / interval) * interval
        )
        stmt = (
            sa.select(
                bucket.label("t"),
                container_samples.c.container_name.label("name"),
                sa.func.avg(container_samples.c.cpu_percent).label("v"),
            )
            .where(container_samples.c.sampled_at >= since)
            .group_by("t", container_samples.c.container_name)
            .order_by(container_samples.c.container_name, "t")
        )
        async with self.engine.connect() as conn:
            rows = (await conn.execute(stmt)).all()
        grouped: dict[str, list] = {}
        for r in rows:
            grouped.setdefault(r._mapping["name"], []).append(
                [r._mapping["t"].isoformat(), float(r._mapping["v"]) if r._mapping["v"] is not None else None]
            )
        return HistorySeries(
            window=window,
            interval_seconds=interval,
            series=[{"name": n, "points": pts} for n, pts in grouped.items()],
        )


class PostgresDatabaseInspector(DatabaseInspector):
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def database_size(self) -> int:
        async with self.engine.connect() as conn:
            result = await conn.execute(sa.text("SELECT pg_database_size(current_database())"))
            return int(result.scalar() or 0)

    async def top_tables(self, limit: int = 20) -> list[TableSize]:
        query = sa.text(
            """
            SELECT
              c.relname AS name,
              pg_total_relation_size(c.oid) AS size_bytes,
              c.reltuples::bigint AS row_estimate
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE c.relkind = 'r'
              AND n.nspname = 'public'
            ORDER BY size_bytes DESC
            LIMIT :limit
            """
        )
        async with self.engine.connect() as conn:
            rows = (await conn.execute(query, {"limit": limit})).all()
        return [
            TableSize(name=r.name, size_bytes=int(r.size_bytes), row_estimate=int(r.row_estimate))
            for r in rows
        ]
