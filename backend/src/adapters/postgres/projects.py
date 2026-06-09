from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import milestones, projects
from src.domain.projects.entities import Milestone, Project
from src.domain.projects.ports import ProjectRepository


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _encode_cursor(row_id: UUID) -> str:
    return base64.b64encode(json.dumps({"id": str(row_id)}).encode()).decode()


def _decode_cursor(cursor: str) -> str:
    return json.loads(base64.b64decode(cursor))["id"]


class PostgresProjectRepository(ProjectRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    # -- row -> entity helpers ------------------------------------------------

    @staticmethod
    def _row_to_project(row) -> Project:
        return Project(
            id=row.id,
            name=row.name,
            description=row.description or "",
            status=row.status or "active",
            pi=row.pi or "",
            start_date=row.start_date,
            target_end_date=row.target_end_date,
            actual_end_date=row.actual_end_date,
            notes=row.notes or "",
            is_archived=row.is_archived,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_milestone(row) -> Milestone:
        return Milestone(
            id=row.id,
            project_id=row.project_id,
            title=row.title,
            description=row.description or "",
            status=row.status or "pending",
            due_date=row.due_date,
            completed_date=row.completed_date,
            sort_order=row.sort_order or 0,
            dependencies=row.dependencies or [],
            assigned_to=row.assigned_to or "",
            notes=row.notes or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    # -- Project methods ------------------------------------------------------

    async def get(self, project_id: UUID) -> Project | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(projects).where(projects.c.id == project_id)
            )
            row = result.first()
            return self._row_to_project(row) if row else None

    async def list(
        self,
        status: str | None = None,
        search: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Project], str | None]:
        query = sa.select(projects)

        if not include_archived:
            query = query.where(projects.c.is_archived == sa.false())
        if status:
            query = query.where(projects.c.status == status)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                sa.or_(
                    projects.c.name.ilike(pattern),
                    projects.c.description.ilike(pattern),
                    projects.c.notes.ilike(pattern),
                )
            )
        if cursor:
            cursor_id = _decode_cursor(cursor)
            query = query.where(projects.c.id > cursor_id)

        query = query.order_by(projects.c.id).limit(limit + 1)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        items = [self._row_to_project(r) for r in rows[:limit]]
        next_cursor = None
        if len(rows) > limit:
            next_cursor = _encode_cursor(items[-1].id)
        return items, next_cursor

    async def create(self, project: Project) -> Project:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(projects).values(
                    id=project.id,
                    name=project.name,
                    description=project.description,
                    status=project.status,
                    pi=project.pi,
                    start_date=project.start_date,
                    target_end_date=project.target_end_date,
                    actual_end_date=project.actual_end_date,
                    notes=project.notes,
                    is_archived=project.is_archived,
                    created_at=now,
                    updated_at=now,
                    created_by=project.created_by,
                    updated_by=project.updated_by,
                )
            )
        project.created_at = now
        project.updated_at = now
        return project

    async def update(self, project: Project) -> Project:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(projects)
                .where(projects.c.id == project.id)
                .values(
                    name=project.name,
                    description=project.description,
                    status=project.status,
                    pi=project.pi,
                    start_date=project.start_date,
                    target_end_date=project.target_end_date,
                    actual_end_date=project.actual_end_date,
                    notes=project.notes,
                    is_archived=project.is_archived,
                    updated_at=now,
                    updated_by=project.updated_by,
                )
            )
        project.updated_at = now
        return project

    # -- Milestone methods ----------------------------------------------------

    async def get_milestones(self, project_id: UUID) -> list[Milestone]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(milestones)
                .where(milestones.c.project_id == project_id)
                .order_by(milestones.c.sort_order, milestones.c.created_at)
            )
            return [self._row_to_milestone(r) for r in result.fetchall()]

    async def get_milestone(self, milestone_id: UUID) -> Milestone | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(milestones).where(milestones.c.id == milestone_id)
            )
            row = result.first()
            return self._row_to_milestone(row) if row else None

    async def create_milestone(self, milestone: Milestone) -> Milestone:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(milestones).values(
                    id=milestone.id,
                    project_id=milestone.project_id,
                    title=milestone.title,
                    description=milestone.description,
                    status=milestone.status,
                    due_date=milestone.due_date,
                    completed_date=milestone.completed_date,
                    sort_order=milestone.sort_order,
                    dependencies=milestone.dependencies,
                    assigned_to=milestone.assigned_to,
                    notes=milestone.notes,
                    created_at=now,
                    updated_at=now,
                    created_by=milestone.created_by,
                    updated_by=milestone.updated_by,
                )
            )
        milestone.created_at = now
        milestone.updated_at = now
        return milestone

    async def update_milestone(self, milestone: Milestone) -> Milestone:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(milestones)
                .where(milestones.c.id == milestone.id)
                .values(
                    title=milestone.title,
                    description=milestone.description,
                    status=milestone.status,
                    due_date=milestone.due_date,
                    completed_date=milestone.completed_date,
                    sort_order=milestone.sort_order,
                    dependencies=milestone.dependencies,
                    assigned_to=milestone.assigned_to,
                    notes=milestone.notes,
                    updated_at=now,
                    updated_by=milestone.updated_by,
                )
            )
        milestone.updated_at = now
        return milestone

    async def delete_milestone(self, milestone_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(milestones).where(milestones.c.id == milestone_id)
            )
