"""F-15-01b — created_by / updated_by audit-field population for protocols."""
from __future__ import annotations

import pytest

from src.domain.protocols.services import ProtocolService
from tests.fakes.protocols import InMemoryProtocolRepository


@pytest.fixture
def repo():
    return InMemoryProtocolRepository()


@pytest.fixture
def service(repo):
    return ProtocolService(repo)


_STEPS = [{"title": "Step 1", "description": "Do something", "step_order": 1}]


# ---------------------------------------------------------------------------
# Protocol create
# ---------------------------------------------------------------------------


async def test_create_protocol_populates_audit_fields(service):
    proto = await service.create_protocol(
        name="PEI Transfection",
        category="molecular_biology",
        author="ada",
        steps=_STEPS,
        created_by="user-1",
        updated_by="user-1",
    )
    assert proto.created_by == "user-1"
    assert proto.updated_by == "user-1"


async def test_create_protocol_defaults_updated_by_to_created_by(service):
    proto = await service.create_protocol(
        name="Cell Culture",
        category="cell_culture",
        author="grace",
        steps=_STEPS,
        created_by="user-2",
    )
    assert proto.created_by == "user-2"
    assert proto.updated_by == "user-2"


async def test_create_protocol_none_audit_fields_by_default(service):
    """Backward-compat: no audit kwargs — should not raise."""
    proto = await service.create_protocol(
        name="Seed Protocol",
        category="general",
        author="seed",
        steps=[],
    )
    assert proto.created_by is None
    assert proto.updated_by is None


# ---------------------------------------------------------------------------
# Protocol update (creates new version)
# ---------------------------------------------------------------------------


async def test_update_protocol_populates_updated_by(service):
    proto = await service.create_protocol(
        name="PEI Transfection",
        category="molecular_biology",
        author="ada",
        steps=_STEPS,
        created_by="user-1",
    )
    updated = await service.update_protocol(
        protocol_id=proto.id,
        changelog="Added safety note",
        steps=_STEPS,
        updated_by="user-3",
    )
    assert updated.updated_by == "user-3"


# ---------------------------------------------------------------------------
# Protocol archive
# ---------------------------------------------------------------------------


async def test_archive_protocol_populates_updated_by(service):
    proto = await service.create_protocol(
        name="Old Protocol",
        category="general",
        author="ada",
        steps=[],
        created_by="user-1",
    )
    archived = await service.archive_protocol(proto.id, updated_by="user-4")
    assert archived.is_archived is True
    assert archived.updated_by == "user-4"
