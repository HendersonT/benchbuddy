from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    AssignmentCreate,
    AssignmentDetailResponse,
    AssignmentProgressResponse,
    AssignmentResponse,
    ChecklistCreate,
    ChecklistDetailResponse,
    ChecklistItemResponse,
    ChecklistResponse,
    CompleteItemRequest,
    Meta,
)
from src.dependencies import get_onboarding_service, get_wiki_service
from src.domain.onboarding.services import OnboardingService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1/onboarding", tags=["onboarding"])


def _checklist_link_text(checklist, items: list) -> str:
    parts = [checklist.description or ""]
    for it in items:
        if isinstance(it, dict):
            parts.append(it.get("description") or "")
        else:
            parts.append(getattr(it, "description", "") or "")
    return "\n\n".join(p for p in parts if p)


@router.get("/checklists")
async def list_checklists(
    service: OnboardingService = Depends(get_onboarding_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[ChecklistResponse]]:
    checklists = await service.list_checklists()
    return ApiResponse(
        data=[
            ChecklistResponse.model_validate(c, from_attributes=True)
            for c in checklists
        ],
    )


@router.post("/checklists", status_code=201)
async def create_checklist(
    body: ChecklistCreate,
    service: OnboardingService = Depends(get_onboarding_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[ChecklistResponse]:
    items = [item.model_dump() for item in body.items]
    checklist = await service.create_checklist(
        name=body.name,
        role=body.role,
        description=body.description,
        items=items,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown(
        "checklist", checklist.id, _checklist_link_text(checklist, items)
    )
    return ApiResponse(
        data=ChecklistResponse.model_validate(checklist, from_attributes=True),
    )


@router.get("/checklists/{checklist_id}")
async def get_checklist(
    checklist_id: UUID,
    service: OnboardingService = Depends(get_onboarding_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[ChecklistDetailResponse]:
    from src.domain.onboarding.errors import ChecklistNotFoundError

    checklist = await service.get_checklist(checklist_id)
    if checklist is None:
        raise ChecklistNotFoundError(checklist_id)
    items = await service.get_checklist_items(checklist_id)
    return ApiResponse(
        data=ChecklistDetailResponse(
            checklist=ChecklistResponse.model_validate(
                checklist, from_attributes=True
            ),
            items=[
                ChecklistItemResponse.model_validate(i, from_attributes=True)
                for i in items
            ],
        ),
    )


@router.post("/assignments", status_code=201)
async def create_assignment(
    body: AssignmentCreate,
    service: OnboardingService = Depends(get_onboarding_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[AssignmentResponse]:
    assignment = await service.assign_checklist(
        checklist_id=body.checklist_id,
        user_id=body.user_id,
        assigned_by=body.assigned_by or str(user.id),
        due_date=body.due_date,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=AssignmentResponse.model_validate(assignment, from_attributes=True),
    )


@router.get("/assignments")
async def list_assignments(
    user_id: UUID | None = None,
    status: str | None = None,
    service: OnboardingService = Depends(get_onboarding_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[AssignmentResponse]]:
    assignments = await service.list_assignments(user_id=user_id, status=status)
    return ApiResponse(
        data=[
            AssignmentResponse.model_validate(a, from_attributes=True)
            for a in assignments
        ],
    )


@router.get("/assignments/{assignment_id}")
async def get_assignment(
    assignment_id: UUID,
    service: OnboardingService = Depends(get_onboarding_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[AssignmentDetailResponse]:
    from src.domain.onboarding.errors import AssignmentNotFoundError

    assignment = await service.get_assignment(assignment_id)
    if assignment is None:
        raise AssignmentNotFoundError(assignment_id)
    progress = await service.get_assignment_progress(assignment_id)
    return ApiResponse(
        data=AssignmentDetailResponse(
            assignment=AssignmentResponse.model_validate(
                assignment, from_attributes=True
            ),
            progress=[
                AssignmentProgressResponse.model_validate(p, from_attributes=True)
                for p in progress
            ],
        ),
    )


@router.post("/assignments/{assignment_id}/items/{item_id}/complete", status_code=201)
async def complete_item(
    assignment_id: UUID,
    item_id: UUID,
    body: CompleteItemRequest,
    service: OnboardingService = Depends(get_onboarding_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[AssignmentProgressResponse]:
    assignment = await service.get_assignment(assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")
    if assignment.user_id != user.id and user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only the assignee or an admin can complete items on this assignment",
        )
    progress = await service.complete_item(
        assignment_id=assignment_id,
        item_id=item_id,
        completed_by=str(user.id),
        notes=body.notes,
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=AssignmentProgressResponse.model_validate(
            progress, from_attributes=True
        ),
    )


@router.post("/assignments/{assignment_id}/items/{item_id}/verify")
async def verify_item(
    assignment_id: UUID,
    item_id: UUID,
    service: OnboardingService = Depends(get_onboarding_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[AssignmentProgressResponse]:
    progress = await service.verify_item(
        assignment_id=assignment_id,
        item_id=item_id,
        verified_by=str(user.id),
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=AssignmentProgressResponse.model_validate(
            progress, from_attributes=True
        ),
    )
