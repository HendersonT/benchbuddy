from __future__ import annotations

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4

from src.domain.onboarding.errors import (
    AssignmentNotFoundError,
    ChecklistNotFoundError,
    ItemAlreadyCompletedError,
    ItemNotFoundError,
    SelfVerificationError,
)
from src.domain.onboarding.services import OnboardingService
from tests.fakes.onboarding import InMemoryOnboardingRepository


@pytest.fixture
def repo():
    return InMemoryOnboardingRepository()


@pytest.fixture
def service(repo):
    return OnboardingService(repo)


async def test_create_checklist_with_items(service, repo):
    checklist = await service.create_checklist(
        name="New Lab Member",
        role="research_associate",
        items=[
            {"title": "Lab safety training", "category": "safety", "required": True},
            {"title": "Get keycard", "category": "access", "required": True},
            {"title": "Read wiki", "category": "protocols", "required": False},
        ],
    )

    assert checklist.name == "New Lab Member"
    assert checklist.role == "research_associate"

    items = await repo.get_items(checklist.id)
    assert len(items) == 3
    assert items[0].title == "Lab safety training"
    assert items[0].category == "safety"
    assert items[2].required is False


async def test_create_checklist_without_items(service, repo):
    checklist = await service.create_checklist(
        name="Empty Checklist",
        role="intern",
    )

    assert checklist.name == "Empty Checklist"
    items = await repo.get_items(checklist.id)
    assert len(items) == 0


async def test_assign_checklist(service, repo):
    checklist = await service.create_checklist(
        name="Onboarding",
        role="lab_member",
        items=[{"title": "Task 1", "required": True}],
    )

    user_id = uuid4()
    assignment = await service.assign_checklist(
        checklist_id=checklist.id,
        user_id=user_id,
        assigned_by="ada",
    )

    assert assignment.checklist_id == checklist.id
    assert assignment.user_id == user_id
    assert assignment.status == "in_progress"
    assert assignment.assigned_by == "ada"


async def test_assign_nonexistent_checklist_raises(service):
    with pytest.raises(ChecklistNotFoundError):
        await service.assign_checklist(
            checklist_id=uuid4(),
            user_id=uuid4(),
            assigned_by="ada",
        )


async def test_complete_item(service, repo):
    checklist = await service.create_checklist(
        name="Onboarding",
        role="lab_member",
        items=[
            {"title": "Task 1", "required": True},
            {"title": "Task 2", "required": True},
        ],
    )
    items = await repo.get_items(checklist.id)
    assignment = await service.assign_checklist(
        checklist_id=checklist.id,
        user_id=uuid4(),
        assigned_by="ada",
    )

    progress = await service.complete_item(
        assignment_id=assignment.id,
        item_id=items[0].id,
        completed_by="grace",
        notes="Done",
    )

    assert progress.completed_at is not None
    assert progress.completed_by == "grace"
    assert progress.notes == "Done"

    # Assignment should still be in_progress (not all required done)
    updated_assignment = await repo.get_assignment(assignment.id)
    assert updated_assignment.status == "in_progress"


async def test_completing_all_required_items_auto_completes_assignment(service, repo):
    checklist = await service.create_checklist(
        name="Onboarding",
        role="lab_member",
        items=[
            {"title": "Required 1", "required": True},
            {"title": "Required 2", "required": True},
            {"title": "Optional", "required": False},
        ],
    )
    items = await repo.get_items(checklist.id)
    assignment = await service.assign_checklist(
        checklist_id=checklist.id,
        user_id=uuid4(),
        assigned_by="ada",
    )

    # Complete both required items
    await service.complete_item(assignment.id, items[0].id, "grace")
    await service.complete_item(assignment.id, items[1].id, "grace")

    # Assignment should auto-complete (optional item not needed)
    updated = await repo.get_assignment(assignment.id)
    assert updated.status == "completed"
    assert updated.completed_at is not None


async def test_complete_item_fails_for_nonexistent_assignment(service):
    with pytest.raises(AssignmentNotFoundError):
        await service.complete_item(
            assignment_id=uuid4(),
            item_id=uuid4(),
            completed_by="grace",
        )


async def test_complete_item_fails_for_nonexistent_item(service, repo):
    checklist = await service.create_checklist(
        name="Test", role="test", items=[{"title": "T", "required": True}],
    )
    assignment = await service.assign_checklist(
        checklist.id, uuid4(), "ada",
    )

    with pytest.raises(ItemNotFoundError):
        await service.complete_item(assignment.id, uuid4(), "grace")


async def test_complete_item_fails_if_already_completed(service, repo):
    checklist = await service.create_checklist(
        name="Test", role="test",
        items=[
            {"title": "T1", "required": True},
            {"title": "T2", "required": True},
        ],
    )
    items = await repo.get_items(checklist.id)
    assignment = await service.assign_checklist(
        checklist.id, uuid4(), "ada",
    )

    await service.complete_item(assignment.id, items[0].id, "grace")

    with pytest.raises(ItemAlreadyCompletedError):
        await service.complete_item(assignment.id, items[0].id, "grace")


async def test_verify_item(service, repo):
    checklist = await service.create_checklist(
        name="Test", role="test",
        items=[{"title": "T", "required": True}, {"title": "T2", "required": True}],
    )
    items = await repo.get_items(checklist.id)
    assignment = await service.assign_checklist(
        checklist.id, uuid4(), "ada",
    )

    await service.complete_item(assignment.id, items[0].id, "grace")
    progress = await service.verify_item(assignment.id, items[0].id, "ada")

    assert progress.verified_by == "ada"


async def test_verify_item_fails_for_self_verification(service, repo):
    checklist = await service.create_checklist(
        name="Test", role="test",
        items=[{"title": "T", "required": True}, {"title": "T2", "required": True}],
    )
    items = await repo.get_items(checklist.id)
    assignment = await service.assign_checklist(
        checklist.id, uuid4(), "ada",
    )

    await service.complete_item(assignment.id, items[0].id, "grace")

    with pytest.raises(SelfVerificationError):
        await service.verify_item(assignment.id, items[0].id, "grace")


async def test_get_overdue_assignments(service, repo):
    checklist = await service.create_checklist(
        name="Test", role="test",
        items=[{"title": "T", "required": True}],
    )

    # Create assignment with past due date
    assignment = await service.assign_checklist(
        checklist.id, uuid4(), "ada",
        due_date=datetime.now(timezone.utc) - timedelta(days=1),
    )

    overdue = await service.get_overdue_assignments()
    assert len(overdue) == 1
    assert overdue[0].id == assignment.id


async def test_get_overdue_excludes_future_due_dates(service, repo):
    checklist = await service.create_checklist(
        name="Test", role="test",
        items=[{"title": "T", "required": True}],
    )

    await service.assign_checklist(
        checklist.id, uuid4(), "ada",
        due_date=datetime.now(timezone.utc) + timedelta(days=7),
    )

    overdue = await service.get_overdue_assignments()
    assert len(overdue) == 0


async def test_get_user_assignments(service, repo):
    checklist = await service.create_checklist(
        name="Test", role="test",
        items=[{"title": "T", "required": True}],
    )
    user_id = uuid4()

    await service.assign_checklist(checklist.id, user_id, "ada")
    await service.assign_checklist(checklist.id, uuid4(), "ada")

    user_assignments = await service.get_user_assignments(user_id)
    assert len(user_assignments) == 1


async def test_get_assignment_progress(service, repo):
    checklist = await service.create_checklist(
        name="Test", role="test",
        items=[
            {"title": "T1", "required": True},
            {"title": "T2", "required": True},
        ],
    )
    items = await repo.get_items(checklist.id)
    assignment = await service.assign_checklist(
        checklist.id, uuid4(), "ada",
    )

    await service.complete_item(assignment.id, items[0].id, "grace")

    progress = await service.get_assignment_progress(assignment.id)
    assert len(progress) == 1
    assert progress[0].item_id == items[0].id


async def test_get_assignment_progress_nonexistent_raises(service):
    with pytest.raises(AssignmentNotFoundError):
        await service.get_assignment_progress(uuid4())


# ---------------------------------------------------------------------------
# F-15-01 — created_by / updated_by audit-field population
# ---------------------------------------------------------------------------


async def test_create_checklist_populates_audit_fields(service, repo):
    checklist = await service.create_checklist(
        name="Onboarding",
        role="lab_member",
        items=[{"title": "Task 1", "required": True}],
        created_by="user-1",
        updated_by="user-1",
    )
    assert checklist.created_by == "user-1"
    assert checklist.updated_by == "user-1"

    items = await repo.get_items(checklist.id)
    assert items[0].created_by == "user-1"
    assert items[0].updated_by == "user-1"


async def test_create_checklist_defaults_updated_by_to_created_by(service, repo):
    checklist = await service.create_checklist(
        name="Onboarding",
        role="lab_member",
        items=[{"title": "Task 1", "required": True}],
        created_by="user-2",
    )
    assert checklist.created_by == "user-2"
    assert checklist.updated_by == "user-2"

    items = await repo.get_items(checklist.id)
    assert items[0].created_by == "user-2"
    assert items[0].updated_by == "user-2"


async def test_assign_checklist_populates_audit_fields(service):
    checklist = await service.create_checklist(
        name="X", role="lab_member", created_by="user-1"
    )
    assignment = await service.assign_checklist(
        checklist_id=checklist.id,
        user_id=uuid4(),
        assigned_by="ada",
        created_by="user-3",
        updated_by="user-3",
    )
    assert assignment.created_by == "user-3"
    assert assignment.updated_by == "user-3"


async def test_assign_checklist_defaults_updated_by_to_created_by(service):
    checklist = await service.create_checklist(
        name="X", role="lab_member", created_by="user-1"
    )
    assignment = await service.assign_checklist(
        checklist_id=checklist.id,
        user_id=uuid4(),
        assigned_by="ada",
        created_by="user-4",
    )
    assert assignment.created_by == "user-4"
    assert assignment.updated_by == "user-4"


async def test_complete_item_populates_audit_fields(service, repo):
    checklist = await service.create_checklist(
        name="X",
        role="lab_member",
        items=[{"title": "Task 1", "required": False}],
        created_by="user-1",
    )
    items = await repo.get_items(checklist.id)
    assignment = await service.assign_checklist(
        checklist_id=checklist.id,
        user_id=uuid4(),
        assigned_by="ada",
        created_by="user-1",
    )
    progress = await service.complete_item(
        assignment_id=assignment.id,
        item_id=items[0].id,
        completed_by="user-5",
        updated_by="user-5",
    )
    assert progress.created_by == "user-5"
    assert progress.updated_by == "user-5"


async def test_complete_item_defaults_audit_to_completed_by(service, repo):
    checklist = await service.create_checklist(
        name="X",
        role="lab_member",
        items=[{"title": "Task 1", "required": False}],
        created_by="user-1",
    )
    items = await repo.get_items(checklist.id)
    assignment = await service.assign_checklist(
        checklist_id=checklist.id,
        user_id=uuid4(),
        assigned_by="ada",
        created_by="user-1",
    )
    progress = await service.complete_item(
        assignment_id=assignment.id,
        item_id=items[0].id,
        completed_by="user-6",
    )
    assert progress.created_by == "user-6"
    assert progress.updated_by == "user-6"


async def test_verify_item_rewrites_updated_by(service, repo):
    checklist = await service.create_checklist(
        name="X",
        role="lab_member",
        items=[{"title": "Task 1", "required": False}],
        created_by="user-1",
    )
    items = await repo.get_items(checklist.id)
    assignment = await service.assign_checklist(
        checklist_id=checklist.id,
        user_id=uuid4(),
        assigned_by="ada",
        created_by="user-1",
    )
    await service.complete_item(
        assignment_id=assignment.id,
        item_id=items[0].id,
        completed_by="user-completer",
    )
    progress = await service.verify_item(
        assignment_id=assignment.id,
        item_id=items[0].id,
        verified_by="user-verifier",
        updated_by="user-verifier",
    )
    assert progress.updated_by == "user-verifier"


async def test_verify_item_defaults_updated_by_to_verified_by(service, repo):
    checklist = await service.create_checklist(
        name="X",
        role="lab_member",
        items=[{"title": "Task 1", "required": False}],
        created_by="user-1",
    )
    items = await repo.get_items(checklist.id)
    assignment = await service.assign_checklist(
        checklist_id=checklist.id,
        user_id=uuid4(),
        assigned_by="ada",
        created_by="user-1",
    )
    await service.complete_item(
        assignment_id=assignment.id,
        item_id=items[0].id,
        completed_by="user-completer",
    )
    progress = await service.verify_item(
        assignment_id=assignment.id,
        item_id=items[0].id,
        verified_by="user-verifier-2",
    )
    assert progress.updated_by == "user-verifier-2"
