"""F-15-01b — created_by / updated_by audit-field population for operations."""
from __future__ import annotations

import pytest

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
# Chore create
# ---------------------------------------------------------------------------


async def test_create_chore_populates_audit_fields(service):
    chore = await service.create_chore(
        name="Clean hood",
        category="cleaning",
        frequency="daily",
        rotation=["grace"],
        created_by="user-1",
        updated_by="user-1",
    )
    assert chore.created_by == "user-1"
    assert chore.updated_by == "user-1"


async def test_create_chore_defaults_updated_by_to_created_by(service):
    chore = await service.create_chore(
        name="Wipe bench",
        category="cleaning",
        frequency="weekly",
        rotation=["ada"],
        created_by="user-2",
    )
    assert chore.created_by == "user-2"
    assert chore.updated_by == "user-2"


async def test_create_chore_none_audit_fields_by_default(service):
    """Backward-compat: no audit kwargs — should not raise."""
    chore = await service.create_chore(
        name="Empty chore",
        category="cleaning",
        frequency="monthly",
        rotation=[],
    )
    assert chore.created_by is None
    assert chore.updated_by is None


# ---------------------------------------------------------------------------
# Chore complete
# ---------------------------------------------------------------------------


async def test_complete_chore_populates_updated_by(service):
    chore = await service.create_chore(
        name="Clean hood",
        category="cleaning",
        frequency="daily",
        rotation=["grace"],
    )
    completed = await service.complete_chore(
        chore_id=chore.id, person="grace", updated_by="user-3",
    )
    assert completed.updated_by == "user-3"


# ---------------------------------------------------------------------------
# Equipment create
# ---------------------------------------------------------------------------


async def test_create_equipment_populates_audit_fields(service):
    equip = await service.create_equipment(
        name="Centrifuge",
        model="Eppendorf 5430",
        manufacturer="Eppendorf",
        created_by="user-4",
        updated_by="user-4",
    )
    assert equip.created_by == "user-4"
    assert equip.updated_by == "user-4"


async def test_create_equipment_defaults_updated_by_to_created_by(service):
    equip = await service.create_equipment(
        name="Nanodrop",
        model="ND-2000",
        manufacturer="Thermo",
        created_by="user-5",
    )
    assert equip.created_by == "user-5"
    assert equip.updated_by == "user-5"


# ---------------------------------------------------------------------------
# Maintenance log create
# ---------------------------------------------------------------------------


async def test_log_maintenance_populates_audit_fields(service):
    equip = await service.create_equipment(
        name="Centrifuge",
        model="5430",
        manufacturer="Eppendorf",
    )
    log = await service.log_maintenance(
        equipment_id=equip.id,
        maintenance_type="preventive",
        description="Annual service",
        performed_by="ada",
        created_by="user-6",
        updated_by="user-6",
    )
    assert log.created_by == "user-6"
    assert log.updated_by == "user-6"
