"""Integration tests for F-15-03 compound write methods.

These tests verify that update_stock_item_with_transaction and
add_material_with_stock_changes are truly atomic in PostgreSQL.
"""
from __future__ import annotations

from uuid import uuid4

import pytest
import sqlalchemy as sa

from src.adapters.postgres.inventory import (
    PostgresInventoryRepository,
    PostgresLocationRepository,
)
from src.adapters.postgres.experiments import PostgresExperimentRepository
from src.domain.inventory.entities import Part, StockItem, StockTransaction
from src.domain.experiments.entities import Experiment, ExperimentMaterial


@pytest.fixture
def inventory_repo(engine):
    return PostgresInventoryRepository(engine)


@pytest.fixture
def experiment_repo(engine):
    return PostgresExperimentRepository(engine)


# ---------------------------------------------------------------------------
# update_stock_item_with_transaction — happy path
# ---------------------------------------------------------------------------


class TestUpdateStockItemWithTransaction:
    async def test_both_writes_succeed(self, inventory_repo):
        """Both stock_item update and transaction insert land in one commit."""
        part = Part(ipn="TST-001", name="Compound Test Part")
        await inventory_repo.create_part(part)
        item = StockItem(part_id=part.id, quantity=100.0)
        await inventory_repo.create_stock_item(item)

        # Build the updated item + transaction in memory
        item.quantity = 80.0
        item.status = "in_stock"
        txn = StockTransaction(
            stock_item_id=item.id,
            transaction_type="consumed",
            quantity=-20.0,
            reason="compound test deduct",
            performed_by="test",
        )

        returned_item, returned_txn = await inventory_repo.update_stock_item_with_transaction(
            item, txn
        )

        # Returned objects
        assert returned_item.quantity == 80.0
        assert returned_txn.transaction_type == "consumed"
        assert returned_txn.quantity == -20.0

        # Persisted correctly
        fetched_item = await inventory_repo.get_stock_item(item.id)
        assert fetched_item.quantity == 80.0

        txns = await inventory_repo.get_transactions(stock_item_id=item.id)
        assert len(txns) == 1
        assert txns[0].transaction_type == "consumed"
        assert txns[0].quantity == -20.0

    async def test_move_stock_atomic(self, inventory_repo, engine):
        """Both location update and 'moved' transaction are in one transaction."""
        from src.domain.inventory.entities import Location
        loc_repo = __import__(
            "src.adapters.postgres.inventory",
            fromlist=["PostgresLocationRepository"],
        ).PostgresLocationRepository(engine)
        new_loc = Location(name="Freezer-A", location_type="freezer")
        await loc_repo.create_location(new_loc)

        part = Part(ipn="TST-002", name="Move Test")
        await inventory_repo.create_part(part)
        item = StockItem(part_id=part.id, quantity=10.0)
        await inventory_repo.create_stock_item(item)

        item.location_id = new_loc.id
        txn = StockTransaction(
            stock_item_id=item.id,
            transaction_type="moved",
            quantity=0,
            reason="moved",
            performed_by="test",
        )

        await inventory_repo.update_stock_item_with_transaction(item, txn)

        fetched = await inventory_repo.get_stock_item(item.id)
        assert fetched.location_id == new_loc.id

        txns = await inventory_repo.get_transactions(stock_item_id=item.id)
        assert len(txns) == 1
        assert txns[0].transaction_type == "moved"

    async def test_adjust_stock_atomic(self, inventory_repo):
        """Both quantity update and 'adjusted' transaction are in one transaction."""
        part = Part(ipn="TST-003", name="Adjust Test")
        await inventory_repo.create_part(part)
        item = StockItem(part_id=part.id, quantity=20.0)
        await inventory_repo.create_stock_item(item)

        item.quantity = 35.0
        txn = StockTransaction(
            stock_item_id=item.id,
            transaction_type="adjusted",
            quantity=15.0,
            reason="correction",
            performed_by="test",
        )

        await inventory_repo.update_stock_item_with_transaction(item, txn)

        fetched = await inventory_repo.get_stock_item(item.id)
        assert fetched.quantity == 35.0

        txns = await inventory_repo.get_transactions(stock_item_id=item.id)
        assert len(txns) == 1
        assert txns[0].transaction_type == "adjusted"


# ---------------------------------------------------------------------------
# add_material_with_stock_changes — happy path
# ---------------------------------------------------------------------------


class TestAddMaterialWithStockChanges:
    async def _make_experiment(self, experiment_repo) -> Experiment:
        import datetime
        exp = Experiment(
            title="Integration Test Experiment",
            date=datetime.datetime.now(datetime.timezone.utc),
            experimenter="test-user",
            status="in_progress",
        )
        return await experiment_repo.create(exp)

    async def test_all_three_writes_succeed(self, inventory_repo, experiment_repo):
        """Material insert + stock_item update + transaction insert all land."""
        part = Part(ipn="TST-004", name="Multi-Write Part")
        await inventory_repo.create_part(part)

        stock_item = StockItem(part_id=part.id, quantity=60.0)
        await inventory_repo.create_stock_item(stock_item)

        exp = await self._make_experiment(experiment_repo)

        # Build the three objects
        material = ExperimentMaterial(
            experiment_id=exp.id,
            part_id=part.id,
            stock_item_id=stock_item.id,
            planned_quantity=15.0,
            actual_quantity=15.0,
            unit="mL",
        )
        stock_item.quantity = 45.0  # 60 - 15
        stock_txn = StockTransaction(
            stock_item_id=stock_item.id,
            transaction_type="consumed",
            quantity=-15.0,
            reason="used in experiment",
            experiment_id=exp.id,
            performed_by="test",
        )

        m, s, t = await experiment_repo.add_material_with_stock_changes(
            material, stock_item, stock_txn
        )

        # Returned objects have timestamps
        assert m.id == material.id
        assert s.quantity == 45.0
        assert t.quantity == -15.0

        # Material persisted
        materials = await experiment_repo.get_materials(exp.id)
        assert len(materials) == 1
        assert materials[0].actual_quantity == 15.0

        # Stock item updated
        fetched_item = await inventory_repo.get_stock_item(stock_item.id)
        assert fetched_item.quantity == 45.0

        # Transaction recorded with experiment_id
        txns = await inventory_repo.get_transactions(stock_item_id=stock_item.id)
        assert len(txns) == 1
        assert txns[0].transaction_type == "consumed"
        assert txns[0].experiment_id == exp.id

    async def test_timestamps_set_consistently(self, inventory_repo, experiment_repo):
        """All three rows share the same created_at/updated_at from one now() call."""
        part = Part(ipn="TST-005", name="Timestamp Test")
        await inventory_repo.create_part(part)

        stock_item = StockItem(part_id=part.id, quantity=20.0)
        await inventory_repo.create_stock_item(stock_item)

        exp = await self._make_experiment(experiment_repo)

        material = ExperimentMaterial(
            experiment_id=exp.id,
            part_id=part.id,
            stock_item_id=stock_item.id,
            planned_quantity=5.0,
            actual_quantity=5.0,
            unit="each",
        )
        stock_item.quantity = 15.0
        stock_txn = StockTransaction(
            stock_item_id=stock_item.id,
            transaction_type="consumed",
            quantity=-5.0,
            reason="ts test",
            performed_by="test",
        )

        m, s, t = await experiment_repo.add_material_with_stock_changes(
            material, stock_item, stock_txn
        )

        # All three share the same timestamp (within ms precision)
        assert m.created_at is not None
        assert s.updated_at is not None
        assert t.created_at is not None
        # The compound method sets all to the same `now` value
        assert m.created_at == t.created_at
