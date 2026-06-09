from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.domain.calendar.errors import (
    CalendarEventNotFoundError,
    InvalidCalendarRangeError,
)
from src.domain.calendar.services import CalendarService
from src.domain.experiments.entities import Experiment
from src.domain.operations.entities import Chore, Equipment
from src.domain.projects.entities import Milestone, Project
from tests.fakes.calendar import InMemoryCalendarRepository
from tests.fakes.experiments import InMemoryExperimentRepository
from tests.fakes.operations import (
    InMemoryChoreRepository,
    InMemoryEquipmentRepository,
)
from tests.fakes.projects import InMemoryProjectRepository


def _now() -> datetime:
    return datetime.now(timezone.utc)


@pytest.fixture
def calendar_repo():
    return InMemoryCalendarRepository()


@pytest.fixture
def chore_repo():
    return InMemoryChoreRepository()


@pytest.fixture
def project_repo():
    return InMemoryProjectRepository()


@pytest.fixture
def experiment_repo():
    return InMemoryExperimentRepository()


@pytest.fixture
def equipment_repo():
    return InMemoryEquipmentRepository()


@pytest.fixture
def service(calendar_repo, chore_repo, project_repo, experiment_repo, equipment_repo):
    return CalendarService(
        repo=calendar_repo,
        chore_repo=chore_repo,
        project_repo=project_repo,
        experiment_repo=experiment_repo,
        equipment_repo=equipment_repo,
    )


# ----------------------------------------------------------------------
# Native CRUD
# ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_event_persists_fields(service):
    start = _now() + timedelta(days=1)
    end = start + timedelta(hours=2)
    event = await service.create_event(
        title="Lab meeting",
        start_at=start,
        end_at=end,
        event_type="meeting",
        tags=["weekly", "team"],
        owner="ada",
        attendees=["grace", "alan"],
        description="Weekly stand-up",
    )
    assert event.title == "Lab meeting"
    assert event.event_type == "meeting"
    assert event.tags == ["weekly", "team"]
    assert event.owner == "ada"
    assert event.attendees == ["grace", "alan"]


@pytest.mark.asyncio
async def test_create_event_rejects_inverted_range(service):
    start = _now()
    end = start - timedelta(hours=1)
    with pytest.raises(InvalidCalendarRangeError):
        await service.create_event(title="Bad", start_at=start, end_at=end)


@pytest.mark.asyncio
async def test_update_event_partial(service):
    start = _now()
    event = await service.create_event(
        title="Original", start_at=start, event_type="meeting", tags=["a"]
    )
    updated = await service.update_event(
        event.id, title="Renamed", tags=["b", "c"]
    )
    assert updated.title == "Renamed"
    assert updated.tags == ["b", "c"]
    assert updated.event_type == "meeting"


@pytest.mark.asyncio
async def test_update_missing_event_raises(service):
    with pytest.raises(CalendarEventNotFoundError):
        await service.update_event(uuid4(), title="x")


@pytest.mark.asyncio
async def test_delete_event(service):
    event = await service.create_event(title="x", start_at=_now())
    await service.delete_event(event.id)
    assert await service.get_event(event.id) is None


# ----------------------------------------------------------------------
# Aggregation
# ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_occurrences_includes_native_events_in_window(service):
    now = _now()
    await service.create_event(
        title="In window", start_at=now + timedelta(days=1), event_type="meeting"
    )
    await service.create_event(
        title="Out of window", start_at=now + timedelta(days=30), event_type="meeting"
    )
    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=7)
    )
    titles = [o.title for o in occurrences]
    assert "In window" in titles
    assert "Out of window" not in titles


@pytest.mark.asyncio
async def test_list_occurrences_excludes_cancelled_by_default(service):
    now = _now()
    e = await service.create_event(
        title="Cancelled", start_at=now + timedelta(days=1)
    )
    await service.update_event(e.id, is_cancelled=True)
    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=7)
    )
    assert all(o.title != "Cancelled" for o in occurrences)


@pytest.mark.asyncio
async def test_chore_next_due_appears_in_window(service, chore_repo):
    now = _now()
    # Weekly chore last completed 3 days ago -> due in 4 days
    chore = Chore(
        name="Clean bench",
        category="cleaning",
        frequency="weekly",
        rotation=["ada", "grace"],
        current_assignee_index=0,
        is_active=True,
        last_completed_at=now - timedelta(days=3),
    )
    await chore_repo.create(chore)

    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=14)
    )
    chore_occ = [o for o in occurrences if o.source == "chore"]
    assert len(chore_occ) == 1
    assert chore_occ[0].title == "Chore: Clean bench"
    assert chore_occ[0].owner == "ada"
    assert chore_occ[0].event_type == "chore"


@pytest.mark.asyncio
async def test_chore_never_completed_due_now(service, chore_repo):
    chore = Chore(
        name="Restock tips",
        category="cleaning",
        frequency="weekly",
        rotation=["grace"],
        is_active=True,
        last_completed_at=None,
    )
    await chore_repo.create(chore)
    now = _now()
    occurrences = await service.list_occurrences(
        start=now - timedelta(hours=1), end=now + timedelta(days=1)
    )
    chore_occ = [o for o in occurrences if o.source == "chore"]
    assert len(chore_occ) == 1


@pytest.mark.asyncio
async def test_inactive_chore_skipped(service, chore_repo):
    chore = Chore(
        name="Old chore",
        category="cleaning",
        frequency="weekly",
        is_active=False,
        last_completed_at=None,
    )
    await chore_repo.create(chore)
    now = _now()
    occurrences = await service.list_occurrences(start=now, end=now + timedelta(days=14))
    assert all(o.source != "chore" for o in occurrences)


@pytest.mark.asyncio
async def test_milestone_due_dates_emitted(service, project_repo):
    now = _now()
    project = Project(name="CD22", pi="Ada", status="active")
    await project_repo.create(project)
    m1 = Milestone(
        project_id=project.id,
        title="Submit IND",
        due_date=now + timedelta(days=3),
        status="in_progress",
        assigned_to="ada",
    )
    m2 = Milestone(
        project_id=project.id,
        title="Already done",
        due_date=now + timedelta(days=2),
        status="completed",
    )
    await project_repo.create_milestone(m1)
    await project_repo.create_milestone(m2)

    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=10)
    )
    milestones = [o for o in occurrences if o.source == "milestone"]
    assert len(milestones) == 1
    assert milestones[0].title == "CD22: Submit IND"
    assert milestones[0].project_id == project.id
    assert milestones[0].owner == "ada"


@pytest.mark.asyncio
async def test_experiments_appear_as_occurrences(service, experiment_repo):
    now = _now()
    exp = Experiment(
        title="PEI transfection",
        date=now + timedelta(days=1),
        experimenter="grace",
        tags=["transfection"],
    )
    await experiment_repo.create(exp)
    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=7)
    )
    exps = [o for o in occurrences if o.source == "experiment"]
    assert len(exps) == 1
    assert exps[0].title == "Experiment: PEI transfection"
    assert exps[0].owner == "grace"


@pytest.mark.asyncio
async def test_equipment_cert_and_warranty_emitted(service, equipment_repo):
    now = _now()
    eq = Equipment(
        name="Centrifuge",
        model="X1",
        manufacturer="Eppendorf",
        certification_expiry=now + timedelta(days=10),
        warranty_expiry=now + timedelta(days=20),
    )
    await equipment_repo.create(eq)
    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=30)
    )
    sources = {o.source for o in occurrences}
    assert "equipment_cert" in sources
    assert "equipment_warranty" in sources


@pytest.mark.asyncio
async def test_source_filter_limits_to_native(service, chore_repo, experiment_repo):
    now = _now()
    await service.create_event(title="Vacation", start_at=now + timedelta(days=2), event_type="vacation")
    await chore_repo.create(
        Chore(name="C", category="cleaning", frequency="weekly", is_active=True)
    )
    await experiment_repo.create(
        Experiment(title="E", date=now + timedelta(days=1), experimenter="grace")
    )
    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=14), sources=["native"]
    )
    assert all(o.source == "native" for o in occurrences)


@pytest.mark.asyncio
async def test_type_filter(service):
    now = _now()
    await service.create_event(title="V", start_at=now + timedelta(days=1), event_type="vacation")
    await service.create_event(title="M", start_at=now + timedelta(days=1), event_type="meeting")
    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=7), event_types=["vacation"]
    )
    assert [o.title for o in occurrences] == ["V"]


@pytest.mark.asyncio
async def test_tag_filter_case_insensitive(service):
    now = _now()
    await service.create_event(
        title="Tagged", start_at=now + timedelta(days=1), tags=["Retreat"]
    )
    await service.create_event(
        title="Untagged", start_at=now + timedelta(days=1)
    )
    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=7), tags=["retreat"]
    )
    assert [o.title for o in occurrences] == ["Tagged"]


@pytest.mark.asyncio
async def test_owner_filter_matches_owner_or_attendee(service):
    now = _now()
    await service.create_event(
        title="As owner", start_at=now + timedelta(days=1), owner="ada"
    )
    await service.create_event(
        title="As attendee", start_at=now + timedelta(days=1),
        owner="grace", attendees=["ada"],
    )
    await service.create_event(
        title="Neither", start_at=now + timedelta(days=1), owner="grace"
    )
    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=7), owners=["ada"]
    )
    titles = {o.title for o in occurrences}
    assert titles == {"As owner", "As attendee"}


@pytest.mark.asyncio
async def test_occurrences_sorted_by_start(service, chore_repo):
    now = _now()
    await service.create_event(title="Late", start_at=now + timedelta(days=5))
    await service.create_event(title="Early", start_at=now + timedelta(days=1))
    await chore_repo.create(
        Chore(
            name="Daily",
            category="cleaning",
            frequency="daily",
            is_active=True,
            last_completed_at=now - timedelta(hours=23),
        )
    )
    occurrences = await service.list_occurrences(
        start=now, end=now + timedelta(days=10)
    )
    starts = [o.start_at for o in occurrences]
    assert starts == sorted(starts)


@pytest.mark.asyncio
async def test_list_tags_returns_distinct_sorted(service):
    now = _now()
    await service.create_event(title="A", start_at=now, tags=["beta", "alpha"])
    await service.create_event(title="B", start_at=now, tags=["alpha", "gamma"])
    tags = await service.list_tags()
    assert tags == ["alpha", "beta", "gamma"]
