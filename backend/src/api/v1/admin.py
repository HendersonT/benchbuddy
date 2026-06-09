from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from src.api.auth import AuthUser, require_role
from src.api.schemas import (
    AdminSystemHistory,
    AdminSystemLive,
    AdminSystemStatus,
    AdminSystemStorage,
    ApiResponse,
    ContainerMetricsOut,
    HostMetricsOut,
    StorageBreakdownOut,
    TableSizeOut,
)
from src.dependencies import get_monitoring_service
from src.domain.monitoring.errors import InvalidMetricError, InvalidWindowError
from src.domain.monitoring.services import MonitoringService

router = APIRouter(prefix="/api/v1/admin/system", tags=["admin-system"])


def _host_out(h) -> HostMetricsOut:
    return HostMetricsOut(
        cpu_percent=h.cpu_percent, load_1=h.load_1,
        mem_total_bytes=h.mem_total_bytes, mem_used_bytes=h.mem_used_bytes,
        mem_cached_bytes=h.mem_cached_bytes, swap_used_bytes=h.swap_used_bytes,
        disk_total_bytes=h.disk_total_bytes, disk_used_bytes=h.disk_used_bytes,
    )


def _container_out(c) -> ContainerMetricsOut:
    return ContainerMetricsOut(
        container_name=c.container_name, cpu_percent=c.cpu_percent,
        mem_used_bytes=c.mem_used_bytes, mem_limit_bytes=c.mem_limit_bytes,
    )


def _tables_out(ts) -> list[TableSizeOut]:
    return [TableSizeOut(name=t.name, size_bytes=t.size_bytes,
                         row_estimate=t.row_estimate) for t in ts]


@router.get("/live")
async def get_live(
    service: MonitoringService = Depends(get_monitoring_service),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[AdminSystemLive]:
    snap = await service.get_live()
    return ApiResponse(data=AdminSystemLive(
        sampled_at=snap.sampled_at,
        host=_host_out(snap.host),
        containers=[_container_out(c) for c in snap.containers],
        storage=StorageBreakdownOut(buckets=snap.storage.buckets),
        top_tables=_tables_out(snap.top_tables),
    ))


@router.get("/history")
async def get_history(
    window: str = "1h",
    metric: str = "cpu",
    service: MonitoringService = Depends(get_monitoring_service),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[AdminSystemHistory]:
    try:
        hist = await service.get_history(window=window, metric=metric)
    except InvalidWindowError:
        raise HTTPException(status_code=400, detail=f"unsupported window: {window}")
    except InvalidMetricError:
        raise HTTPException(status_code=400, detail=f"unsupported metric: {metric}")
    return ApiResponse(data=AdminSystemHistory(
        window=hist.window, interval_seconds=hist.interval_seconds, series=hist.series,
    ))


@router.get("/storage")
async def get_storage(
    service: MonitoringService = Depends(get_monitoring_service),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[AdminSystemStorage]:
    view = await service.get_storage()
    return ApiResponse(data=AdminSystemStorage(
        disk_total_bytes=view.disk_total_bytes,
        disk_used_bytes=view.disk_used_bytes,
        disk_free_bytes=view.disk_free_bytes,
        breakdown=StorageBreakdownOut(buckets=view.breakdown.buckets),
        top_tables=_tables_out(view.top_tables),
    ))


@router.get("/status")
async def get_status(
    request: Request,
    service: MonitoringService = Depends(get_monitoring_service),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[AdminSystemStatus]:
    # Prefer the sampler's own service so we surface errors that the
    # background loop has accumulated; fall back to a fresh service
    # when the sampler isn't running (MONITORING_ENABLED=false).
    sampler = getattr(request.app.state, "monitoring_sampler", None)
    source = sampler.service if sampler else service
    status = await source.get_status()
    return ApiResponse(data=AdminSystemStatus(
        running=bool(sampler and sampler.running),
        last_sample_at=status.last_sample_at,
        sample_count=status.sample_count,
        retention_days=status.retention_days,
        reader_errors=status.reader_errors,
    ))
