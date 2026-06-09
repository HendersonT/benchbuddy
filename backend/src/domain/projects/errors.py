from __future__ import annotations

from uuid import UUID


class ProjectError(Exception):
    """Base class for project domain errors."""


class ProjectNotFoundError(ProjectError):
    def __init__(self, project_id: UUID):
        self.project_id = project_id
        super().__init__(f"Project not found: {project_id}")


class ProjectHasPendingMilestonesError(ProjectError):
    """Raised when complete_project is called with non-completed, non-cancelled milestones."""

    def __init__(self, project_id: UUID, pending_ids: list[UUID]):
        self.project_id = project_id
        self.pending_ids = pending_ids
        super().__init__(
            f"Project {project_id} has {len(pending_ids)} pending milestone(s); "
            "complete or cancel them first."
        )


class MilestoneNotFoundError(Exception):
    def __init__(self, milestone_id: UUID):
        self.milestone_id = milestone_id
        super().__init__(f"Milestone not found: {milestone_id}")


class InvalidMilestoneDependencyError(Exception):
    def __init__(self, milestone_id: str, project_id: UUID):
        self.milestone_id = milestone_id
        self.project_id = project_id
        super().__init__(
            f"Milestone dependency '{milestone_id}' not found in project {project_id}"
        )


class CyclicMilestoneDependencyError(Exception):
    def __init__(self, milestone_id: str):
        self.milestone_id = milestone_id
        super().__init__(
            f"Milestone dependencies would form a cycle through '{milestone_id}'"
        )
