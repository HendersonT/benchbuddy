from __future__ import annotations

from uuid import UUID

from src.domain.onboarding.entities import (
    AssignmentProgress,
    ChecklistItem,
    OnboardingAssignment,
    OnboardingChecklist,
)
from src.domain.onboarding.ports import OnboardingRepository


class InMemoryOnboardingRepository(OnboardingRepository):
    def __init__(self):
        self.checklists: dict[UUID, OnboardingChecklist] = {}
        self.items: dict[UUID, ChecklistItem] = {}
        self.assignments: dict[UUID, OnboardingAssignment] = {}
        self.progress: dict[UUID, AssignmentProgress] = {}

    async def get_checklist(self, checklist_id: UUID) -> OnboardingChecklist | None:
        return self.checklists.get(checklist_id)

    async def list_checklists(self) -> list[OnboardingChecklist]:
        return list(self.checklists.values())

    async def create_checklist(self, checklist: OnboardingChecklist) -> OnboardingChecklist:
        self.checklists[checklist.id] = checklist
        return checklist

    async def get_items(self, checklist_id: UUID) -> list[ChecklistItem]:
        items = [i for i in self.items.values() if i.checklist_id == checklist_id]
        items.sort(key=lambda i: i.order_index)
        return items

    async def create_item(self, item: ChecklistItem) -> ChecklistItem:
        self.items[item.id] = item
        return item

    async def get_item(self, item_id: UUID) -> ChecklistItem | None:
        return self.items.get(item_id)

    async def get_assignment(self, assignment_id: UUID) -> OnboardingAssignment | None:
        return self.assignments.get(assignment_id)

    async def list_assignments(
        self,
        user_id: UUID | None = None,
        status: str | None = None,
    ) -> list[OnboardingAssignment]:
        result = list(self.assignments.values())
        if user_id is not None:
            result = [a for a in result if a.user_id == user_id]
        if status is not None:
            result = [a for a in result if a.status == status]
        return result

    async def create_assignment(self, assignment: OnboardingAssignment) -> OnboardingAssignment:
        self.assignments[assignment.id] = assignment
        return assignment

    async def update_assignment(self, assignment: OnboardingAssignment) -> OnboardingAssignment:
        self.assignments[assignment.id] = assignment
        return assignment

    async def get_progress(self, assignment_id: UUID) -> list[AssignmentProgress]:
        return [p for p in self.progress.values() if p.assignment_id == assignment_id]

    async def get_progress_item(
        self, assignment_id: UUID, item_id: UUID
    ) -> AssignmentProgress | None:
        for p in self.progress.values():
            if p.assignment_id == assignment_id and p.item_id == item_id:
                return p
        return None

    async def create_progress(self, progress: AssignmentProgress) -> AssignmentProgress:
        self.progress[progress.id] = progress
        return progress

    async def update_progress(self, progress: AssignmentProgress) -> AssignmentProgress:
        self.progress[progress.id] = progress
        return progress
