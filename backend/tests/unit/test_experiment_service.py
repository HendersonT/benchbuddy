from __future__ import annotations

import pytest
from uuid import uuid4

from src.domain.experiments.entities import Experiment, ExperimentMaterial, ExperimentResult
from src.domain.experiments.errors import ExperimentNotFoundError, InvalidExperimentStateError
from src.domain.experiments.services import ExperimentService
from src.domain.inventory.entities import Part, StockItem
from src.domain.inventory.services import InventoryService
from tests.fakes.experiments import InMemoryExperimentRepository
from tests.fakes.inventory import InMemoryInventoryRepository, InMemoryLocationRepository
from tests.fakes.events import InMemoryEventBus


@pytest.fixture
def experiment_repo():
    return InMemoryExperimentRepository()


@pytest.fixture
def inventory_repo():
    return InMemoryInventoryRepository()


@pytest.fixture
def location_repo():
    return InMemoryLocationRepository()


@pytest.fixture
def event_bus():
    return InMemoryEventBus()


@pytest.fixture
def inventory_service(inventory_repo, location_repo, event_bus):
    return InventoryService(inventory_repo, location_repo, event_bus)


@pytest.fixture
def service(experiment_repo, inventory_service, event_bus):
    return ExperimentService(experiment_repo, inventory_service, event_bus)


# ---------------------------------------------------------------------------
# Create experiment
# ---------------------------------------------------------------------------


async def test_create_experiment(service, experiment_repo):
    exp = await service.create_experiment(
        title="PEI Transfection",
        experimenter="grace",
        notes="6-well plates",
    )

    assert exp.title == "PEI Transfection"
    assert exp.experimenter == "grace"
    assert exp.status == "in_progress"
    stored = await experiment_repo.get(exp.id)
    assert stored is not None
    assert stored.title == "PEI Transfection"


async def test_create_experiment_with_tags(service):
    exp = await service.create_experiment(
        title="Flow Cytometry",
        experimenter="ada",
        tags=["cd22", "flow"],
    )

    assert exp.tags == ["cd22", "flow"]


# ---------------------------------------------------------------------------
# Add material — deducts from inventory
# ---------------------------------------------------------------------------


async def test_add_material_deducts_from_inventory(
    service, experiment_repo, inventory_repo, inventory_service,
):
    # Set up inventory
    part = Part(name="PEI", ipn="REA-0100", reorder_threshold=0)
    await inventory_repo.create_part(part)
    stock_item = await inventory_service.receive_stock(
        part_id=part.id, quantity=100, lot_number="LOT1",
        location_id=None, performed_by="ada",
    )

    # Create experiment
    exp = await service.create_experiment(
        title="Transfection", experimenter="grace",
    )

    # Add material
    material = await service.add_material(
        experiment_id=exp.id,
        part_id=part.id,
        stock_item_id=stock_item.id,
        planned_quantity=18,
        actual_quantity=18,
        unit="uL",
        performed_by="grace",
    )

    assert material.experiment_id == exp.id
    assert material.part_id == part.id
    assert material.actual_quantity == 18

    # Verify inventory was deducted
    updated_stock = await inventory_repo.get_stock_item(stock_item.id)
    assert updated_stock.quantity == 82  # 100 - 18

    # Verify transaction has experiment_id
    txns = await inventory_repo.get_transactions(stock_item_id=stock_item.id)
    consume_txns = [t for t in txns if t.transaction_type == "consumed"]
    assert len(consume_txns) == 1
    assert consume_txns[0].experiment_id == exp.id


async def test_add_material_fails_for_completed_experiment(
    service, inventory_repo, inventory_service,
):
    part = Part(name="PEI", ipn="REA-0100")
    await inventory_repo.create_part(part)
    stock_item = await inventory_service.receive_stock(
        part_id=part.id, quantity=100, lot_number=None,
        location_id=None, performed_by="ada",
    )

    exp = await service.create_experiment(
        title="Done Experiment", experimenter="grace",
    )
    await service.complete_experiment(exp.id)

    with pytest.raises(InvalidExperimentStateError):
        await service.add_material(
            experiment_id=exp.id,
            part_id=part.id,
            stock_item_id=stock_item.id,
            planned_quantity=10,
            actual_quantity=10,
            unit="uL",
            performed_by="grace",
        )


async def test_add_material_fails_for_abandoned_experiment(
    service, experiment_repo, inventory_repo, inventory_service,
):
    part = Part(name="PEI", ipn="REA-0100")
    await inventory_repo.create_part(part)
    stock_item = await inventory_service.receive_stock(
        part_id=part.id, quantity=100, lot_number=None,
        location_id=None, performed_by="ada",
    )

    exp = await service.create_experiment(
        title="Abandoned Experiment", experimenter="grace",
    )
    # Manually set to abandoned
    exp.status = "abandoned"
    await experiment_repo.update(exp)

    with pytest.raises(InvalidExperimentStateError):
        await service.add_material(
            experiment_id=exp.id,
            part_id=part.id,
            stock_item_id=stock_item.id,
            planned_quantity=10,
            actual_quantity=10,
            unit="uL",
            performed_by="grace",
        )


async def test_add_material_without_stock_deduction(service, experiment_repo):
    """Adding material without stock_item_id records material but skips deduction."""
    exp = await service.create_experiment(
        title="Quick Test", experimenter="grace",
    )

    material = await service.add_material(
        experiment_id=exp.id,
        part_id=uuid4(),
        stock_item_id=None,
        planned_quantity=5,
        actual_quantity=5,
        unit="mL",
        performed_by="grace",
    )

    assert material.actual_quantity == 5
    assert material.stock_item_id is None


# ---------------------------------------------------------------------------
# Record result
# ---------------------------------------------------------------------------


async def test_record_result(service, experiment_repo):
    exp = await service.create_experiment(
        title="Gel Test", experimenter="grace",
    )

    result = await service.record_result(
        experiment_id=exp.id,
        result_type="gel_image",
        title="Lane 1-6",
        description="Expected band at 1.2 kb",
    )

    assert result.experiment_id == exp.id
    assert result.result_type == "gel_image"
    assert result.title == "Lane 1-6"

    results = await experiment_repo.get_results(exp.id)
    assert len(results) == 1


async def test_record_result_with_structured_data(service):
    exp = await service.create_experiment(
        title="Measurement", experimenter="ada",
    )

    result = await service.record_result(
        experiment_id=exp.id,
        result_type="measurement",
        title="OD600 readings",
        data={"readings": [0.4, 0.5, 0.6], "unit": "AU"},
    )

    assert result.data == {"readings": [0.4, 0.5, 0.6], "unit": "AU"}


async def test_record_result_fails_for_nonexistent_experiment(service):
    with pytest.raises(ExperimentNotFoundError):
        await service.record_result(
            experiment_id=uuid4(),
            result_type="text_note",
            title="Note",
        )


# ---------------------------------------------------------------------------
# Delete result
# ---------------------------------------------------------------------------


async def test_delete_result(service, experiment_repo):
    exp = await service.create_experiment(
        title="Delete Test", experimenter="grace",
    )
    result = await service.record_result(
        experiment_id=exp.id,
        result_type="text_note",
        title="Temp note",
    )

    await service.delete_result(result.id)

    results = await experiment_repo.get_results(exp.id)
    assert len(results) == 0


# ---------------------------------------------------------------------------
# Complete experiment
# ---------------------------------------------------------------------------


async def test_complete_experiment(service, experiment_repo, event_bus):
    exp = await service.create_experiment(
        title="Finish Me", experimenter="grace",
    )

    completed = await service.complete_experiment(exp.id)

    assert completed.status == "completed"
    stored = await experiment_repo.get(exp.id)
    assert stored.status == "completed"
    # Should publish an event
    assert len(event_bus.published) == 1


async def test_complete_experiment_fails_for_nonexistent(service):
    with pytest.raises(ExperimentNotFoundError):
        await service.complete_experiment(uuid4())


async def test_complete_already_completed_experiment_fails(service):
    exp = await service.create_experiment(
        title="Already Done", experimenter="grace",
    )
    await service.complete_experiment(exp.id)

    with pytest.raises(InvalidExperimentStateError):
        await service.complete_experiment(exp.id)


# ---------------------------------------------------------------------------
# Update experiment
# ---------------------------------------------------------------------------


async def test_update_experiment(service, experiment_repo):
    exp = await service.create_experiment(
        title="Original", experimenter="grace",
    )

    updated = await service.update_experiment(
        experiment_id=exp.id,
        title="Updated Title",
        notes="New notes",
    )

    assert updated.title == "Updated Title"
    assert updated.notes == "New notes"


async def test_update_nonexistent_experiment_fails(service):
    with pytest.raises(ExperimentNotFoundError):
        await service.update_experiment(
            experiment_id=uuid4(),
            title="Nope",
        )


# ---------------------------------------------------------------------------
# List experiments
# ---------------------------------------------------------------------------


async def test_list_experiments_filters_by_status(service):
    await service.create_experiment(title="Exp A", experimenter="grace")
    exp_b = await service.create_experiment(title="Exp B", experimenter="grace")
    await service.complete_experiment(exp_b.id)

    in_progress, _ = await service.list_experiments(status="in_progress")
    assert len(in_progress) == 1
    assert in_progress[0].title == "Exp A"

    completed, _ = await service.list_experiments(status="completed")
    assert len(completed) == 1
    assert completed[0].title == "Exp B"


async def test_list_experiments_filters_by_experimenter(service):
    await service.create_experiment(title="Exp A", experimenter="grace")
    await service.create_experiment(title="Exp B", experimenter="ada")

    grace_exps, _ = await service.list_experiments(experimenter="grace")
    assert len(grace_exps) == 1
    assert grace_exps[0].experimenter == "grace"


async def test_list_experiments_search(service):
    await service.create_experiment(title="PEI Transfection", experimenter="grace")
    await service.create_experiment(title="Flow Cytometry", experimenter="ada")

    results, _ = await service.list_experiments(search="transfection")
    assert len(results) == 1
    assert results[0].title == "PEI Transfection"


# ---------------------------------------------------------------------------
# Get experiment detail
# ---------------------------------------------------------------------------


async def test_get_experiment_not_found(service):
    result = await service.get_experiment(uuid4())
    assert result is None


async def test_get_experiment_returns_experiment(service):
    exp = await service.create_experiment(
        title="Detail Test", experimenter="grace",
    )

    result = await service.get_experiment(exp.id)
    assert result is not None
    assert result.title == "Detail Test"


# ---------------------------------------------------------------------------
# Get materials and results
# ---------------------------------------------------------------------------


async def test_get_materials(service, experiment_repo):
    exp = await service.create_experiment(title="Mat Test", experimenter="grace")
    await service.add_material(
        experiment_id=exp.id,
        part_id=uuid4(),
        stock_item_id=None,
        planned_quantity=5,
        actual_quantity=5,
        unit="mL",
        performed_by="grace",
    )

    materials = await service.get_materials(exp.id)
    assert len(materials) == 1


async def test_get_results(service, experiment_repo):
    exp = await service.create_experiment(title="Res Test", experimenter="grace")
    await service.record_result(
        experiment_id=exp.id,
        result_type="text_note",
        title="Note 1",
    )
    await service.record_result(
        experiment_id=exp.id,
        result_type="measurement",
        title="Reading 1",
    )

    results = await service.get_results(exp.id)
    assert len(results) == 2


# ---------------------------------------------------------------------------
# Audit fields (F-15-01)
# ---------------------------------------------------------------------------


async def test_create_experiment_populates_created_by(service):
    """F-15-01: created_by + updated_by must be set on every new experiment."""
    exp = await service.create_experiment(
        title="t",
        experimenter="grace",
        created_by="user-123",
        updated_by="user-123",
    )
    assert exp.created_by == "user-123"
    assert exp.updated_by == "user-123"


async def test_create_experiment_updated_by_defaults_to_created_by(service):
    """F-15-01: updated_by falls back to created_by when not passed separately."""
    exp = await service.create_experiment(
        title="t",
        experimenter="grace",
        created_by="user-123",
    )
    assert exp.created_by == "user-123"
    assert exp.updated_by == "user-123"


async def test_update_experiment_populates_updated_by(service):
    """F-15-01: updated_by is rewritten on each update; created_by is preserved."""
    exp = await service.create_experiment(
        title="t",
        experimenter="grace",
        created_by="alice",
        updated_by="alice",
    )
    updated = await service.update_experiment(
        experiment_id=exp.id,
        title="new",
        updated_by="bob",
    )
    assert updated.created_by == "alice"  # unchanged
    assert updated.updated_by == "bob"


async def test_add_material_populates_audit_fields(service):
    """F-15-01: materials carry created_by/updated_by from the caller."""
    exp = await service.create_experiment(
        title="t", experimenter="grace", created_by="alice",
    )
    material = await service.add_material(
        experiment_id=exp.id,
        part_id=uuid4(),
        stock_item_id=None,
        planned_quantity=5,
        actual_quantity=5,
        unit="mL",
        performed_by="grace",
        created_by="alice",
        updated_by="alice",
    )
    assert material.created_by == "alice"
    assert material.updated_by == "alice"


async def test_record_result_populates_audit_fields(service):
    """F-15-01: results carry created_by/updated_by from the caller."""
    exp = await service.create_experiment(
        title="t", experimenter="grace", created_by="alice",
    )
    result = await service.record_result(
        experiment_id=exp.id,
        result_type="text_note",
        title="Note",
        created_by="alice",
        updated_by="alice",
    )
    assert result.created_by == "alice"
    assert result.updated_by == "alice"
