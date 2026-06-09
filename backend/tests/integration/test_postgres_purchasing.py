from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from src.adapters.postgres.inventory import PostgresInventoryRepository
from src.adapters.postgres.purchasing import PostgresPurchaseRepository
from src.domain.inventory.entities import Part
from src.domain.purchasing.entities import (
    POLine,
    PurchaseOrder,
    Supplier,
    SupplierPart,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def purchase_repo(engine):
    return PostgresPurchaseRepository(engine)


@pytest.fixture
def inventory_repo(engine):
    """Needed to create parts that PO lines and supplier_parts reference."""
    return PostgresInventoryRepository(engine)


async def _create_test_part(inventory_repo, suffix="001") -> Part:
    part = Part(ipn=f"PUR-{suffix}-{uuid4().hex[:4]}", name=f"Purchase Test Part {suffix}")
    return await inventory_repo.create_part(part)


# ---------------------------------------------------------------------------
# Supplier CRUD
# ---------------------------------------------------------------------------


class TestSupplierCRUD:
    async def test_create_and_get_supplier(self, purchase_repo):
        supplier = Supplier(
            name="Thermo Fisher",
            description="Major lab supplier",
            website="https://thermofisher.com",
        )
        created = await purchase_repo.create_supplier(supplier)

        fetched = await purchase_repo.get_supplier(created.id)
        assert fetched is not None
        assert fetched.name == "Thermo Fisher"
        assert fetched.description == "Major lab supplier"
        assert fetched.website == "https://thermofisher.com"

    async def test_get_supplier_returns_none(self, purchase_repo):
        result = await purchase_repo.get_supplier(uuid4())
        assert result is None

    async def test_get_supplier_by_name(self, purchase_repo):
        supplier = Supplier(name="Sigma-Aldrich")
        await purchase_repo.create_supplier(supplier)

        fetched = await purchase_repo.get_supplier_by_name("Sigma-Aldrich")
        assert fetched is not None
        assert fetched.name == "Sigma-Aldrich"

    async def test_get_supplier_by_name_returns_none(self, purchase_repo):
        result = await purchase_repo.get_supplier_by_name("Nonexistent")
        assert result is None

    async def test_update_supplier(self, purchase_repo):
        supplier = Supplier(name="Old Name")
        await purchase_repo.create_supplier(supplier)

        supplier.name = "New Name"
        supplier.phone = "555-1234"
        await purchase_repo.update_supplier(supplier)

        fetched = await purchase_repo.get_supplier(supplier.id)
        assert fetched is not None
        assert fetched.name == "New Name"
        assert fetched.phone == "555-1234"

    async def test_list_suppliers_excludes_archived(self, purchase_repo):
        await purchase_repo.create_supplier(Supplier(name="Active Supplier"))
        await purchase_repo.create_supplier(
            Supplier(name="Archived Supplier", is_archived=True)
        )

        suppliers = await purchase_repo.list_suppliers()
        assert len(suppliers) == 1
        assert suppliers[0].name == "Active Supplier"

    async def test_list_suppliers_includes_archived(self, purchase_repo):
        await purchase_repo.create_supplier(Supplier(name="Active Supplier 2"))
        await purchase_repo.create_supplier(
            Supplier(name="Archived Supplier 2", is_archived=True)
        )

        suppliers = await purchase_repo.list_suppliers(include_archived=True)
        assert len(suppliers) == 2


# ---------------------------------------------------------------------------
# SupplierPart operations
# ---------------------------------------------------------------------------


class TestSupplierParts:
    async def test_create_and_get_supplier_parts(
        self, purchase_repo, inventory_repo
    ):
        supplier = Supplier(name="VWR International")
        await purchase_repo.create_supplier(supplier)
        part = await _create_test_part(inventory_repo)

        sp = SupplierPart(
            part_id=part.id,
            supplier_id=supplier.id,
            sku="VWR-12345",
            manufacturer="Some Mfg",
            mpn="MPN-001",
            price=Decimal("29.99"),
            pack_size="500mL",
        )
        await purchase_repo.create_supplier_part(sp)

        parts_for_supplier = await purchase_repo.get_supplier_parts(supplier.id)
        assert len(parts_for_supplier) == 1
        assert parts_for_supplier[0].sku == "VWR-12345"
        assert parts_for_supplier[0].price == Decimal("29.99")

    async def test_get_supplier_parts_for_part(
        self, purchase_repo, inventory_repo
    ):
        s1 = Supplier(name="Supplier Alpha")
        s2 = Supplier(name="Supplier Beta")
        await purchase_repo.create_supplier(s1)
        await purchase_repo.create_supplier(s2)

        part = await _create_test_part(inventory_repo, suffix="SP")

        await purchase_repo.create_supplier_part(
            SupplierPart(
                part_id=part.id,
                supplier_id=s1.id,
                sku="ALPHA-001",
                price=Decimal("10.00"),
            )
        )
        await purchase_repo.create_supplier_part(
            SupplierPart(
                part_id=part.id,
                supplier_id=s2.id,
                sku="BETA-001",
                price=Decimal("12.50"),
            )
        )

        sp_list = await purchase_repo.get_supplier_parts_for_part(part.id)
        assert len(sp_list) == 2


# ---------------------------------------------------------------------------
# PurchaseOrder CRUD
# ---------------------------------------------------------------------------


class TestPurchaseOrders:
    async def test_create_and_get_purchase_order(self, purchase_repo):
        supplier = Supplier(name="PO Test Supplier")
        await purchase_repo.create_supplier(supplier)

        po = PurchaseOrder(
            supplier_id=supplier.id,
            reference="PO-2024-001",
            order_date=datetime(2024, 6, 15, tzinfo=timezone.utc),
            status="complete",
            notes="Rush order",
        )
        created = await purchase_repo.create_purchase_order(po)

        fetched = await purchase_repo.get_purchase_order(created.id)
        assert fetched is not None
        assert fetched.reference == "PO-2024-001"
        assert fetched.status == "complete"
        assert fetched.notes == "Rush order"

    async def test_get_purchase_order_returns_none(self, purchase_repo):
        result = await purchase_repo.get_purchase_order(uuid4())
        assert result is None

    async def test_get_purchase_order_by_reference(self, purchase_repo):
        supplier = Supplier(name="Ref Test Supplier")
        await purchase_repo.create_supplier(supplier)

        po = PurchaseOrder(
            supplier_id=supplier.id,
            reference="PO-REF-100",
        )
        await purchase_repo.create_purchase_order(po)

        fetched = await purchase_repo.get_purchase_order_by_reference("PO-REF-100")
        assert fetched is not None
        assert fetched.reference == "PO-REF-100"

    async def test_get_purchase_order_by_reference_returns_none(self, purchase_repo):
        result = await purchase_repo.get_purchase_order_by_reference("NONEXISTENT")
        assert result is None

    async def test_list_purchase_orders_filter_by_supplier(self, purchase_repo):
        s1 = Supplier(name="Supplier LPO 1")
        s2 = Supplier(name="Supplier LPO 2")
        await purchase_repo.create_supplier(s1)
        await purchase_repo.create_supplier(s2)

        await purchase_repo.create_purchase_order(
            PurchaseOrder(supplier_id=s1.id, reference="PO-S1-001")
        )
        await purchase_repo.create_purchase_order(
            PurchaseOrder(supplier_id=s1.id, reference="PO-S1-002")
        )
        await purchase_repo.create_purchase_order(
            PurchaseOrder(supplier_id=s2.id, reference="PO-S2-001")
        )

        result, _ = await purchase_repo.list_purchase_orders(supplier_id=s1.id)
        assert len(result) == 2

    async def test_list_purchase_orders_filter_by_status(self, purchase_repo):
        supplier = Supplier(name="Status Filter Supplier")
        await purchase_repo.create_supplier(supplier)

        await purchase_repo.create_purchase_order(
            PurchaseOrder(
                supplier_id=supplier.id, reference="PO-STAT-001", status="pending"
            )
        )
        await purchase_repo.create_purchase_order(
            PurchaseOrder(
                supplier_id=supplier.id, reference="PO-STAT-002", status="complete"
            )
        )

        pending, _ = await purchase_repo.list_purchase_orders(status="pending")
        assert len(pending) == 1
        assert pending[0].status == "pending"

    async def test_list_purchase_orders_cursor_pagination(self, purchase_repo):
        supplier = Supplier(name="Pagination Supplier")
        await purchase_repo.create_supplier(supplier)

        for i in range(5):
            await purchase_repo.create_purchase_order(
                PurchaseOrder(
                    supplier_id=supplier.id,
                    reference=f"PO-PAGE-{i:04d}",
                )
            )

        page1, cursor1 = await purchase_repo.list_purchase_orders(limit=2)
        assert len(page1) == 2
        assert cursor1 is not None

        page2, cursor2 = await purchase_repo.list_purchase_orders(
            limit=2, cursor=cursor1
        )
        assert len(page2) == 2
        assert cursor2 is not None

        page3, cursor3 = await purchase_repo.list_purchase_orders(
            limit=2, cursor=cursor2
        )
        assert len(page3) == 1
        assert cursor3 is None

        all_ids = [po.id for po in page1 + page2 + page3]
        assert len(set(all_ids)) == 5


# ---------------------------------------------------------------------------
# PO Lines
# ---------------------------------------------------------------------------


class TestPOLines:
    async def test_create_and_get_po_lines(
        self, purchase_repo, inventory_repo
    ):
        supplier = Supplier(name="PO Line Supplier")
        await purchase_repo.create_supplier(supplier)

        po = PurchaseOrder(
            supplier_id=supplier.id,
            reference="PO-LINE-001",
        )
        await purchase_repo.create_purchase_order(po)

        part1 = await _create_test_part(inventory_repo, suffix="L1")
        part2 = await _create_test_part(inventory_repo, suffix="L2")

        await purchase_repo.create_po_line(
            POLine(
                purchase_order_id=po.id,
                part_id=part1.id,
                quantity=10,
                price=Decimal("25.00"),
            )
        )
        await purchase_repo.create_po_line(
            POLine(
                purchase_order_id=po.id,
                part_id=part2.id,
                quantity=5,
                price=Decimal("50.00"),
            )
        )

        lines = await purchase_repo.get_po_lines(po.id)
        assert len(lines) == 2
        prices = sorted([l.price for l in lines])
        assert prices == [Decimal("25.00"), Decimal("50.00")]


# ---------------------------------------------------------------------------
# Price History
# ---------------------------------------------------------------------------


class TestPriceHistory:
    async def test_get_price_history(self, purchase_repo, inventory_repo):
        supplier = Supplier(name="Price History Supplier")
        await purchase_repo.create_supplier(supplier)

        part = await _create_test_part(inventory_repo, suffix="PH")

        # Create two POs at different dates
        po1 = PurchaseOrder(
            supplier_id=supplier.id,
            reference="PO-PH-001",
            order_date=datetime(2024, 1, 15, tzinfo=timezone.utc),
        )
        po2 = PurchaseOrder(
            supplier_id=supplier.id,
            reference="PO-PH-002",
            order_date=datetime(2024, 6, 15, tzinfo=timezone.utc),
        )
        await purchase_repo.create_purchase_order(po1)
        await purchase_repo.create_purchase_order(po2)

        await purchase_repo.create_po_line(
            POLine(
                purchase_order_id=po1.id,
                part_id=part.id,
                quantity=10,
                price=Decimal("20.00"),
            )
        )
        await purchase_repo.create_po_line(
            POLine(
                purchase_order_id=po2.id,
                part_id=part.id,
                quantity=10,
                price=Decimal("25.00"),
            )
        )

        history = await purchase_repo.get_price_history(part.id)
        assert len(history) == 2
        # Should be ordered by order_date: Jan before Jun
        assert history[0].price == Decimal("20.00")
        assert history[1].price == Decimal("25.00")

    async def test_get_price_history_empty(self, purchase_repo):
        history = await purchase_repo.get_price_history(uuid4())
        assert history == []
