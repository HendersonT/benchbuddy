from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    AgentLogExperimentRequest,
    AgentLogExperimentResponse,
    AgentLogTaskAttachment,
    AgentLogTaskRequest,
    AgentLogTaskResponse,
    AgentLogTaskUnresolved,
    AgentResolvedMaterial,
    ApiResponse,
    ChoreResponse,
    EquipmentResponse,
    ExperimentResponse,
    StockItemResponse,
    TransactionResponse,
)
from src.dependencies import (
    get_experiment_service,
    get_inventory_service,
    get_operations_service,
    get_protocol_service,
    get_task_service,
    get_user_repository,
    get_wiki_service,
)
from src.domain.experiments.services import ExperimentService
from src.domain.inventory.services import InventoryService
from src.domain.operations.services import OperationsService
from src.domain.protocols.services import ProtocolService
from src.domain.tasks.services import TaskService
from src.domain.wiki.services import WikiService
from src.api.v1.tasks import _summarize

router = APIRouter(prefix="/api/v1/agent", tags=["agent"])


@router.post("/log-experiment", status_code=201)
async def log_experiment(
    body: AgentLogExperimentRequest,
    experiment_service: ExperimentService = Depends(get_experiment_service),
    inventory_service: InventoryService = Depends(get_inventory_service),
    protocol_service: ProtocolService = Depends(get_protocol_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[AgentLogExperimentResponse]:
    # 1. Resolve protocol name → latest version ID
    protocol_version_id = None
    if body.protocol_name:
        protocols, _ = await protocol_service.list_protocols(search=body.protocol_name, limit=1)
        if protocols:
            protocol = protocols[0]
            latest_version = await protocol_service.get_latest_version(protocol.id)
            if latest_version:
                protocol_version_id = latest_version.id

    # 2. Resolve part names → part IDs.
    # Unresolved names must not be echoed back: a probing caller could otherwise
    # enumerate which inventory items exist by submitting candidate names.
    resolved_materials: list[AgentResolvedMaterial] = []
    has_unresolved_materials = False

    for input_mat in body.materials:
        parts = await inventory_service.search_parts(input_mat.part_name, limit=1)
        if parts:
            resolved_materials.append(AgentResolvedMaterial(
                part_name=input_mat.part_name,
                part_id=parts[0].id,
                quantity=input_mat.quantity,
                unit=input_mat.unit,
            ))
        else:
            has_unresolved_materials = True

    if has_unresolved_materials:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "One or more materials could not be resolved",
                "unresolved_materials": True,
            },
        )

    # 3. Pre-resolve best stock items for each resolved material
    materials_for_service: list[dict] = []
    for resolved_mat in resolved_materials:
        stock_item_id = None
        try:
            stock_items_list = await inventory_service.get_stock_items(resolved_mat.part_id)
            # si.quantity is Decimal; resolved_mat.quantity is float from the
            # request schema — compare as Decimal to stay precise.
            needed_qty = Decimal(str(resolved_mat.quantity))
            for si in stock_items_list:
                if (
                    si.status not in ("depleted", "expired")
                    and si.quantity >= needed_qty
                ):
                    stock_item_id = si.id
                    break
        except Exception:
            pass  # If lookup fails, proceed without deduction
        materials_for_service.append({
            "part_id": resolved_mat.part_id,
            "stock_item_id": stock_item_id,
            "planned_quantity": resolved_mat.quantity,
            "actual_quantity": resolved_mat.quantity,
            "unit": resolved_mat.unit,
            "performed_by": body.experimenter,
        })

    # 4. Create experiment + materials atomically — if any material write fails
    #    the experiment is rolled back via compensating delete.
    experiment, _ = await experiment_service.create_experiment_with_materials(
        title=body.title,
        experimenter=body.experimenter,
        materials=materials_for_service,
        protocol_version_id=protocol_version_id,
        notes=body.notes,
        created_by=str(user.id),
        updated_by=str(user.id),
    )

    return ApiResponse(
        data=AgentLogExperimentResponse(
            experiment=ExperimentResponse.model_validate(experiment, from_attributes=True),
            materials=resolved_materials,
        ),
    )


# ---------------------------------------------------------------------------
# GET /api/v1/agent/alerts
# ---------------------------------------------------------------------------


@router.get("/alerts")
async def agent_alerts(
    inventory_service: InventoryService = Depends(get_inventory_service),
    operations_service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[dict]:
    """Return all current alerts: low stock, expiring items, overdue chores, equipment certifications."""

    # Low-stock items with burn rate context
    raw_suggestions = await inventory_service.get_reorder_suggestions()
    low_stock = []
    for s in raw_suggestions:
        part = s["part"]
        low_stock.append({
            "part_id": str(part.id),
            "ipn": part.ipn,
            "name": part.name,
            "units": part.units,
            # Cast Decimal → float so the JSON envelope emits numbers.
            "reorder_threshold": float(part.reorder_threshold),
            "current_stock": float(s["current_stock"]),
            "burn_rate_per_day": s["burn_rate_per_day"],
            "projected_stockout_date": (
                s["projected_stockout_date"].isoformat()
                if s["projected_stockout_date"] is not None
                else None
            ),
        })

    # Expiring stock items (within 30 days)
    expiring_raw = await inventory_service.get_expiring_items(within_days=30)
    expiring_items = [
        StockItemResponse.model_validate(si, from_attributes=True).model_dump(mode="json")
        for si in expiring_raw
    ]

    # Overdue chores from dashboard
    dashboard = await operations_service.get_chore_dashboard()
    due_chores = dashboard.get("due", [])
    overdue_chores = [
        ChoreResponse.model_validate(c, from_attributes=True).model_dump(mode="json")
        for c in due_chores
    ]

    # Equipment certification alerts
    equipment_alerts_raw = await operations_service.get_equipment_alerts()
    equipment_alerts = [
        EquipmentResponse.model_validate(e, from_attributes=True).model_dump(mode="json")
        for e in equipment_alerts_raw
    ]

    return ApiResponse(
        data={
            "low_stock": low_stock,
            "expiring_items": expiring_items,
            "overdue_chores": overdue_chores,
            "equipment_alerts": equipment_alerts,
        },
    )


# ---------------------------------------------------------------------------
# GET /api/v1/agent/daily-summary
# ---------------------------------------------------------------------------


@router.get("/daily-summary")
async def agent_daily_summary(
    experiment_service: ExperimentService = Depends(get_experiment_service),
    inventory_service: InventoryService = Depends(get_inventory_service),
    operations_service: OperationsService = Depends(get_operations_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[dict]:
    """Return today's activity: experiments, stock changes, chores completed."""

    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Recent experiments (last 24h)
    experiments, _ = await experiment_service.list_experiments(
        date_from=today_start,
        limit=50,
    )
    experiments_today = [
        ExperimentResponse.model_validate(e, from_attributes=True).model_dump(mode="json")
        for e in experiments
    ]

    # Recent stock transactions (limit 20)
    transactions = await inventory_service.get_transactions(limit=20)
    stock_changes = [
        TransactionResponse.model_validate(t, from_attributes=True).model_dump(mode="json")
        for t in transactions
    ]

    # Chores completed today — derive from chore dashboard
    # Due chores that were completed recently (last_completed_at >= today_start)
    dashboard = await operations_service.get_chore_dashboard()
    all_chores = dashboard.get("due", []) + dashboard.get("upcoming", [])
    chores_completed = []
    for chore in all_chores:
        if (
            chore.last_completed_at is not None
            and chore.last_completed_at >= today_start
        ):
            chores_completed.append(
                ChoreResponse.model_validate(chore, from_attributes=True).model_dump(mode="json")
            )

    return ApiResponse(
        data={
            "experiments_today": experiments_today,
            "stock_changes": stock_changes,
            "chores_completed": chores_completed,
        },
    )


# ---------------------------------------------------------------------------
# POST /api/v1/agent/log-task
# ---------------------------------------------------------------------------


@router.post(
    "/log-task",
    response_model=ApiResponse[AgentLogTaskResponse],
    status_code=201,
)
async def log_task(
    body: AgentLogTaskRequest,
    user: AuthUser = Depends(require_writer),
    svc: TaskService = Depends(get_task_service),
    user_repo=Depends(get_user_repository),
    wiki: WikiService = Depends(get_wiki_service),
) -> ApiResponse[AgentLogTaskResponse]:
    """Create a task with name-resolution for assignees and attachments.

    Assignees are matched by first name (case-insensitive) against all users.
    Attachments are matched by exact entity name within the given entity type.
    Unresolved assignees cause a 422; unresolved attachments are reported in
    the response without echoing back the submitted names.
    """
    # Resolve assignees: try full name match first, then first-name match.
    all_users = await user_repo.list_users()
    name_to_user = {u.name.lower(): u for u in all_users}
    first_name_to_user = {u.name.split()[0].lower(): u for u in all_users}

    resolved_user_ids: list[UUID] = []
    has_unresolved_assignees = False
    for name in body.assignees:
        u = name_to_user.get(name.lower()) or first_name_to_user.get(name.lower())
        if u is None:
            has_unresolved_assignees = True
        else:
            resolved_user_ids.append(u.id)

    if has_unresolved_assignees:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "One or more assignees could not be resolved",
                "unresolved_assignees": True,
            },
        )

    # Resolve attachments by entity type + name.
    unresolved_attachments: list[AgentLogTaskAttachment] = []
    resolved_attachments: list[tuple[str, UUID]] = []
    for att in body.attachments:
        target_id = await wiki.find_entity_id_by_name(att.type, att.name)
        if target_id is None:
            unresolved_attachments.append(att)
        else:
            resolved_attachments.append((att.type, target_id))

    # Create the task.
    task = await svc.create_task(
        title=body.title,
        description=body.description,
        priority=body.priority,
        due_date=body.due_date,
        tags=body.tags,
        created_by=user.name,
    )

    # Wire up resolved assignees and attachments.
    for uid in resolved_user_ids:
        await svc.add_assignee(task.id, uid, assigned_by=user.id)
    for entity_type, entity_id in resolved_attachments:
        await svc.attach_to(task.id, entity_type, entity_id, attached_by=user.id)

    return ApiResponse(
        data=AgentLogTaskResponse(
            task=await _summarize(svc, task),
            unresolved=AgentLogTaskUnresolved(
                attachments=unresolved_attachments,
            ),
        )
    )
