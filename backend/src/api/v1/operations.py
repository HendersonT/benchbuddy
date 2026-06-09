from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    ChoreCompleteRequest,
    ChoreCompletionResponse,
    ChoreCreate,
    ChoreDashboardResponse,
    ChoreResponse,
    ChoreUpdate,
    EquipmentCreate,
    EquipmentResponse,
    EquipmentUpdate,
    MaintenanceLogCreate,
    MaintenanceLogResponse,
    Meta,
)
from src.dependencies import get_operations_service, get_wiki_service
from src.domain.operations.errors import ChoreNotFoundError, EquipmentNotFoundError
from src.domain.operations.services import OperationsService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["operations"])


# ---------------------------------------------------------------------------
# Chore deprecation (Phase 5 Deploy 2)
# ---------------------------------------------------------------------------

# Chores are migrating into the Task system. The legacy /chores* endpoints keep
# returning 200 + full data during the grace window, but carry RFC 8594
# Deprecation/Sunset headers + a Link to the successor resource so API clients
# can detect the move. Headers are set on the INJECTED Response object — do NOT
# return a new Response (that discards header mutations; see project pitfall
# feedback_fastapi_response_cookie_pitfall.md).
#
# OPERATOR TODO: Deploy 3 (chore retirement) lands ~2 weeks after Deploy 2.
# Update CHORE_SUNSET to the actual planned Deploy-3 date at deploy time. The
# value below is deploy_date(2026-05-29) + 14 days = 2026-06-12.
CHORE_SUNSET = "Fri, 12 Jun 2026 00:00:00 GMT"
CHORE_SUCCESSOR_LINK = '</api/v1/tasks>; rel="successor-version"'


def deprecate_chores(response: Response) -> None:
    """Stamp the legacy chore routes with deprecation headers (in place)."""
    response.headers["Deprecation"] = "true"
    response.headers["Sunset"] = CHORE_SUNSET
    response.headers["Link"] = CHORE_SUCCESSOR_LINK


# ---------------------------------------------------------------------------
# Chores
# ---------------------------------------------------------------------------


@router.post("/chores", status_code=201, dependencies=[Depends(deprecate_chores)])
async def create_chore(
    body: ChoreCreate,
    service: OperationsService = Depends(get_operations_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ChoreResponse]:
    chore = await service.create_chore(
        name=body.name,
        description=body.description,
        category=body.category,
        frequency=body.frequency,
        rotation=body.rotation,
        custom_interval_days=body.custom_interval_days,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown("chore", chore.id, chore.description or "")
    return ApiResponse(
        data=ChoreResponse.model_validate(chore, from_attributes=True),
    )


@router.get("/chores", dependencies=[Depends(deprecate_chores)])
async def list_chores(
    category: str | None = None,
    is_active: bool = True,
    limit: int = Query(default=50, le=200),
    service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ChoreResponse]]:
    chores = await service.list_chores(
        category=category, is_active=is_active, limit=limit,
    )
    return ApiResponse(
        data=[ChoreResponse.model_validate(c, from_attributes=True) for c in chores],
        meta=Meta(total=len(chores)),
    )


@router.get("/chores/dashboard", dependencies=[Depends(deprecate_chores)])
async def chore_dashboard(
    service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[ChoreDashboardResponse]:
    dashboard = await service.get_chore_dashboard()
    return ApiResponse(
        data=ChoreDashboardResponse(
            due=[ChoreResponse.model_validate(c, from_attributes=True) for c in dashboard["due"]],
            upcoming=[ChoreResponse.model_validate(c, from_attributes=True) for c in dashboard["upcoming"]],
        ),
    )


@router.get("/chores/{chore_id}", dependencies=[Depends(deprecate_chores)])
async def get_chore(
    chore_id: UUID,
    service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[ChoreResponse]:
    chore = await service.get_chore(chore_id)
    if chore is None:
        raise ChoreNotFoundError(chore_id)
    return ApiResponse(
        data=ChoreResponse.model_validate(chore, from_attributes=True),
    )


@router.patch("/chores/{chore_id}", dependencies=[Depends(deprecate_chores)])
async def update_chore(
    chore_id: UUID,
    body: ChoreUpdate,
    service: OperationsService = Depends(get_operations_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ChoreResponse]:
    chore = await service.get_chore(chore_id)
    if chore is None:
        raise ChoreNotFoundError(chore_id)

    updates = body.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(chore, field_name, value)
    chore.updated_by = str(user.id)

    updated = await service.update_chore(chore)
    if "description" in updates:
        await wiki.sync_links_from_markdown(
            "chore", updated.id, updated.description or ""
        )
    return ApiResponse(
        data=ChoreResponse.model_validate(updated, from_attributes=True),
    )


@router.post("/chores/{chore_id}/complete", dependencies=[Depends(deprecate_chores)])
async def complete_chore(
    chore_id: UUID,
    body: ChoreCompleteRequest,
    service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ChoreResponse]:
    chore = await service.complete_chore(
        chore_id=chore_id, person=body.person, notes=body.notes, updated_by=str(user.id),
    )
    return ApiResponse(
        data=ChoreResponse.model_validate(chore, from_attributes=True),
    )


@router.get("/chores/{chore_id}/completions", dependencies=[Depends(deprecate_chores)])
async def get_chore_completions(
    chore_id: UUID,
    limit: int = Query(default=20, le=100),
    service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ChoreCompletionResponse]]:
    chore = await service.get_chore(chore_id)
    if chore is None:
        raise ChoreNotFoundError(chore_id)
    completions = await service.get_completions(chore_id, limit=limit)
    return ApiResponse(
        data=[ChoreCompletionResponse.model_validate(c, from_attributes=True) for c in completions],
        meta=Meta(total=len(completions)),
    )


# ---------------------------------------------------------------------------
# Equipment
# ---------------------------------------------------------------------------


@router.post("/equipment", status_code=201)
async def create_equipment(
    body: EquipmentCreate,
    service: OperationsService = Depends(get_operations_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[EquipmentResponse]:
    equip = await service.create_equipment(
        name=body.name,
        model=body.model,
        manufacturer=body.manufacturer,
        serial_number=body.serial_number,
        location_id=body.location_id,
        notes=body.notes,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown("equipment", equip.id, equip.notes or "")
    return ApiResponse(
        data=EquipmentResponse.model_validate(equip, from_attributes=True),
    )


@router.get("/equipment")
async def list_equipment(
    status: str | None = None,
    location_id: UUID | None = None,
    search: str | None = None,
    include_archived: bool = False,
    limit: int = Query(default=50, le=200),
    service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[EquipmentResponse]]:
    items = await service.list_equipment(
        status=status, location_id=location_id, search=search,
        include_archived=include_archived, limit=limit,
    )
    return ApiResponse(
        data=[EquipmentResponse.model_validate(e, from_attributes=True) for e in items],
        meta=Meta(total=len(items)),
    )


@router.get("/equipment/alerts")
async def equipment_alerts(
    within_days: int = Query(default=30, le=365),
    service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[EquipmentResponse]]:
    alerts = await service.get_equipment_alerts(within_days=within_days)
    return ApiResponse(
        data=[EquipmentResponse.model_validate(e, from_attributes=True) for e in alerts],
        meta=Meta(total=len(alerts)),
    )


@router.get("/equipment/{equipment_id}")
async def get_equipment(
    equipment_id: UUID,
    service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[EquipmentResponse]:
    equip = await service.get_equipment(equipment_id)
    if equip is None:
        raise EquipmentNotFoundError(equipment_id)
    return ApiResponse(
        data=EquipmentResponse.model_validate(equip, from_attributes=True),
    )


@router.patch("/equipment/{equipment_id}")
async def update_equipment(
    equipment_id: UUID,
    body: EquipmentUpdate,
    service: OperationsService = Depends(get_operations_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[EquipmentResponse]:
    equip = await service.get_equipment(equipment_id)
    if equip is None:
        raise EquipmentNotFoundError(equipment_id)

    updates = body.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(equip, field_name, value)
    equip.updated_by = str(user.id)

    updated = await service.update_equipment(equip)
    if "notes" in updates:
        await wiki.sync_links_from_markdown(
            "equipment", updated.id, updated.notes or ""
        )
    return ApiResponse(
        data=EquipmentResponse.model_validate(updated, from_attributes=True),
    )


@router.get("/equipment/{equipment_id}/maintenance")
async def get_maintenance_logs(
    equipment_id: UUID,
    limit: int = Query(default=20, le=100),
    service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[MaintenanceLogResponse]]:
    logs = await service.get_maintenance_logs(equipment_id, limit=limit)
    return ApiResponse(
        data=[MaintenanceLogResponse.model_validate(l, from_attributes=True) for l in logs],
        meta=Meta(total=len(logs)),
    )


@router.post("/equipment/{equipment_id}/maintenance", status_code=201)
async def log_maintenance(
    equipment_id: UUID,
    body: MaintenanceLogCreate,
    service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[MaintenanceLogResponse]:
    log = await service.log_maintenance(
        equipment_id=equipment_id,
        maintenance_type=body.maintenance_type,
        description=body.description,
        performed_by=body.performed_by,
        next_due=body.next_due,
        cost=body.cost,
        notes=body.notes,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=MaintenanceLogResponse.model_validate(log, from_attributes=True),
    )
