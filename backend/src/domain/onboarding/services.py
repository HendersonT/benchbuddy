from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from src.domain.onboarding.entities import (
    AssignmentProgress,
    ChecklistItem,
    OnboardingAssignment,
    OnboardingChecklist,
)
from src.domain.onboarding.errors import (
    AssignmentNotFoundError,
    ChecklistNotFoundError,
    ItemAlreadyCompletedError,
    ItemNotFoundError,
    SelfVerificationError,
)
from src.domain.onboarding.ports import OnboardingRepository


class OnboardingService:
    def __init__(self, repo: OnboardingRepository):
        self._repo = repo

    async def create_checklist(
        self,
        name: str,
        role: str,
        description: str = "",
        items: list[dict] | None = None,
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> OnboardingChecklist:
        effective_updated_by = updated_by if updated_by is not None else created_by
        checklist = OnboardingChecklist(
            name=name,
            role=role,
            description=description,
            created_by=created_by,
            updated_by=effective_updated_by,
        )
        checklist = await self._repo.create_checklist(checklist)

        for i, item_data in enumerate(items or []):
            item = ChecklistItem(
                checklist_id=checklist.id,
                title=item_data.get("title", ""),
                description=item_data.get("description", ""),
                category=item_data.get("category", "general"),
                order_index=item_data.get("order_index", i),
                estimated_minutes=item_data.get("estimated_minutes", 30),
                required=item_data.get("required", True),
                created_by=created_by,
                updated_by=effective_updated_by,
            )
            await self._repo.create_item(item)

        return checklist

    async def get_checklist(self, checklist_id: UUID) -> OnboardingChecklist | None:
        return await self._repo.get_checklist(checklist_id)

    async def list_checklists(self) -> list[OnboardingChecklist]:
        return await self._repo.list_checklists()

    async def get_checklist_items(self, checklist_id: UUID) -> list[ChecklistItem]:
        return await self._repo.get_items(checklist_id)

    async def assign_checklist(
        self,
        checklist_id: UUID,
        user_id: UUID,
        assigned_by: str,
        due_date: datetime | None = None,
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> OnboardingAssignment:
        checklist = await self._repo.get_checklist(checklist_id)
        if checklist is None:
            raise ChecklistNotFoundError(checklist_id)

        assignment = OnboardingAssignment(
            checklist_id=checklist_id,
            user_id=user_id,
            assigned_by=assigned_by,
            assigned_at=datetime.now(timezone.utc),
            due_date=due_date,
            status="in_progress",
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._repo.create_assignment(assignment)

    async def get_assignment(self, assignment_id: UUID) -> OnboardingAssignment | None:
        return await self._repo.get_assignment(assignment_id)

    async def list_assignments(
        self,
        user_id: UUID | None = None,
        status: str | None = None,
    ) -> list[OnboardingAssignment]:
        return await self._repo.list_assignments(user_id=user_id, status=status)

    async def get_assignment_progress(
        self, assignment_id: UUID
    ) -> list[AssignmentProgress]:
        assignment = await self._repo.get_assignment(assignment_id)
        if assignment is None:
            raise AssignmentNotFoundError(assignment_id)
        return await self._repo.get_progress(assignment_id)

    async def complete_item(
        self,
        assignment_id: UUID,
        item_id: UUID,
        completed_by: str,
        notes: str = "",
        updated_by: str | None = None,
    ) -> AssignmentProgress:
        assignment = await self._repo.get_assignment(assignment_id)
        if assignment is None:
            raise AssignmentNotFoundError(assignment_id)

        item = await self._repo.get_item(item_id)
        if item is None:
            raise ItemNotFoundError(item_id)

        existing = await self._repo.get_progress_item(assignment_id, item_id)
        if existing is not None and existing.completed_at is not None:
            raise ItemAlreadyCompletedError(item_id)

        now = datetime.now(timezone.utc)
        actor = updated_by if updated_by is not None else completed_by

        if existing is not None:
            existing.completed_at = now
            existing.completed_by = completed_by
            existing.notes = notes
            existing.updated_at = now
            existing.updated_by = actor
            progress = await self._repo.update_progress(existing)
        else:
            progress = AssignmentProgress(
                assignment_id=assignment_id,
                item_id=item_id,
                completed_at=now,
                completed_by=completed_by,
                notes=notes,
                created_by=actor,
                updated_by=actor,
            )
            progress = await self._repo.create_progress(progress)

        # Check if all required items are complete → auto-complete assignment
        await self._check_assignment_completion(assignment_id, updated_by=actor)

        return progress

    async def verify_item(
        self,
        assignment_id: UUID,
        item_id: UUID,
        verified_by: str,
        updated_by: str | None = None,
    ) -> AssignmentProgress:
        assignment = await self._repo.get_assignment(assignment_id)
        if assignment is None:
            raise AssignmentNotFoundError(assignment_id)

        existing = await self._repo.get_progress_item(assignment_id, item_id)
        if existing is None or existing.completed_at is None:
            raise ItemNotFoundError(item_id)

        # Cannot verify own item
        if existing.completed_by == verified_by:
            raise SelfVerificationError(item_id)

        existing.verified_by = verified_by
        existing.updated_at = datetime.now(timezone.utc)
        existing.updated_by = updated_by if updated_by is not None else verified_by
        return await self._repo.update_progress(existing)

    async def get_overdue_assignments(self) -> list[OnboardingAssignment]:
        assignments = await self._repo.list_assignments(status="in_progress")
        now = datetime.now(timezone.utc)
        return [a for a in assignments if a.due_date is not None and a.due_date < now]

    async def get_user_assignments(self, user_id: UUID) -> list[OnboardingAssignment]:
        return await self._repo.list_assignments(user_id=user_id)

    async def _check_assignment_completion(
        self, assignment_id: UUID, updated_by: str | None = None
    ) -> None:
        assignment = await self._repo.get_assignment(assignment_id)
        if assignment is None or assignment.status == "completed":
            return

        items = await self._repo.get_items(assignment.checklist_id)
        required_items = [i for i in items if i.required]

        progress_list = await self._repo.get_progress(assignment_id)
        completed_ids = {
            p.item_id for p in progress_list if p.completed_at is not None
        }

        all_required_done = all(i.id in completed_ids for i in required_items)
        if all_required_done and len(required_items) > 0:
            assignment.status = "completed"
            assignment.completed_at = datetime.now(timezone.utc)
            assignment.updated_at = datetime.now(timezone.utc)
            if updated_by is not None:
                assignment.updated_by = updated_by
            await self._repo.update_assignment(assignment)
