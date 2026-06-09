from __future__ import annotations

import base64
import json
from uuid import UUID

from src.domain.projects.entities import Milestone, Project
from src.domain.projects.ports import ProjectRepository


class InMemoryProjectRepository(ProjectRepository):
    def __init__(self):
        self.projects: dict[UUID, Project] = {}
        self.milestones: dict[UUID, Milestone] = {}

    async def get(self, project_id: UUID) -> Project | None:
        return self.projects.get(project_id)

    async def list(
        self,
        status: str | None = None,
        search: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Project], str | None]:
        items = list(self.projects.values())
        if not include_archived:
            items = [p for p in items if not p.is_archived]
        if status:
            items = [p for p in items if p.status == status]
        if search:
            q = search.lower()
            items = [
                p
                for p in items
                if q in p.name.lower() or q in p.description.lower()
            ]
        items.sort(key=lambda p: str(p.id))
        start = 0
        if cursor:
            cursor_id = json.loads(base64.b64decode(cursor))["id"]
            for i, p in enumerate(items):
                if str(p.id) == cursor_id:
                    start = i + 1
                    break
        page = items[start : start + limit]
        next_cursor = None
        if start + limit < len(items):
            next_cursor = base64.b64encode(
                json.dumps({"id": str(page[-1].id)}).encode()
            ).decode()
        return page, next_cursor

    async def create(self, project: Project) -> Project:
        self.projects[project.id] = project
        return project

    async def update(self, project: Project) -> Project:
        self.projects[project.id] = project
        return project

    async def get_milestones(self, project_id: UUID) -> list[Milestone]:
        return [
            m for m in self.milestones.values() if m.project_id == project_id
        ]

    async def get_milestone(self, milestone_id: UUID) -> Milestone | None:
        return self.milestones.get(milestone_id)

    async def create_milestone(self, milestone: Milestone) -> Milestone:
        self.milestones[milestone.id] = milestone
        return milestone

    async def update_milestone(self, milestone: Milestone) -> Milestone:
        self.milestones[milestone.id] = milestone
        return milestone

    async def delete_milestone(self, milestone_id: UUID) -> None:
        self.milestones.pop(milestone_id, None)
