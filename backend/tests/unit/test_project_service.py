from __future__ import annotations

import pytest
from datetime import datetime, timezone

from src.domain.common.events import DomainEvent, EventBus
from src.domain.projects.errors import (
    InvalidMilestoneDependencyError,
    MilestoneNotFoundError,
    ProjectHasPendingMilestonesError,
    ProjectNotFoundError,
)
from src.domain.projects.services import ProjectService
from tests.fakes.projects import InMemoryProjectRepository


class NoOpEventBus(EventBus):
    async def publish(self, event: DomainEvent) -> None:
        pass


@pytest.fixture
def repo():
    return InMemoryProjectRepository()


@pytest.fixture
def service(repo):
    return ProjectService(repo=repo, event_bus=NoOpEventBus())


@pytest.mark.asyncio
async def test_create_project(service):
    project = await service.create_project(
        name="CD22 Constructs",
        pi="Ada Lovelace",
        description="CAR-T construct development",
    )
    assert project.name == "CD22 Constructs"
    assert project.pi == "Ada Lovelace"
    assert project.status == "active"
    assert project.is_archived is False


@pytest.mark.asyncio
async def test_list_projects_filters_by_status(service):
    await service.create_project(name="Active Project", pi="Ada")
    p2 = await service.create_project(name="On Hold", pi="Ada")
    await service.update_project(p2.id, status="on_hold")

    active, _ = await service.list_projects(status="active")
    assert len(active) == 1
    assert active[0].name == "Active Project"


@pytest.mark.asyncio
async def test_list_projects_excludes_archived(service):
    p1 = await service.create_project(name="Visible")
    p2 = await service.create_project(name="Archived")
    await service.archive_project(p2.id)

    projects, _ = await service.list_projects()
    assert len(projects) == 1
    assert projects[0].id == p1.id


@pytest.mark.asyncio
async def test_complete_project_sets_status_and_end_date(service):
    project = await service.create_project(name="Test")
    completed = await service.complete_project(project.id)
    assert completed.status == "completed"
    assert completed.actual_end_date is not None


@pytest.mark.asyncio
async def test_complete_project_not_found_raises(service):
    from uuid import uuid4

    with pytest.raises(ProjectNotFoundError):
        await service.complete_project(uuid4())


@pytest.mark.asyncio
async def test_complete_project_with_no_milestones_succeeds(service):
    project = await service.create_project(name="No Milestones")
    completed = await service.complete_project(project.id)
    assert completed.status == "completed"
    assert completed.actual_end_date is not None


@pytest.mark.asyncio
async def test_complete_project_with_all_completed_milestones_succeeds(service):
    project = await service.create_project(name="All Done")
    m1 = await service.add_milestone(project_id=project.id, title="Step 1")
    m2 = await service.add_milestone(project_id=project.id, title="Step 2")
    await service.complete_milestone(m1.id)
    await service.complete_milestone(m2.id)
    completed = await service.complete_project(project.id)
    assert completed.status == "completed"


@pytest.mark.asyncio
async def test_complete_project_with_pending_milestones_raises(service):
    project = await service.create_project(name="Has Pending")
    m1 = await service.add_milestone(project_id=project.id, title="Step 1")
    await service.add_milestone(project_id=project.id, title="Step 2")
    # Complete only m1 — m2 remains pending
    await service.complete_milestone(m1.id)
    with pytest.raises(ProjectHasPendingMilestonesError) as exc_info:
        await service.complete_project(project.id)
    assert exc_info.value.project_id == project.id
    assert len(exc_info.value.pending_ids) == 1


@pytest.mark.asyncio
async def test_complete_project_with_cancelled_milestones_only_succeeds(service):
    project = await service.create_project(name="Cancelled Only")
    milestone = await service.add_milestone(project_id=project.id, title="Dropped")
    # Manually set status to cancelled via update
    await service.update_milestone(milestone.id, status="cancelled")
    completed = await service.complete_project(project.id)
    assert completed.status == "completed"


@pytest.mark.asyncio
async def test_archive_project(service):
    project = await service.create_project(name="To Archive")
    archived = await service.archive_project(project.id)
    assert archived.is_archived is True
    assert archived.status == "archived"


@pytest.mark.asyncio
async def test_add_milestone(service):
    project = await service.create_project(name="Test Project")
    milestone = await service.add_milestone(
        project_id=project.id,
        title="Clone inserts",
        due_date=datetime(2026, 4, 1, tzinfo=timezone.utc),
        assigned_to="Grace",
    )
    assert milestone.title == "Clone inserts"
    assert milestone.project_id == project.id
    assert milestone.status == "pending"


@pytest.mark.asyncio
async def test_add_milestone_to_nonexistent_project_raises(service):
    from uuid import uuid4

    with pytest.raises(ProjectNotFoundError):
        await service.add_milestone(project_id=uuid4(), title="Test")


@pytest.mark.asyncio
async def test_add_milestone_with_valid_dependency(service):
    project = await service.create_project(name="Test")
    m1 = await service.add_milestone(project_id=project.id, title="Step 1")
    m2 = await service.add_milestone(
        project_id=project.id,
        title="Step 2",
        dependencies=[str(m1.id)],
    )
    assert m2.dependencies == [str(m1.id)]


@pytest.mark.asyncio
async def test_add_milestone_with_invalid_dependency_raises(service):
    project = await service.create_project(name="Test")
    with pytest.raises(InvalidMilestoneDependencyError):
        await service.add_milestone(
            project_id=project.id,
            title="Step 2",
            dependencies=["nonexistent-id"],
        )


@pytest.mark.asyncio
async def test_complete_milestone(service):
    project = await service.create_project(name="Test")
    milestone = await service.add_milestone(
        project_id=project.id, title="Step 1"
    )
    completed = await service.complete_milestone(milestone.id)
    assert completed.status == "completed"
    assert completed.completed_date is not None


@pytest.mark.asyncio
async def test_complete_milestone_not_found_raises(service):
    from uuid import uuid4

    with pytest.raises(MilestoneNotFoundError):
        await service.complete_milestone(uuid4())


@pytest.mark.asyncio
async def test_delete_milestone(service):
    project = await service.create_project(name="Test")
    milestone = await service.add_milestone(
        project_id=project.id, title="To Delete"
    )
    await service.delete_milestone(milestone.id)
    assert await service.get_milestone(milestone.id) is None


@pytest.mark.asyncio
async def test_delete_milestone_not_found_raises(service):
    from uuid import uuid4

    with pytest.raises(MilestoneNotFoundError):
        await service.delete_milestone(uuid4())


@pytest.mark.asyncio
async def test_get_gantt_data_returns_milestones_sorted_by_order(service):
    project = await service.create_project(name="Test")
    await service.add_milestone(
        project_id=project.id, title="Second", sort_order=2
    )
    await service.add_milestone(
        project_id=project.id, title="First", sort_order=1
    )
    gantt = await service.get_gantt_data(project.id)
    assert gantt[0].title == "First"
    assert gantt[1].title == "Second"


@pytest.mark.asyncio
async def test_update_milestone_validates_dependencies(service):
    project = await service.create_project(name="Test")
    m1 = await service.add_milestone(project_id=project.id, title="Step 1")
    with pytest.raises(InvalidMilestoneDependencyError):
        await service.update_milestone(m1.id, dependencies=["bad-id"])


@pytest.mark.asyncio
async def test_update_project(service):
    project = await service.create_project(name="Original")
    updated = await service.update_project(project.id, name="Updated")
    assert updated.name == "Updated"


@pytest.mark.asyncio
async def test_update_project_not_found_raises(service):
    from uuid import uuid4

    with pytest.raises(ProjectNotFoundError):
        await service.update_project(uuid4(), name="X")


# ---------------------------------------------------------------------------
# F-15-01 — created_by / updated_by audit-field population
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_project_populates_audit_fields(service):
    project = await service.create_project(
        name="CD22",
        pi="Ada",
        created_by="user-1",
        updated_by="user-1",
    )
    assert project.created_by == "user-1"
    assert project.updated_by == "user-1"


@pytest.mark.asyncio
async def test_create_project_defaults_updated_by_to_created_by(service):
    project = await service.create_project(
        name="CD22",
        pi="Ada",
        created_by="user-2",
    )
    assert project.created_by == "user-2"
    assert project.updated_by == "user-2"


@pytest.mark.asyncio
async def test_update_project_rewrites_updated_by(service):
    project = await service.create_project(
        name="Original", created_by="user-1"
    )
    updated = await service.update_project(
        project.id, name="Updated", updated_by="user-3"
    )
    assert updated.created_by == "user-1"
    assert updated.updated_by == "user-3"


@pytest.mark.asyncio
async def test_complete_project_rewrites_updated_by(service):
    project = await service.create_project(name="X", created_by="user-1")
    completed = await service.complete_project(
        project.id, updated_by="user-4"
    )
    assert completed.created_by == "user-1"
    assert completed.updated_by == "user-4"


@pytest.mark.asyncio
async def test_archive_project_rewrites_updated_by(service):
    project = await service.create_project(name="X", created_by="user-1")
    archived = await service.archive_project(
        project.id, updated_by="user-5"
    )
    assert archived.created_by == "user-1"
    assert archived.updated_by == "user-5"


@pytest.mark.asyncio
async def test_add_milestone_populates_audit_fields(service):
    project = await service.create_project(name="X", created_by="user-1")
    milestone = await service.add_milestone(
        project_id=project.id,
        title="Step 1",
        created_by="user-2",
        updated_by="user-2",
    )
    assert milestone.created_by == "user-2"
    assert milestone.updated_by == "user-2"


@pytest.mark.asyncio
async def test_add_milestone_defaults_updated_by_to_created_by(service):
    project = await service.create_project(name="X", created_by="user-1")
    milestone = await service.add_milestone(
        project_id=project.id,
        title="Step 1",
        created_by="user-7",
    )
    assert milestone.created_by == "user-7"
    assert milestone.updated_by == "user-7"


@pytest.mark.asyncio
async def test_update_milestone_rewrites_updated_by(service):
    project = await service.create_project(name="X", created_by="user-1")
    milestone = await service.add_milestone(
        project_id=project.id, title="Step 1", created_by="user-1"
    )
    updated = await service.update_milestone(
        milestone.id, title="Renamed", updated_by="user-9"
    )
    assert updated.created_by == "user-1"
    assert updated.updated_by == "user-9"


@pytest.mark.asyncio
async def test_complete_milestone_rewrites_updated_by(service):
    project = await service.create_project(name="X", created_by="user-1")
    milestone = await service.add_milestone(
        project_id=project.id, title="Step 1", created_by="user-1"
    )
    completed = await service.complete_milestone(
        milestone.id, updated_by="user-10"
    )
    assert completed.created_by == "user-1"
    assert completed.updated_by == "user-10"
