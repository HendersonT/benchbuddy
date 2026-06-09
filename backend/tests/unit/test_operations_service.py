from __future__ import annotations

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from src.domain.operations.entities import Chore, Equipment, MaintenanceLog
from src.domain.operations.errors import ChoreNotFoundError, EquipmentNotFoundError
from src.domain.operations.services import OperationsService
from tests.fakes.operations import InMemoryChoreRepository, InMemoryEquipmentRepository
from tests.fakes.events import InMemoryEventBus


@pytest.fixture
def chore_repo():
    return InMemoryChoreRepository()


@pytest.fixture
def equipment_repo():
    return InMemoryEquipmentRepository()


@pytest.fixture
def event_bus():
    return InMemoryEventBus()


@pytest.fixture
def service(chore_repo, equipment_repo, event_bus):
    return OperationsService(chore_repo, equipment_repo, event_bus)


# ---------------------------------------------------------------------------
# Chore CRUD
# ---------------------------------------------------------------------------


async def test_create_chore(service, chore_repo):
    chore = await service.create_chore(
        name="Clean hood",
        description="Wipe down with ethanol",
        category="cleaning",
        frequency="daily",
        rotation=["grace", "ada", "alan"],
    )

    assert chore.name == "Clean hood"
    assert chore.category == "cleaning"
    assert chore.frequency == "daily"
    assert chore.rotation == ["grace", "ada", "alan"]
    assert chore.current_assignee_index == 0
    assert chore.is_active is True

    stored = await chore_repo.get(chore.id)
    assert stored is not None


async def test_list_chores_filters_by_category(service):
    await service.create_chore(
        name="Clean hood", category="cleaning", frequency="daily", rotation=[],
    )
    await service.create_chore(
        name="Check eyewash", category="safety", frequency="weekly", rotation=[],
    )

    chores = await service.list_chores(category="safety")
    assert len(chores) == 1
    assert chores[0].name == "Check eyewash"


# ---------------------------------------------------------------------------
# Complete chore — rotation advancement
# ---------------------------------------------------------------------------


async def test_complete_chore_advances_rotation(service, chore_repo):
    chore = await service.create_chore(
        name="Clean hood",
        category="cleaning",
        frequency="weekly",
        rotation=["grace", "ada", "alan"],
    )
    assert chore.current_assignee_index == 0

    completed = await service.complete_chore(chore.id, person="grace", notes="Done")

    assert completed.current_assignee_index == 1
    assert completed.last_completed_by == "grace"
    assert completed.last_completed_at is not None

    # Complete again — index advances to 2
    completed = await service.complete_chore(chore.id, person="ada")
    assert completed.current_assignee_index == 2

    # Complete again — wraps around to 0
    completed = await service.complete_chore(chore.id, person="alan")
    assert completed.current_assignee_index == 0


async def test_complete_chore_creates_completion_record(service, chore_repo):
    chore = await service.create_chore(
        name="Autoclave", category="maintenance", frequency="weekly", rotation=["grace"],
    )

    await service.complete_chore(chore.id, person="grace", notes="All clear")

    completions = await chore_repo.get_completions(chore.id)
    assert len(completions) == 1
    assert completions[0].completed_by == "grace"
    assert completions[0].notes == "All clear"


async def test_complete_chore_publishes_event(service, event_bus):
    chore = await service.create_chore(
        name="Safety check", category="safety", frequency="daily", rotation=["ada"],
    )

    await service.complete_chore(chore.id, person="ada")

    assert len(event_bus.published) == 1


async def test_complete_nonexistent_chore_fails(service):
    with pytest.raises(ChoreNotFoundError):
        await service.complete_chore(uuid4(), person="grace")


async def test_complete_chore_empty_rotation_stays_at_zero(service):
    chore = await service.create_chore(
        name="Solo chore", category="admin", frequency="daily", rotation=[],
    )

    completed = await service.complete_chore(chore.id, person="ada")
    assert completed.current_assignee_index == 0


# ---------------------------------------------------------------------------
# Due chores
# ---------------------------------------------------------------------------


async def test_get_due_chores_returns_never_completed(service, chore_repo):
    await service.create_chore(
        name="Never done", category="cleaning", frequency="daily", rotation=["grace"],
    )

    due = await service.get_due_chores()
    assert len(due) == 1
    assert due[0].name == "Never done"


async def test_get_due_chores_returns_overdue(service, chore_repo):
    chore = await service.create_chore(
        name="Overdue chore", category="cleaning", frequency="daily", rotation=["grace"],
    )
    # Simulate completed 2 days ago
    chore.last_completed_at = datetime.now(timezone.utc) - timedelta(days=2)
    await chore_repo.update(chore)

    due = await service.get_due_chores()
    assert len(due) == 1


async def test_get_due_chores_excludes_recently_completed(service, chore_repo):
    chore = await service.create_chore(
        name="Just done", category="cleaning", frequency="weekly", rotation=["grace"],
    )
    # Completed 1 hour ago — not due for a week
    chore.last_completed_at = datetime.now(timezone.utc) - timedelta(hours=1)
    await chore_repo.update(chore)

    due = await service.get_due_chores()
    assert len(due) == 0


# ---------------------------------------------------------------------------
# Chore dashboard
# ---------------------------------------------------------------------------


async def test_get_chore_dashboard(service, chore_repo):
    chore = await service.create_chore(
        name="Due chore", category="cleaning", frequency="daily",
        rotation=["grace", "ada"],
    )

    dashboard = await service.get_chore_dashboard()
    # Never completed → should be due
    assert len(dashboard["due"]) >= 1


# ---------------------------------------------------------------------------
# Equipment CRUD
# ---------------------------------------------------------------------------


async def test_create_equipment(service, equipment_repo):
    equip = await service.create_equipment(
        name="Centrifuge",
        model="5430R",
        manufacturer="Eppendorf",
        serial_number="ABC123",
    )

    assert equip.name == "Centrifuge"
    assert equip.model == "5430R"
    assert equip.status == "operational"

    stored = await equipment_repo.get(equip.id)
    assert stored is not None


async def test_list_equipment_filters_by_status(service):
    await service.create_equipment(name="Working", model="A", manufacturer="X")
    broken = await service.create_equipment(name="Broken", model="B", manufacturer="Y")
    broken.status = "out_of_service"
    await service._equipment_repo.update(broken)

    items = await service.list_equipment(status="operational")
    assert len(items) == 1
    assert items[0].name == "Working"


async def test_list_equipment_search(service):
    await service.create_equipment(name="Centrifuge", model="5430R", manufacturer="Eppendorf")
    await service.create_equipment(name="PCR Machine", model="T100", manufacturer="Bio-Rad")

    items = await service.list_equipment(search="centrifuge")
    assert len(items) == 1
    assert items[0].name == "Centrifuge"


# ---------------------------------------------------------------------------
# Maintenance logging
# ---------------------------------------------------------------------------


async def test_log_maintenance(service, equipment_repo):
    equip = await service.create_equipment(
        name="Flow Cytometer", model="LSR", manufacturer="BD",
    )

    log = await service.log_maintenance(
        equipment_id=equip.id,
        maintenance_type="calibration",
        description="Annual calibration",
        performed_by="ada",
    )

    assert log.equipment_id == equip.id
    assert log.maintenance_type == "calibration"

    logs = await equipment_repo.get_maintenance_logs(equip.id)
    assert len(logs) == 1


async def test_log_maintenance_nonexistent_equipment_fails(service):
    with pytest.raises(EquipmentNotFoundError):
        await service.log_maintenance(
            equipment_id=uuid4(),
            maintenance_type="preventive",
            description="Oil change",
            performed_by="ada",
        )


# ---------------------------------------------------------------------------
# Equipment alerts — expiring certifications
# ---------------------------------------------------------------------------


async def test_get_equipment_alerts_returns_expiring_certifications(service, equipment_repo):
    equip = await service.create_equipment(
        name="BSC", model="1300", manufacturer="Thermo",
    )
    equip.certification_expiry = datetime.now(timezone.utc) + timedelta(days=15)
    await equipment_repo.update(equip)

    alerts = await service.get_equipment_alerts(within_days=30)
    assert len(alerts) == 1
    assert alerts[0].name == "BSC"


async def test_get_equipment_alerts_excludes_far_future(service, equipment_repo):
    equip = await service.create_equipment(
        name="Hood", model="H1", manufacturer="Baker",
    )
    equip.certification_expiry = datetime.now(timezone.utc) + timedelta(days=365)
    await equipment_repo.update(equip)

    alerts = await service.get_equipment_alerts(within_days=30)
    assert len(alerts) == 0
