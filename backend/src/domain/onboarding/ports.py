from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from src.domain.onboarding.entities import (
    AssignmentProgress,
    ChecklistItem,
    OnboardingAssignment,
    OnboardingChecklist,
)


class OnboardingRepository(ABC):
    # ── Checklists ──

    @abstractmethod
    async def get_checklist(self, checklist_id: UUID) -> OnboardingChecklist | None: ...

    @abstractmethod
    async def list_checklists(self) -> list[OnboardingChecklist]: ...

    @abstractmethod
    async def create_checklist(self, checklist: OnboardingChecklist) -> OnboardingChecklist: ...

    # ── Checklist Items ──

    @abstractmethod
    async def get_items(self, checklist_id: UUID) -> list[ChecklistItem]: ...

    @abstractmethod
    async def create_item(self, item: ChecklistItem) -> ChecklistItem: ...

    @abstractmethod
    async def get_item(self, item_id: UUID) -> ChecklistItem | None: ...

    # ── Assignments ──

    @abstractmethod
    async def get_assignment(self, assignment_id: UUID) -> OnboardingAssignment | None: ...

    @abstractmethod
    async def list_assignments(
        self,
        user_id: UUID | None = None,
        status: str | None = None,
    ) -> list[OnboardingAssignment]: ...

    @abstractmethod
    async def create_assignment(self, assignment: OnboardingAssignment) -> OnboardingAssignment: ...

    @abstractmethod
    async def update_assignment(self, assignment: OnboardingAssignment) -> OnboardingAssignment: ...

    # ── Progress ──

    @abstractmethod
    async def get_progress(self, assignment_id: UUID) -> list[AssignmentProgress]: ...

    @abstractmethod
    async def get_progress_item(
        self, assignment_id: UUID, item_id: UUID
    ) -> AssignmentProgress | None: ...

    @abstractmethod
    async def create_progress(self, progress: AssignmentProgress) -> AssignmentProgress: ...

    @abstractmethod
    async def update_progress(self, progress: AssignmentProgress) -> AssignmentProgress: ...
