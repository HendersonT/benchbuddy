from __future__ import annotations

import pytest
from uuid import uuid4

from src.domain.protocols.entities import Protocol, ProtocolVersion, ProtocolStep
from src.domain.protocols.errors import ProtocolNotFoundError, ProtocolVersionNotFoundError
from src.domain.protocols.services import ProtocolService
from tests.fakes.protocols import InMemoryProtocolRepository


@pytest.fixture
def repo():
    return InMemoryProtocolRepository()


@pytest.fixture
def service(repo):
    return ProtocolService(repo)


# ---------------------------------------------------------------------------
# Create protocol
# ---------------------------------------------------------------------------


async def test_create_protocol_creates_version_1_with_steps(service, repo):
    steps = [
        {"title": "Seed cells", "description": "Seed 1e6 cells per well", "step_order": 1},
        {"title": "Add PEI", "description": "Add 18 uL PEI", "step_order": 2},
    ]
    protocol = await service.create_protocol(
        name="PEI Transfection",
        category="molecular_biology",
        author="ada",
        steps=steps,
    )

    assert protocol.name == "PEI Transfection"
    assert protocol.category == "molecular_biology"
    assert protocol.current_version == 1

    # Verify version 1 was created
    versions = await repo.get_versions(protocol.id)
    assert len(versions) == 1
    assert versions[0].version == 1
    assert versions[0].protocol_id == protocol.id

    # Verify steps belong to the version
    version_steps = await repo.get_steps(versions[0].id)
    assert len(version_steps) == 2
    assert version_steps[0].title == "Seed cells"
    assert version_steps[1].title == "Add PEI"


async def test_create_protocol_without_steps(service, repo):
    protocol = await service.create_protocol(
        name="Empty Protocol",
        category="general",
        author="ada",
        steps=[],
    )

    assert protocol.current_version == 1
    versions = await repo.get_versions(protocol.id)
    assert len(versions) == 1
    version_steps = await repo.get_steps(versions[0].id)
    assert len(version_steps) == 0


# ---------------------------------------------------------------------------
# Update protocol (immutable versioning)
# ---------------------------------------------------------------------------


async def test_update_protocol_creates_new_version(service, repo):
    protocol = await service.create_protocol(
        name="PEI Transfection",
        category="molecular_biology",
        author="ada",
        steps=[
            {"title": "Seed cells", "description": "Seed 1e6", "step_order": 1},
        ],
    )

    updated = await service.update_protocol(
        protocol_id=protocol.id,
        changelog="Added incubation step",
        steps=[
            {"title": "Seed cells", "description": "Seed 1e6", "step_order": 1},
            {"title": "Incubate", "description": "37C for 4h", "step_order": 2},
        ],
        updated_by="grace",
    )

    assert updated.current_version == 2

    # Old version still exists
    versions = await repo.get_versions(protocol.id)
    assert len(versions) == 2

    # Version 1 has 1 step
    v1_steps = await repo.get_steps(versions[0].id)
    assert len(v1_steps) == 1

    # Version 2 has 2 steps
    v2_steps = await repo.get_steps(versions[1].id)
    assert len(v2_steps) == 2
    assert v2_steps[1].title == "Incubate"


async def test_update_protocol_increments_version_counter(service, repo):
    protocol = await service.create_protocol(
        name="Flow Protocol",
        category="assay",
        author="ada",
        steps=[{"title": "Step 1", "description": "", "step_order": 1}],
    )
    assert protocol.current_version == 1

    await service.update_protocol(
        protocol_id=protocol.id,
        changelog="v2",
        steps=[{"title": "Step 1 updated", "description": "", "step_order": 1}],
        updated_by="grace",
    )

    await service.update_protocol(
        protocol_id=protocol.id,
        changelog="v3",
        steps=[{"title": "Step 1 final", "description": "", "step_order": 1}],
        updated_by="ada",
    )

    proto = await repo.get(protocol.id)
    assert proto.current_version == 3
    versions = await repo.get_versions(protocol.id)
    assert len(versions) == 3


async def test_update_nonexistent_protocol_fails(service):
    with pytest.raises(ProtocolNotFoundError):
        await service.update_protocol(
            protocol_id=uuid4(),
            changelog="nope",
            steps=[],
            updated_by="grace",
        )


# ---------------------------------------------------------------------------
# Get protocol with steps
# ---------------------------------------------------------------------------


async def test_get_protocol_with_steps_returns_latest_version(service, repo):
    protocol = await service.create_protocol(
        name="Lysis Protocol",
        category="molecular_biology",
        author="ada",
        steps=[
            {"title": "Add buffer", "description": "1 mL lysis buffer", "step_order": 1},
        ],
    )

    await service.update_protocol(
        protocol_id=protocol.id,
        changelog="Added centrifuge step",
        steps=[
            {"title": "Add buffer", "description": "1 mL lysis buffer", "step_order": 1},
            {"title": "Centrifuge", "description": "14000g 10min", "step_order": 2},
        ],
        updated_by="grace",
    )

    proto, version, steps = await service.get_protocol_with_steps(protocol.id)

    assert proto.name == "Lysis Protocol"
    assert version.version == 2
    assert len(steps) == 2
    assert steps[1].title == "Centrifuge"


async def test_get_protocol_with_steps_specific_version(service, repo):
    protocol = await service.create_protocol(
        name="PCR Protocol",
        category="molecular_biology",
        author="ada",
        steps=[
            {"title": "Denature", "description": "95C 30s", "step_order": 1},
        ],
    )

    await service.update_protocol(
        protocol_id=protocol.id,
        changelog="Added annealing step",
        steps=[
            {"title": "Denature", "description": "95C 30s", "step_order": 1},
            {"title": "Anneal", "description": "55C 30s", "step_order": 2},
        ],
        updated_by="grace",
    )

    versions = await repo.get_versions(protocol.id)
    v1_id = versions[0].id

    proto, version, steps = await service.get_protocol_with_steps(
        protocol.id, version_id=v1_id,
    )

    assert version.version == 1
    assert len(steps) == 1
    assert steps[0].title == "Denature"


async def test_get_protocol_with_steps_nonexistent_fails(service):
    with pytest.raises(ProtocolNotFoundError):
        await service.get_protocol_with_steps(uuid4())


async def test_get_protocol_with_steps_bad_version_fails(service):
    protocol = await service.create_protocol(
        name="Test", category="general", author="ada", steps=[],
    )

    with pytest.raises(ProtocolVersionNotFoundError):
        await service.get_protocol_with_steps(protocol.id, version_id=uuid4())


# ---------------------------------------------------------------------------
# Archive protocol
# ---------------------------------------------------------------------------


async def test_archive_protocol(service, repo):
    protocol = await service.create_protocol(
        name="Old Protocol",
        category="general",
        author="ada",
        steps=[],
    )

    archived = await service.archive_protocol(protocol.id)
    assert archived.is_archived is True

    stored = await repo.get(protocol.id)
    assert stored.is_archived is True


async def test_archive_nonexistent_protocol_fails(service):
    with pytest.raises(ProtocolNotFoundError):
        await service.archive_protocol(uuid4())


# ---------------------------------------------------------------------------
# List protocols
# ---------------------------------------------------------------------------


async def test_list_protocols_excludes_archived(service):
    await service.create_protocol(
        name="Active", category="general", author="ada", steps=[],
    )
    proto_b = await service.create_protocol(
        name="Archived", category="general", author="ada", steps=[],
    )
    await service.archive_protocol(proto_b.id)

    results, _ = await service.list_protocols()
    assert len(results) == 1
    assert results[0].name == "Active"


async def test_list_protocols_filter_by_category(service):
    await service.create_protocol(
        name="PCR", category="molecular_biology", author="ada", steps=[],
    )
    await service.create_protocol(
        name="Flow", category="assay", author="ada", steps=[],
    )

    results, _ = await service.list_protocols(category="assay")
    assert len(results) == 1
    assert results[0].name == "Flow"


async def test_list_protocols_search(service):
    await service.create_protocol(
        name="PEI Transfection", category="molecular_biology",
        author="ada", steps=[],
    )
    await service.create_protocol(
        name="Flow Cytometry", category="assay", author="ada", steps=[],
    )

    results, _ = await service.list_protocols(search="transfection")
    assert len(results) == 1
    assert results[0].name == "PEI Transfection"


# ---------------------------------------------------------------------------
# Steps with materials and equipment
# ---------------------------------------------------------------------------


async def test_steps_preserve_expected_materials_and_equipment(service, repo):
    part_id = str(uuid4())
    protocol = await service.create_protocol(
        name="With Materials",
        category="molecular_biology",
        author="ada",
        steps=[
            {
                "title": "Mix",
                "description": "Mix reagents",
                "step_order": 1,
                "expected_materials": [
                    {"part_id": part_id, "quantity": 10, "unit": "uL"},
                ],
                "expected_equipment": ["vortex", "pipette"],
            },
        ],
    )

    versions = await repo.get_versions(protocol.id)
    steps = await repo.get_steps(versions[0].id)
    assert len(steps) == 1
    assert steps[0].expected_materials == [
        {"part_id": part_id, "quantity": 10, "unit": "uL"},
    ]
    assert steps[0].expected_equipment == ["vortex", "pipette"]


# ---------------------------------------------------------------------------
# Get versions list
# ---------------------------------------------------------------------------


async def test_get_versions(service, repo):
    protocol = await service.create_protocol(
        name="Version Test", category="general", author="ada", steps=[],
    )
    await service.update_protocol(
        protocol_id=protocol.id, changelog="v2", steps=[], updated_by="grace",
    )

    versions = await service.get_versions(protocol.id)
    assert len(versions) == 2
    assert versions[0].version == 1
    assert versions[1].version == 2
    assert versions[1].changelog == "v2"
