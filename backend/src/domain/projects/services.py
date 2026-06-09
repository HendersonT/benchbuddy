from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from src.domain.common.events import EventBus
from src.domain.projects.entities import Milestone, Project
from src.domain.projects.errors import (
    CyclicMilestoneDependencyError,
    InvalidMilestoneDependencyError,
    MilestoneNotFoundError,
    ProjectHasPendingMilestonesError,
    ProjectNotFoundError,
)
from src.domain.projects.ports import ProjectRepository


def _guard_no_milestone_cycle(
    milestone_id: UUID,
    new_deps: list[str],
    siblings: list[Milestone],
) -> None:
    """Raise InvalidMilestoneDependencyError if any new dep transitively
    points back at ``milestone_id`` — i.e., the resulting dep graph has a
    cycle through ``milestone_id``.

    ``new_deps`` are the proposed dependency IDs (strings, as stored).
    ``siblings`` are the other milestones in the project (we use their
    existing dependency lists to walk the graph).
    """
    target = str(milestone_id)
    if target in new_deps:
        # Self-dependency.
        raise CyclicMilestoneDependencyError(target)
    sibling_by_id = {str(m.id): m for m in siblings}
    seen: set[str] = set()
    frontier = list(new_deps)
    while frontier:
        node = frontier.pop()
        if node in seen:
            continue
        seen.add(node)
        if node == target:
            raise CyclicMilestoneDependencyError(target)
        sibling = sibling_by_id.get(node)
        if sibling is None:
            continue
        frontier.extend(sibling.dependencies)


class ProjectService:
    def __init__(self, repo: ProjectRepository, event_bus: EventBus):
        self._repo = repo
        self._event_bus = event_bus

    async def create_project(
        self,
        name: str,
        pi: str = "",
        description: str = "",
        start_date: datetime | None = None,
        target_end_date: datetime | None = None,
        notes: str = "",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> Project:
        project = Project(
            name=name,
            pi=pi,
            description=description,
            start_date=start_date,
            target_end_date=target_end_date,
            notes=notes,
            status="active",
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._repo.create(project)

    async def update_project(
        self,
        project_id: UUID,
        name: str | None = None,
        description: str | None = None,
        pi: str | None = None,
        status: str | None = None,
        start_date: datetime | None = ...,
        target_end_date: datetime | None = ...,
        notes: str | None = None,
        updated_by: str | None = None,
    ) -> Project:
        project = await self._repo.get(project_id)
        if project is None:
            raise ProjectNotFoundError(project_id)

        if name is not None:
            project.name = name
        if description is not None:
            project.description = description
        if pi is not None:
            project.pi = pi
        if status is not None:
            project.status = status
        if start_date is not ...:
            project.start_date = start_date
        if target_end_date is not ...:
            project.target_end_date = target_end_date
        if notes is not None:
            project.notes = notes
        project.updated_at = datetime.now(timezone.utc)
        if updated_by is not None:
            project.updated_by = updated_by

        return await self._repo.update(project)

    async def archive_project(
        self, project_id: UUID, updated_by: str | None = None
    ) -> Project:
        project = await self._repo.get(project_id)
        if project is None:
            raise ProjectNotFoundError(project_id)

        project.is_archived = True
        project.status = "archived"
        project.updated_at = datetime.now(timezone.utc)
        if updated_by is not None:
            project.updated_by = updated_by
        return await self._repo.update(project)

    async def complete_project(
        self, project_id: UUID, updated_by: str | None = None
    ) -> Project:
        project = await self._repo.get(project_id)
        if project is None:
            raise ProjectNotFoundError(project_id)

        milestones = await self._repo.get_milestones(project_id)
        pending = [m for m in milestones if m.status not in ("completed", "cancelled")]
        if pending:
            raise ProjectHasPendingMilestonesError(project_id, [m.id for m in pending])

        project.status = "completed"
        project.actual_end_date = datetime.now(timezone.utc)
        project.updated_at = datetime.now(timezone.utc)
        if updated_by is not None:
            project.updated_by = updated_by
        return await self._repo.update(project)

    async def add_milestone(
        self,
        project_id: UUID,
        title: str,
        description: str = "",
        due_date: datetime | None = None,
        sort_order: int = 0,
        dependencies: list[str] | None = None,
        assigned_to: str = "",
        notes: str = "",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> Milestone:
        project = await self._repo.get(project_id)
        if project is None:
            raise ProjectNotFoundError(project_id)

        deps = dependencies or []
        # Validate that dependency IDs reference existing milestones in the same project
        if deps:
            existing = await self._repo.get_milestones(project_id)
            existing_ids = {str(m.id) for m in existing}
            for dep_id in deps:
                if dep_id not in existing_ids:
                    raise InvalidMilestoneDependencyError(dep_id, project_id)

        milestone = Milestone(
            project_id=project_id,
            title=title,
            description=description,
            due_date=due_date,
            sort_order=sort_order,
            dependencies=deps,
            assigned_to=assigned_to,
            notes=notes,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._repo.create_milestone(milestone)

    async def update_milestone(
        self,
        milestone_id: UUID,
        title: str | None = None,
        description: str | None = None,
        status: str | None = None,
        due_date: datetime | None = ...,
        sort_order: int | None = None,
        dependencies: list[str] | None = None,
        assigned_to: str | None = None,
        notes: str | None = None,
        updated_by: str | None = None,
    ) -> Milestone:
        milestone = await self._repo.get_milestone(milestone_id)
        if milestone is None:
            raise MilestoneNotFoundError(milestone_id)

        if title is not None:
            milestone.title = title
        if description is not None:
            milestone.description = description
        if status is not None:
            milestone.status = status
        if due_date is not ...:
            milestone.due_date = due_date
        if sort_order is not None:
            milestone.sort_order = sort_order
        if dependencies is not None:
            # Validate dependencies
            existing = await self._repo.get_milestones(milestone.project_id)
            existing_ids = {str(m.id) for m in existing}
            for dep_id in dependencies:
                if dep_id not in existing_ids:
                    raise InvalidMilestoneDependencyError(dep_id, milestone.project_id)
            # Reject cycles. The Gantt frontend (gantt-task-react) doesn't
            # tolerate cyclic dep graphs — they render as undefined behavior.
            _guard_no_milestone_cycle(
                milestone_id, dependencies, existing
            )
            milestone.dependencies = dependencies
        if assigned_to is not None:
            milestone.assigned_to = assigned_to
        if notes is not None:
            milestone.notes = notes
        milestone.updated_at = datetime.now(timezone.utc)
        if updated_by is not None:
            milestone.updated_by = updated_by

        return await self._repo.update_milestone(milestone)

    async def complete_milestone(
        self, milestone_id: UUID, updated_by: str | None = None
    ) -> Milestone:
        milestone = await self._repo.get_milestone(milestone_id)
        if milestone is None:
            raise MilestoneNotFoundError(milestone_id)

        milestone.status = "completed"
        milestone.completed_date = datetime.now(timezone.utc)
        milestone.updated_at = datetime.now(timezone.utc)
        if updated_by is not None:
            milestone.updated_by = updated_by
        return await self._repo.update_milestone(milestone)

    async def delete_milestone(self, milestone_id: UUID) -> None:
        milestone = await self._repo.get_milestone(milestone_id)
        if milestone is None:
            raise MilestoneNotFoundError(milestone_id)
        await self._repo.delete_milestone(milestone_id)

    async def get_gantt_data(self, project_id: UUID) -> list[Milestone]:
        project = await self._repo.get(project_id)
        if project is None:
            raise ProjectNotFoundError(project_id)
        milestones = await self._repo.get_milestones(project_id)
        milestones.sort(key=lambda m: m.sort_order)
        return milestones

    # ------------------------------------------------------------------
    # Read operations — delegate to repo
    # ------------------------------------------------------------------

    async def get_project(self, project_id: UUID) -> Project | None:
        return await self._repo.get(project_id)

    async def list_projects(
        self,
        status: str | None = None,
        search: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Project], str | None]:
        return await self._repo.list(
            status=status,
            search=search,
            include_archived=include_archived,
            cursor=cursor,
            limit=limit,
        )

    async def get_milestones(self, project_id: UUID) -> list[Milestone]:
        return await self._repo.get_milestones(project_id)

    async def get_milestone(self, milestone_id: UUID) -> Milestone | None:
        return await self._repo.get_milestone(milestone_id)
