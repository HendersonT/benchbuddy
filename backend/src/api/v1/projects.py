from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    ExperimentResponse,
    Meta,
    MilestoneCreate,
    MilestoneResponse,
    MilestoneUpdate,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from src.dependencies import get_experiment_service, get_project_service, get_wiki_service
from src.domain.experiments.services import ExperimentService
from src.domain.projects.errors import MilestoneNotFoundError, ProjectNotFoundError
from src.domain.projects.services import ProjectService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1", tags=["projects"])


def _project_link_text(project) -> str:
    parts = [project.description or "", project.notes or ""]
    return "\n\n".join(p for p in parts if p)


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


@router.post("/projects", status_code=201)
async def create_project(
    body: ProjectCreate,
    service: ProjectService = Depends(get_project_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ProjectResponse]:
    project = await service.create_project(
        name=body.name,
        pi=body.pi,
        description=body.description,
        start_date=body.start_date,
        target_end_date=body.target_end_date,
        notes=body.notes,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown(
        "project", project.id, _project_link_text(project)
    )
    return ApiResponse(
        data=ProjectResponse.model_validate(project, from_attributes=True),
    )


@router.get("/projects")
async def list_projects(
    status: str | None = None,
    search: str | None = None,
    include_archived: bool = False,
    cursor: str | None = None,
    limit: int = Query(default=50, le=200),
    service: ProjectService = Depends(get_project_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ProjectResponse]]:
    projects, next_cursor = await service.list_projects(
        status=status,
        search=search,
        include_archived=include_archived,
        cursor=cursor,
        limit=limit,
    )
    return ApiResponse(
        data=[ProjectResponse.model_validate(p, from_attributes=True) for p in projects],
        meta=Meta(cursor=next_cursor, has_more=next_cursor is not None),
    )


@router.get("/projects/{project_id}")
async def get_project(
    project_id: UUID,
    service: ProjectService = Depends(get_project_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[dict]:
    project = await service.get_project(project_id)
    if project is None:
        raise ProjectNotFoundError(project_id)

    milestones = await service.get_milestones(project_id)
    return ApiResponse(
        data={
            "project": ProjectResponse.model_validate(project, from_attributes=True).model_dump(mode="json"),
            "milestones": [
                MilestoneResponse.model_validate(m, from_attributes=True).model_dump(mode="json")
                for m in milestones
            ],
        },
    )


@router.patch("/projects/{project_id}")
async def update_project(
    project_id: UUID,
    body: ProjectUpdate,
    service: ProjectService = Depends(get_project_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ProjectResponse]:
    updates = body.model_dump(exclude_unset=True)
    project = await service.update_project(
        project_id=project_id, updated_by=str(user.id), **updates
    )
    if "description" in updates or "notes" in updates:
        await wiki.sync_links_from_markdown(
            "project", project.id, _project_link_text(project)
        )
    return ApiResponse(
        data=ProjectResponse.model_validate(project, from_attributes=True),
    )


@router.delete("/projects/{project_id}", status_code=204)
async def archive_project(
    project_id: UUID,
    service: ProjectService = Depends(get_project_service),
    user: AuthUser = Depends(require_writer),
) -> None:
    await service.archive_project(project_id, updated_by=str(user.id))


@router.post("/projects/{project_id}/complete")
async def complete_project(
    project_id: UUID,
    service: ProjectService = Depends(get_project_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ProjectResponse]:
    # ProjectHasPendingMilestonesError propagates to the global error handler (409).
    # ProjectNotFoundError propagates to the global error handler (404).
    project = await service.complete_project(project_id, updated_by=str(user.id))
    return ApiResponse(
        data=ProjectResponse.model_validate(project, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Milestones
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/milestones")
async def list_milestones(
    project_id: UUID,
    service: ProjectService = Depends(get_project_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[MilestoneResponse]]:
    project = await service.get_project(project_id)
    if project is None:
        raise ProjectNotFoundError(project_id)

    milestones = await service.get_milestones(project_id)
    return ApiResponse(
        data=[MilestoneResponse.model_validate(m, from_attributes=True) for m in milestones],
        meta=Meta(total=len(milestones)),
    )


@router.post("/projects/{project_id}/milestones", status_code=201)
async def create_milestone(
    project_id: UUID,
    body: MilestoneCreate,
    service: ProjectService = Depends(get_project_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[MilestoneResponse]:
    milestone = await service.add_milestone(
        project_id=project_id,
        title=body.title,
        description=body.description,
        due_date=body.due_date,
        sort_order=body.sort_order,
        dependencies=body.dependencies,
        assigned_to=body.assigned_to,
        notes=body.notes,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=MilestoneResponse.model_validate(milestone, from_attributes=True),
    )


@router.patch("/projects/{project_id}/milestones/{milestone_id}")
async def update_milestone(
    project_id: UUID,
    milestone_id: UUID,
    body: MilestoneUpdate,
    service: ProjectService = Depends(get_project_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[MilestoneResponse]:
    updates = body.model_dump(exclude_unset=True)
    milestone = await service.update_milestone(
        milestone_id=milestone_id, updated_by=str(user.id), **updates
    )
    return ApiResponse(
        data=MilestoneResponse.model_validate(milestone, from_attributes=True),
    )


@router.delete("/projects/{project_id}/milestones/{milestone_id}", status_code=204)
async def delete_milestone(
    project_id: UUID,
    milestone_id: UUID,
    service: ProjectService = Depends(get_project_service),
    user: AuthUser = Depends(require_writer),
) -> None:
    await service.delete_milestone(milestone_id)


@router.post("/projects/{project_id}/milestones/{milestone_id}/complete")
async def complete_milestone(
    project_id: UUID,
    milestone_id: UUID,
    service: ProjectService = Depends(get_project_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[MilestoneResponse]:
    milestone = await service.complete_milestone(
        milestone_id, updated_by=str(user.id)
    )
    return ApiResponse(
        data=MilestoneResponse.model_validate(milestone, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Gantt
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/gantt")
async def get_gantt_data(
    project_id: UUID,
    service: ProjectService = Depends(get_project_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[MilestoneResponse]]:
    milestones = await service.get_gantt_data(project_id)
    return ApiResponse(
        data=[MilestoneResponse.model_validate(m, from_attributes=True) for m in milestones],
        meta=Meta(total=len(milestones)),
    )


# ---------------------------------------------------------------------------
# Project Experiments (cross-domain composition at API layer)
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/experiments")
async def list_project_experiments(
    project_id: UUID,
    cursor: str | None = None,
    limit: int = Query(default=50, le=200),
    project_service: ProjectService = Depends(get_project_service),
    experiment_service: ExperimentService = Depends(get_experiment_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ExperimentResponse]]:
    # Verify the project exists
    project = await project_service.get_project(project_id)
    if project is None:
        raise ProjectNotFoundError(project_id)

    experiments, next_cursor = await experiment_service.list_experiments(
        project_id=project_id,
        cursor=cursor,
        limit=limit,
    )
    return ApiResponse(
        data=[ExperimentResponse.model_validate(e, from_attributes=True) for e in experiments],
        meta=Meta(cursor=next_cursor, has_more=next_cursor is not None),
    )
