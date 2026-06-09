from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest

from src.adapters.postgres.inventory import (
    PostgresInventoryRepository,
    PostgresLocationRepository,
)
from src.domain.inventory.entities import (
    Category,
    Location,
    Part,
    StockItem,
    StockTransaction,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def inventory_repo(engine):
    return PostgresInventoryRepository(engine)


@pytest.fixture
def location_repo(engine):
    return PostgresLocationRepository(engine)


# ---------------------------------------------------------------------------
# Part CRUD
# ---------------------------------------------------------------------------


class TestPartCRUD:
    async def test_create_and_get_part(self, inventory_repo):
        part = Part(ipn="CHM-0001", name="Sodium Chloride", description="NaCl")
        created = await inventory_repo.create_part(part)

        fetched = await inventory_repo.get_part(created.id)
        assert fetched is not None
        assert fetched.ipn == "CHM-0001"
        assert fetched.name == "Sodium Chloride"
        assert fetched.description == "NaCl"

    async def test_get_part_returns_none_for_missing(self, inventory_repo):
        result = await inventory_repo.get_part(uuid4())
        assert result is None

    async def test_get_part_by_ipn(self, inventory_repo):
        part = Part(ipn="REA-0042", name="Test Reagent")
        await inventory_repo.create_part(part)

        fetched = await inventory_repo.get_part_by_ipn("REA-0042")
        assert fetched is not None
        assert fetched.name == "Test Reagent"

    async def test_get_part_by_ipn_returns_none(self, inventory_repo):
        result = await inventory_repo.get_part_by_ipn("NONEXISTENT")
        assert result is None

    async def test_update_part(self, inventory_repo):
        part = Part(ipn="CHM-0002", name="Old Name")
        await inventory_repo.create_part(part)

        part.name = "New Name"
        part.notes = "Updated notes"
        await inventory_repo.update_part(part)

        fetched = await inventory_repo.get_part(part.id)
        assert fetched is not None
        assert fetched.name == "New Name"
        assert fetched.notes == "Updated notes"

    async def test_archive_part_via_update(self, inventory_repo):
        part = Part(ipn="CHM-0003", name="To Archive")
        await inventory_repo.create_part(part)

        part.is_archived = True
        await inventory_repo.update_part(part)

        fetched = await inventory_repo.get_part(part.id)
        assert fetched is not None
        assert fetched.is_archived is True


# ---------------------------------------------------------------------------
# list_parts with filtering and pagination
# ---------------------------------------------------------------------------


class TestListParts:
    async def test_list_parts_excludes_archived_by_default(self, inventory_repo):
        await inventory_repo.create_part(Part(ipn="A-001", name="Active"))
        archived = Part(ipn="A-002", name="Archived", is_archived=True)
        await inventory_repo.create_part(archived)

        result, _ = await inventory_repo.list_parts()
        assert len(result) == 1
        assert result[0].ipn == "A-001"

    async def test_list_parts_includes_archived_when_requested(self, inventory_repo):
        await inventory_repo.create_part(Part(ipn="B-001", name="Active"))
        await inventory_repo.create_part(
            Part(ipn="B-002", name="Archived", is_archived=True)
        )

        result, _ = await inventory_repo.list_parts(include_archived=True)
        assert len(result) == 2

    async def test_list_parts_filter_by_category(self, inventory_repo):
        cat_id = uuid4()
        await inventory_repo.create_category(Category(id=cat_id, name="Chemicals"))

        await inventory_repo.create_part(
            Part(ipn="C-001", name="In Category", category_id=cat_id)
        )
        await inventory_repo.create_part(Part(ipn="C-002", name="No Category"))

        result, _ = await inventory_repo.list_parts(category_id=cat_id)
        assert len(result) == 1
        assert result[0].ipn == "C-001"

    async def test_list_parts_search(self, inventory_repo):
        await inventory_repo.create_part(Part(ipn="D-001", name="Ethanol"))
        await inventory_repo.create_part(Part(ipn="D-002", name="Methanol"))
        await inventory_repo.create_part(Part(ipn="D-003", name="Sodium Chloride"))

        result, _ = await inventory_repo.list_parts(search="thanol")
        assert len(result) == 2

    async def test_list_parts_cursor_pagination(self, inventory_repo):
        # Create 5 parts with predictable ordering
        for i in range(5):
            await inventory_repo.create_part(
                Part(ipn=f"PAG-{i:04d}", name=f"Part {i}")
            )

        # First page of 2
        page1, cursor1 = await inventory_repo.list_parts(limit=2)
        assert len(page1) == 2
        assert cursor1 is not None

        # Second page of 2
        page2, cursor2 = await inventory_repo.list_parts(limit=2, cursor=cursor1)
        assert len(page2) == 2
        assert cursor2 is not None

        # Third page should have 1 remaining
        page3, cursor3 = await inventory_repo.list_parts(limit=2, cursor=cursor2)
        assert len(page3) == 1
        assert cursor3 is None

        # All IDs should be unique across pages
        all_ids = [p.id for p in page1 + page2 + page3]
        assert len(set(all_ids)) == 5


# ---------------------------------------------------------------------------
# search_parts
# ---------------------------------------------------------------------------


class TestSearchParts:
    async def test_search_by_name(self, inventory_repo):
        await inventory_repo.create_part(Part(ipn="S-001", name="Trypsin"))
        await inventory_repo.create_part(Part(ipn="S-002", name="Trypan Blue"))
        await inventory_repo.create_part(Part(ipn="S-003", name="Ethanol"))

        results = await inventory_repo.search_parts("tryp")
        assert len(results) == 2

    async def test_search_by_ipn(self, inventory_repo):
        await inventory_repo.create_part(Part(ipn="REA-0100", name="Reagent X"))
        await inventory_repo.create_part(Part(ipn="CHM-0100", name="Chemical Y"))

        results = await inventory_repo.search_parts("REA-")
        assert len(results) == 1
        assert results[0].name == "Reagent X"

    async def test_search_excludes_archived(self, inventory_repo):
        await inventory_repo.create_part(Part(ipn="S-010", name="Active Item"))
        await inventory_repo.create_part(
            Part(ipn="S-011", name="Archived Item", is_archived=True)
        )

        results = await inventory_repo.search_parts("Item")
        assert len(results) == 1
        assert results[0].name == "Active Item"

    async def test_search_respects_limit(self, inventory_repo):
        for i in range(10):
            await inventory_repo.create_part(
                Part(ipn=f"LIM-{i:04d}", name=f"Similar Item {i}")
            )

        results = await inventory_repo.search_parts("Similar", limit=3)
        assert len(results) == 3


# ---------------------------------------------------------------------------
# StockItem operations
# ---------------------------------------------------------------------------


class TestStockItems:
    async def _create_part(self, repo):
        part = Part(ipn=f"STK-{uuid4().hex[:6]}", name="Stock Test Part")
        return await repo.create_part(part)

    async def test_create_and_get_stock_item(self, inventory_repo):
        part = await self._create_part(inventory_repo)
        item = StockItem(
            part_id=part.id,
            quantity=10.0,
            lot_number="LOT-001",
            status="in_stock",
        )
        created = await inventory_repo.create_stock_item(item)

        fetched = await inventory_repo.get_stock_item(created.id)
        assert fetched is not None
        assert fetched.quantity == 10.0
        assert fetched.lot_number == "LOT-001"
        assert fetched.part_id == part.id

    async def test_get_stock_item_returns_none(self, inventory_repo):
        result = await inventory_repo.get_stock_item(uuid4())
        assert result is None

    async def test_get_stock_items_for_part(self, inventory_repo):
        part = await self._create_part(inventory_repo)
        await inventory_repo.create_stock_item(
            StockItem(part_id=part.id, quantity=5.0, lot_number="LOT-A")
        )
        await inventory_repo.create_stock_item(
            StockItem(part_id=part.id, quantity=3.0, lot_number="LOT-B")
        )

        items = await inventory_repo.get_stock_items(part.id)
        assert len(items) == 2

    async def test_update_stock_item(self, inventory_repo):
        part = await self._create_part(inventory_repo)
        item = StockItem(part_id=part.id, quantity=10.0, status="in_stock")
        await inventory_repo.create_stock_item(item)

        item.quantity = 5.0
        item.status = "low"
        await inventory_repo.update_stock_item(item)

        fetched = await inventory_repo.get_stock_item(item.id)
        assert fetched is not None
        assert fetched.quantity == 5.0
        assert fetched.status == "low"

    async def test_get_current_stock(self, inventory_repo):
        part = await self._create_part(inventory_repo)
        await inventory_repo.create_stock_item(
            StockItem(part_id=part.id, quantity=10.0)
        )
        await inventory_repo.create_stock_item(
            StockItem(part_id=part.id, quantity=5.0)
        )

        total = await inventory_repo.get_current_stock(part.id)
        assert total == 15.0

    async def test_get_current_stock_returns_zero_for_no_stock(self, inventory_repo):
        total = await inventory_repo.get_current_stock(uuid4())
        assert total == 0.0


# ---------------------------------------------------------------------------
# F-08-06 — Decimal quantity / reorder_threshold round-trips (Numeric columns)
# ---------------------------------------------------------------------------


class TestDecimalQuantities:
    async def _create_part(self, repo, threshold=Decimal("0")):
        part = Part(
            ipn=f"DEC-{uuid4().hex[:6]}",
            name="Decimal Test Part",
            reorder_threshold=threshold,
        )
        return await repo.create_part(part)

    async def test_stock_item_quantity_roundtrips_decimal(self, inventory_repo):
        part = await self._create_part(inventory_repo)
        item = StockItem(part_id=part.id, quantity=Decimal("18.5"))
        await inventory_repo.create_stock_item(item)

        fetched = await inventory_repo.get_stock_item(item.id)
        assert isinstance(fetched.quantity, Decimal)
        assert fetched.quantity == Decimal("18.5")

    async def test_reorder_threshold_roundtrips_decimal(self, inventory_repo):
        part = await self._create_part(inventory_repo, threshold=Decimal("2.5"))
        fetched = await inventory_repo.get_part(part.id)
        assert isinstance(fetched.reorder_threshold, Decimal)
        assert fetched.reorder_threshold == Decimal("2.5")

    async def test_deduct_exact_decimal_arithmetic_at_db_layer(self, inventory_repo):
        """Regression: 0.3 - 0.1 - 0.1 must equal exactly 0.1 through Postgres."""
        part = await self._create_part(inventory_repo)
        item = StockItem(part_id=part.id, quantity=Decimal("0.3"))
        await inventory_repo.create_stock_item(item)

        for _ in range(2):
            current = await inventory_repo.get_stock_item(item.id)
            updated = StockItem(
                id=current.id,
                part_id=current.part_id,
                quantity=current.quantity - Decimal("0.1"),
                lot_number=current.lot_number,
                expiry_date=current.expiry_date,
                location_id=current.location_id,
                status=current.status,
                notes=current.notes,
            )
            txn = StockTransaction(
                stock_item_id=item.id,
                transaction_type="consumed",
                quantity=Decimal("-0.1"),
                performed_by="test",
            )
            await inventory_repo.update_stock_item_with_transaction(updated, txn)

        fetched = await inventory_repo.get_stock_item(item.id)
        assert fetched.quantity == Decimal("0.1")

    async def test_get_current_stock_returns_decimal_sum(self, inventory_repo):
        part = await self._create_part(inventory_repo)
        await inventory_repo.create_stock_item(
            StockItem(part_id=part.id, quantity=Decimal("1.5"))
        )
        await inventory_repo.create_stock_item(
            StockItem(part_id=part.id, quantity=Decimal("0.25"))
        )

        total = await inventory_repo.get_current_stock(part.id)
        assert isinstance(total, Decimal)
        assert total == Decimal("1.75")

    async def test_stock_summary_current_stock_decimal_burn_rate_float(
        self, inventory_repo
    ):
        part = await self._create_part(inventory_repo, threshold=Decimal("2"))
        await inventory_repo.create_stock_item(
            StockItem(part_id=part.id, quantity=Decimal("10.5"))
        )

        summary = await inventory_repo.get_stock_summary_for_parts([part.id])
        assert isinstance(summary[part.id]["current_stock"], Decimal)
        assert summary[part.id]["current_stock"] == Decimal("10.5")
        assert isinstance(summary[part.id]["burn_rate_per_day"], float)

    async def test_value_exceeding_scale_is_rounded_to_six_dp(self, inventory_repo):
        """numeric(16,6) rounds on insert — documents the precision contract."""
        part = await self._create_part(inventory_repo)
        item = StockItem(part_id=part.id, quantity=Decimal("1.1234567"))
        await inventory_repo.create_stock_item(item)

        fetched = await inventory_repo.get_stock_item(item.id)
        assert fetched.quantity == Decimal("1.123457")


# ---------------------------------------------------------------------------
# StockTransaction operations
# ---------------------------------------------------------------------------


class TestStockTransactions:
    async def _create_part_and_stock(self, repo):
        part = Part(ipn=f"TXN-{uuid4().hex[:6]}", name="Transaction Part")
        part = await repo.create_part(part)
        item = StockItem(part_id=part.id, quantity=10.0)
        item = await repo.create_stock_item(item)
        return part, item

    async def test_add_and_get_transaction(self, inventory_repo):
        part, item = await self._create_part_and_stock(inventory_repo)
        txn = StockTransaction(
            stock_item_id=item.id,
            transaction_type="received",
            quantity=10.0,
            reason="Initial stock",
            performed_by="test",
        )
        created = await inventory_repo.add_transaction(txn)
        assert created.id == txn.id

        txns = await inventory_repo.get_transactions(stock_item_id=item.id)
        assert len(txns) == 1
        assert txns[0].transaction_type == "received"
        assert txns[0].quantity == 10.0

    async def test_get_transactions_by_part_id(self, inventory_repo):
        part, item = await self._create_part_and_stock(inventory_repo)
        await inventory_repo.add_transaction(
            StockTransaction(
                stock_item_id=item.id,
                transaction_type="received",
                quantity=10.0,
                performed_by="test",
            )
        )
        await inventory_repo.add_transaction(
            StockTransaction(
                stock_item_id=item.id,
                transaction_type="consumed",
                quantity=-3.0,
                performed_by="test",
            )
        )

        txns = await inventory_repo.get_transactions(part_id=part.id)
        assert len(txns) == 2

    async def test_get_transactions_respects_limit(self, inventory_repo):
        part, item = await self._create_part_and_stock(inventory_repo)
        for i in range(5):
            await inventory_repo.add_transaction(
                StockTransaction(
                    stock_item_id=item.id,
                    transaction_type="received",
                    quantity=1.0,
                    performed_by="test",
                )
            )

        txns = await inventory_repo.get_transactions(stock_item_id=item.id, limit=3)
        assert len(txns) == 3


# ---------------------------------------------------------------------------
# Category operations
# ---------------------------------------------------------------------------


class TestCategories:
    async def test_create_and_get_category(self, inventory_repo):
        cat = Category(name="Chemicals", description="Lab chemicals")
        created = await inventory_repo.create_category(cat)

        fetched = await inventory_repo.get_category(created.id)
        assert fetched is not None
        assert fetched.name == "Chemicals"
        assert fetched.description == "Lab chemicals"

    async def test_get_category_returns_none(self, inventory_repo):
        result = await inventory_repo.get_category(uuid4())
        assert result is None

    async def test_list_root_categories(self, inventory_repo):
        await inventory_repo.create_category(Category(name="Chemicals"))
        await inventory_repo.create_category(Category(name="Reagents"))

        cats = await inventory_repo.list_categories()
        assert len(cats) == 2

    async def test_list_child_categories(self, inventory_repo):
        parent = Category(name="Chemicals")
        await inventory_repo.create_category(parent)

        child1 = Category(name="Acids", parent_id=parent.id)
        child2 = Category(name="Bases", parent_id=parent.id)
        await inventory_repo.create_category(child1)
        await inventory_repo.create_category(child2)

        children = await inventory_repo.list_categories(parent_id=parent.id)
        assert len(children) == 2

        # Root categories should not include children
        roots = await inventory_repo.list_categories()
        assert len(roots) == 1


# ---------------------------------------------------------------------------
# Location operations
# ---------------------------------------------------------------------------


class TestLocations:
    async def test_create_and_get_location(self, location_repo):
        loc = Location(name="Room 101", location_type="room", temperature="RT")
        created = await location_repo.create_location(loc)

        fetched = await location_repo.get_location(created.id)
        assert fetched is not None
        assert fetched.name == "Room 101"
        assert fetched.location_type == "room"
        assert fetched.temperature == "RT"

    async def test_get_location_returns_none(self, location_repo):
        result = await location_repo.get_location(uuid4())
        assert result is None

    async def test_list_root_locations(self, location_repo):
        await location_repo.create_location(
            Location(name="Building A", location_type="room")
        )
        await location_repo.create_location(
            Location(name="Building B", location_type="room")
        )

        locs = await location_repo.list_locations()
        assert len(locs) == 2

    async def test_list_child_locations(self, location_repo):
        room = Location(name="Room 101", location_type="room")
        await location_repo.create_location(room)

        freezer = Location(
            name="Freezer 1",
            location_type="freezer",
            parent_id=room.id,
            temperature="-80C",
        )
        await location_repo.create_location(freezer)

        children = await location_repo.list_locations(parent_id=room.id)
        assert len(children) == 1
        assert children[0].name == "Freezer 1"

    async def test_update_location(self, location_repo):
        loc = Location(name="Old Name", location_type="room")
        await location_repo.create_location(loc)

        loc.name = "New Name"
        loc.description = "Updated description"
        await location_repo.update_location(loc)

        fetched = await location_repo.get_location(loc.id)
        assert fetched is not None
        assert fetched.name == "New Name"
        assert fetched.description == "Updated description"

    async def test_get_location_contents(self, inventory_repo, location_repo):
        # Create a location
        loc = Location(name="Shelf 1", location_type="shelf")
        await location_repo.create_location(loc)

        # Create a part and stock item in that location
        part = Part(ipn="LOC-001", name="Located Item")
        await inventory_repo.create_part(part)
        await inventory_repo.create_stock_item(
            StockItem(
                part_id=part.id,
                quantity=5.0,
                location_id=loc.id,
            )
        )

        contents = await location_repo.get_location_contents(loc.id)
        assert len(contents) == 1
        assert contents[0].part_id == part.id

    async def test_get_location_tree(self, location_repo):
        room = Location(name="Room 101", location_type="room")
        await location_repo.create_location(room)

        freezer = Location(
            name="Freezer 1",
            location_type="freezer",
            parent_id=room.id,
        )
        await location_repo.create_location(freezer)

        shelf = Location(
            name="Shelf A",
            location_type="shelf",
            parent_id=freezer.id,
        )
        await location_repo.create_location(shelf)

        tree = await location_repo.get_location_tree()
        assert len(tree) == 3
