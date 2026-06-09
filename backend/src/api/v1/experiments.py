from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    ExperimentCreate,
    ExperimentMaterialCreate,
    ExperimentMaterialResponse,
    ExperimentMaterialUpdate,
    ExperimentResponse,
    ExperimentResultCreate,
    ExperimentResultResponse,
    ExperimentUpdate,
    Meta,
)
from src.dependencies import get_experiment_service, get_wiki_service
from src.domain.experiments.errors import ExperimentNotFoundError
from src.domain.experiments.services import ExperimentService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["experiments"])


# ---------------------------------------------------------------------------
# Experiments
# ---------------------------------------------------------------------------


@router.post("/experiments", status_code=201)
async def create_experiment(
    body: ExperimentCreate,
    service: ExperimentService = Depends(get_experiment_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ExperimentResponse]:
    exp = await service.create_experiment(
        title=body.title,
        experimenter=body.experimenter,
        protocol_version_id=body.protocol_version_id,
        project_id=body.project_id,
        notes=body.notes,
        tags=body.tags,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown("experiment", exp.id, exp.notes or "")
    return ApiResponse(
        data=ExperimentResponse.model_validate(exp, from_attributes=True),
    )


@router.get("/experiments")
async def list_experiments(
    project_id: UUID | None = None,
    experimenter: str | None = None,
    protocol_id: UUID | None = None,
    status: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None,
    cursor: str | None = None,
    limit: int = Query(default=50, le=200),
    service: ExperimentService = Depends(get_experiment_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ExperimentResponse]]:
    exps, next_cursor = await service.list_experiments(
        project_id=project_id,
        experimenter=experimenter,
        protocol_id=protocol_id,
        status=status,
        date_from=date_from,
        date_to=date_to,
        search=search,
        cursor=cursor,
        limit=limit,
    )
    return ApiResponse(
        data=[ExperimentResponse.model_validate(e, from_attributes=True) for e in exps],
        meta=Meta(cursor=next_cursor, has_more=next_cursor is not None),
    )


@router.get("/experiments/{experiment_id}")
async def get_experiment(
    experiment_id: UUID,
    service: ExperimentService = Depends(get_experiment_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[ExperimentResponse]:
    exp = await service.get_experiment(experiment_id)
    if exp is None:
        raise ExperimentNotFoundError(experiment_id)
    return ApiResponse(
        data=ExperimentResponse.model_validate(exp, from_attributes=True),
    )


@router.patch("/experiments/{experiment_id}")
async def update_experiment(
    experiment_id: UUID,
    body: ExperimentUpdate,
    service: ExperimentService = Depends(get_experiment_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ExperimentResponse]:
    updates = body.model_dump(exclude_unset=True)
    exp = await service.update_experiment(
        experiment_id=experiment_id,
        updated_by=str(user.id),
        **updates,
    )
    if "notes" in updates:
        await wiki.sync_links_from_markdown("experiment", exp.id, exp.notes or "")
    return ApiResponse(
        data=ExperimentResponse.model_validate(exp, from_attributes=True),
    )


@router.post("/experiments/{experiment_id}/complete")
async def complete_experiment(
    experiment_id: UUID,
    service: ExperimentService = Depends(get_experiment_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ExperimentResponse]:
    exp = await service.complete_experiment(experiment_id)
    return ApiResponse(
        data=ExperimentResponse.model_validate(exp, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------


@router.get("/experiments/{experiment_id}/materials")
async def list_materials(
    experiment_id: UUID,
    service: ExperimentService = Depends(get_experiment_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ExperimentMaterialResponse]]:
    materials = await service.get_materials(experiment_id)
    return ApiResponse(
        data=[
            ExperimentMaterialResponse.model_validate(m, from_attributes=True)
            for m in materials
        ],
    )


@router.post("/experiments/{experiment_id}/materials", status_code=201)
async def add_material(
    experiment_id: UUID,
    body: ExperimentMaterialCreate,
    service: ExperimentService = Depends(get_experiment_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ExperimentMaterialResponse]:
    material = await service.add_material(
        experiment_id=experiment_id,
        part_id=body.part_id,
        stock_item_id=body.stock_item_id,
        planned_quantity=body.planned_quantity,
        actual_quantity=body.actual_quantity,
        unit=body.unit,
        performed_by=str(user.id),
        lot_number=body.lot_number,
        notes=body.notes,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=ExperimentMaterialResponse.model_validate(material, from_attributes=True),
    )


@router.patch("/experiments/{experiment_id}/materials/{material_id}")
async def update_material(
    experiment_id: UUID,
    material_id: UUID,
    body: ExperimentMaterialUpdate,
    service: ExperimentService = Depends(get_experiment_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ExperimentMaterialResponse]:
    # Get existing materials for this experiment
    materials = await service.get_materials(experiment_id)
    target = None
    for m in materials:
        if m.id == material_id:
            target = m
            break
    if target is None:
        from src.domain.experiments.errors import MaterialNotFoundError
        raise MaterialNotFoundError(material_id)

    updates = body.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(target, field_name, value)
    target.updated_by = str(user.id)

    updated = await service.update_material(target)
    return ApiResponse(
        data=ExperimentMaterialResponse.model_validate(updated, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------


@router.get("/experiments/{experiment_id}/results")
async def list_results(
    experiment_id: UUID,
    service: ExperimentService = Depends(get_experiment_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ExperimentResultResponse]]:
    results = await service.get_results(experiment_id)
    return ApiResponse(
        data=[
            ExperimentResultResponse.model_validate(r, from_attributes=True)
            for r in results
        ],
    )


@router.post("/experiments/{experiment_id}/results", status_code=201)
async def add_result(
    experiment_id: UUID,
    body: ExperimentResultCreate,
    service: ExperimentService = Depends(get_experiment_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ExperimentResultResponse]:
    result = await service.record_result(
        experiment_id=experiment_id,
        result_type=body.result_type,
        title=body.title,
        description=body.description,
        file_path=body.file_path,
        data=body.data,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=ExperimentResultResponse.model_validate(result, from_attributes=True),
    )


@router.delete("/experiments/{experiment_id}/results/{result_id}", status_code=204)
async def delete_result(
    experiment_id: UUID,
    result_id: UUID,
    service: ExperimentService = Depends(get_experiment_service),
    user: AuthUser = Depends(require_writer),
) -> None:
    await service.delete_result(result_id)
