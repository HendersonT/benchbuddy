from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    assignment_progress,
    checklist_items,
    onboarding_assignments,
    onboarding_checklists,
)
from src.domain.onboarding.entities import (
    AssignmentProgress,
    ChecklistItem,
    OnboardingAssignment,
    OnboardingChecklist,
)
from src.domain.onboarding.ports import OnboardingRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PostgresOnboardingRepository(OnboardingRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_checklist(row) -> OnboardingChecklist:
        return OnboardingChecklist(
            id=row.id,
            name=row.name,
            role=row.role,
            description=row.description or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_item(row) -> ChecklistItem:
        return ChecklistItem(
            id=row.id,
            checklist_id=row.checklist_id,
            title=row.title,
            description=row.description or "",
            category=row.category or "general",
            order_index=row.order_index or 0,
            estimated_minutes=row.estimated_minutes or 30,
            required=row.required if row.required is not None else True,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_assignment(row) -> OnboardingAssignment:
        return OnboardingAssignment(
            id=row.id,
            checklist_id=row.checklist_id,
            user_id=row.user_id,
            assigned_by=row.assigned_by or "",
            assigned_at=row.assigned_at,
            due_date=row.due_date,
            completed_at=row.completed_at,
            status=row.status or "in_progress",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_progress(row) -> AssignmentProgress:
        return AssignmentProgress(
            id=row.id,
            assignment_id=row.assignment_id,
            item_id=row.item_id,
            completed_at=row.completed_at,
            completed_by=row.completed_by or "",
            notes=row.notes or "",
            verified_by=row.verified_by,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    # ── Checklists ──

    async def get_checklist(self, checklist_id: UUID) -> OnboardingChecklist | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(onboarding_checklists).where(
                    onboarding_checklists.c.id == checklist_id
                )
            )
            row = result.first()
            return self._row_to_checklist(row) if row else None

    async def list_checklists(self) -> list[OnboardingChecklist]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(onboarding_checklists).order_by(
                    onboarding_checklists.c.created_at
                )
            )
            return [self._row_to_checklist(r) for r in result.fetchall()]

    async def create_checklist(self, checklist: OnboardingChecklist) -> OnboardingChecklist:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(onboarding_checklists).values(
                    id=checklist.id,
                    name=checklist.name,
                    role=checklist.role,
                    description=checklist.description,
                    created_at=now,
                    updated_at=now,
                    created_by=checklist.created_by,
                    updated_by=checklist.updated_by,
                )
            )
        checklist.created_at = now
        checklist.updated_at = now
        return checklist

    # ── Items ──

    async def get_items(self, checklist_id: UUID) -> list[ChecklistItem]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(checklist_items)
                .where(checklist_items.c.checklist_id == checklist_id)
                .order_by(checklist_items.c.order_index)
            )
            return [self._row_to_item(r) for r in result.fetchall()]

    async def create_item(self, item: ChecklistItem) -> ChecklistItem:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(checklist_items).values(
                    id=item.id,
                    checklist_id=item.checklist_id,
                    title=item.title,
                    description=item.description,
                    category=item.category,
                    order_index=item.order_index,
                    estimated_minutes=item.estimated_minutes,
                    required=item.required,
                    created_at=now,
                    updated_at=now,
                    created_by=item.created_by,
                    updated_by=item.updated_by,
                )
            )
        item.created_at = now
        item.updated_at = now
        return item

    async def get_item(self, item_id: UUID) -> ChecklistItem | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(checklist_items).where(checklist_items.c.id == item_id)
            )
            row = result.first()
            return self._row_to_item(row) if row else None

    # ── Assignments ──

    async def get_assignment(self, assignment_id: UUID) -> OnboardingAssignment | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(onboarding_assignments).where(
                    onboarding_assignments.c.id == assignment_id
                )
            )
            row = result.first()
            return self._row_to_assignment(row) if row else None

    async def list_assignments(
        self,
        user_id: UUID | None = None,
        status: str | None = None,
    ) -> list[OnboardingAssignment]:
        query = sa.select(onboarding_assignments)
        if user_id is not None:
            query = query.where(onboarding_assignments.c.user_id == user_id)
        if status is not None:
            query = query.where(onboarding_assignments.c.status == status)
        query = query.order_by(onboarding_assignments.c.created_at)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_assignment(r) for r in result.fetchall()]

    async def create_assignment(self, assignment: OnboardingAssignment) -> OnboardingAssignment:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(onboarding_assignments).values(
                    id=assignment.id,
                    checklist_id=assignment.checklist_id,
                    user_id=assignment.user_id,
                    assigned_by=assignment.assigned_by,
                    assigned_at=assignment.assigned_at,
                    due_date=assignment.due_date,
                    completed_at=assignment.completed_at,
                    status=assignment.status,
                    created_at=now,
                    updated_at=now,
                    created_by=assignment.created_by,
                    updated_by=assignment.updated_by,
                )
            )
        assignment.created_at = now
        assignment.updated_at = now
        return assignment

    async def update_assignment(self, assignment: OnboardingAssignment) -> OnboardingAssignment:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(onboarding_assignments)
                .where(onboarding_assignments.c.id == assignment.id)
                .values(
                    status=assignment.status,
                    completed_at=assignment.completed_at,
                    due_date=assignment.due_date,
                    updated_at=now,
                    updated_by=assignment.updated_by,
                )
            )
        assignment.updated_at = now
        return assignment

    # ── Progress ──

    async def get_progress(self, assignment_id: UUID) -> list[AssignmentProgress]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(assignment_progress).where(
                    assignment_progress.c.assignment_id == assignment_id
                )
            )
            return [self._row_to_progress(r) for r in result.fetchall()]

    async def get_progress_item(
        self, assignment_id: UUID, item_id: UUID
    ) -> AssignmentProgress | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(assignment_progress).where(
                    sa.and_(
                        assignment_progress.c.assignment_id == assignment_id,
                        assignment_progress.c.item_id == item_id,
                    )
                )
            )
            row = result.first()
            return self._row_to_progress(row) if row else None

    async def create_progress(self, progress: AssignmentProgress) -> AssignmentProgress:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(assignment_progress).values(
                    id=progress.id,
                    assignment_id=progress.assignment_id,
                    item_id=progress.item_id,
                    completed_at=progress.completed_at,
                    completed_by=progress.completed_by,
                    notes=progress.notes,
                    verified_by=progress.verified_by,
                    created_at=now,
                    updated_at=now,
                    created_by=progress.created_by,
                    updated_by=progress.updated_by,
                )
            )
        progress.created_at = now
        progress.updated_at = now
        return progress

    async def update_progress(self, progress: AssignmentProgress) -> AssignmentProgress:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(assignment_progress)
                .where(assignment_progress.c.id == progress.id)
                .values(
                    completed_at=progress.completed_at,
                    completed_by=progress.completed_by,
                    notes=progress.notes,
                    verified_by=progress.verified_by,
                    updated_at=now,
                    updated_by=progress.updated_by,
                )
            )
        progress.updated_at = now
        return progress
