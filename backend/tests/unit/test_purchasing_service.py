from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from src.domain.purchasing.entities import Supplier
from src.domain.purchasing.errors import DuplicatePOError, SupplierNotFoundError
from src.domain.purchasing.services import BudgetService, PurchasingService
from tests.fakes.purchasing import InMemoryBudgetRepository, InMemoryPurchaseRepository


@pytest.fixture
def repo():
    return InMemoryPurchaseRepository()


@pytest.fixture
def service(repo):
    return PurchasingService(repo)


async def test_create_supplier(service, repo):
    supplier = await service.create_supplier(
        name="Thermo Fisher",
        description="Life science supplier",
        website="https://thermofisher.com",
        phone="800-555-1234",
        address="168 Third Avenue, Waltham, MA",
    )

    assert supplier.name == "Thermo Fisher"
    assert supplier.description == "Life science supplier"
    assert supplier.website == "https://thermofisher.com"
    assert supplier.phone == "800-555-1234"
    assert supplier.address == "168 Third Avenue, Waltham, MA"

    stored = await repo.get_supplier(supplier.id)
    assert stored is not None
    assert stored.name == "Thermo Fisher"


async def test_create_purchase_order_with_lines(service, repo):
    supplier = await service.create_supplier(
        name="Sigma-Aldrich",
        description="Chemical supplier",
    )

    lines = [
        {"part_id": None, "quantity": 2, "price": Decimal("45.99"), "notes": "Urgent"},
        {"part_id": None, "quantity": 1, "price": Decimal("120.00"), "notes": ""},
    ]
    # We use None for part_id since we don't have real parts in this test;
    # the service should still create the PO and lines.
    po = await service.create_purchase_order(
        supplier_id=supplier.id,
        reference="PO-2024-001",
        order_date=datetime(2024, 6, 15, tzinfo=timezone.utc),
        status="pending",
        notes="First order",
        lines=lines,
    )

    assert po.reference == "PO-2024-001"
    assert po.supplier_id == supplier.id
    assert po.status == "pending"

    stored_lines = await repo.get_po_lines(po.id)
    assert len(stored_lines) == 2
    assert stored_lines[0].quantity == 2
    assert stored_lines[0].price == Decimal("45.99")
    assert stored_lines[1].quantity == 1
    assert stored_lines[1].price == Decimal("120.00")


async def test_duplicate_po_reference_raises_error(service, repo):
    supplier = await service.create_supplier(name="VWR")

    await service.create_purchase_order(
        supplier_id=supplier.id,
        reference="PO-DUP-001",
        order_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        status="pending",
        notes="",
        lines=[],
    )

    with pytest.raises(DuplicatePOError) as exc_info:
        await service.create_purchase_order(
            supplier_id=supplier.id,
            reference="PO-DUP-001",
            order_date=datetime(2024, 2, 1, tzinfo=timezone.utc),
            status="pending",
            notes="",
            lines=[],
        )

    assert exc_info.value.reference == "PO-DUP-001"


async def test_create_purchase_order_fails_for_nonexistent_supplier(service):
    from uuid import uuid4

    with pytest.raises(SupplierNotFoundError):
        await service.create_purchase_order(
            supplier_id=uuid4(),
            reference="PO-ORPHAN-001",
            order_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            status="pending",
            notes="",
            lines=[],
        )


async def test_get_price_history_returns_po_lines_for_part(service, repo):
    from uuid import uuid4

    supplier = await service.create_supplier(name="Fisher Scientific")

    part_id = uuid4()

    # Create two POs at different dates with lines for the same part
    po1 = await service.create_purchase_order(
        supplier_id=supplier.id,
        reference="PO-HIST-001",
        order_date=datetime(2024, 1, 15, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id, "quantity": 5, "price": Decimal("10.00"), "notes": ""},
        ],
    )

    po2 = await service.create_purchase_order(
        supplier_id=supplier.id,
        reference="PO-HIST-002",
        order_date=datetime(2024, 6, 15, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id, "quantity": 3, "price": Decimal("12.50"), "notes": ""},
        ],
    )

    history = await service.get_price_history(part_id)

    assert len(history) == 2
    # Should be sorted by order date (earliest first)
    assert history[0].price == Decimal("10.00")
    assert history[1].price == Decimal("12.50")


async def test_get_spending_summary_aggregates_by_supplier(service, repo):
    supplier1 = await service.create_supplier(name="Thermo Fisher")
    supplier2 = await service.create_supplier(name="Sigma-Aldrich")

    from uuid import uuid4

    part_id_a = uuid4()
    part_id_b = uuid4()

    # Thermo Fisher: 2 orders
    await service.create_purchase_order(
        supplier_id=supplier1.id,
        reference="PO-SPEND-001",
        order_date=datetime(2024, 3, 1, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id_a, "quantity": 2, "price": Decimal("50.00"), "notes": ""},
            {"part_id": part_id_b, "quantity": 1, "price": Decimal("30.00"), "notes": ""},
        ],
    )
    await service.create_purchase_order(
        supplier_id=supplier1.id,
        reference="PO-SPEND-002",
        order_date=datetime(2024, 4, 1, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id_a, "quantity": 3, "price": Decimal("55.00"), "notes": ""},
        ],
    )

    # Sigma-Aldrich: 1 order
    await service.create_purchase_order(
        supplier_id=supplier2.id,
        reference="PO-SPEND-003",
        order_date=datetime(2024, 3, 15, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id_b, "quantity": 4, "price": Decimal("25.00"), "notes": ""},
        ],
    )

    summary = await service.get_spending_summary()

    # Thermo Fisher: (2*50) + (1*30) + (3*55) = 100 + 30 + 165 = 295
    # Sigma-Aldrich: (4*25) = 100
    assert summary["total_spend"] == Decimal("395.00")
    assert len(summary["by_supplier"]) == 2

    thermo = next(s for s in summary["by_supplier"] if s["supplier_name"] == "Thermo Fisher")
    sigma = next(s for s in summary["by_supplier"] if s["supplier_name"] == "Sigma-Aldrich")

    assert thermo["total"] == Decimal("295.00")
    assert sigma["total"] == Decimal("100.00")


# ---------------------------------------------------------------------------
# F-15-01 — created_by / updated_by audit-field population
# ---------------------------------------------------------------------------


@pytest.fixture
def budget_repo():
    return InMemoryBudgetRepository()


@pytest.fixture
def budget_service(budget_repo):
    return BudgetService(budget_repo)


@pytest.fixture
def purchasing_with_budget(repo, budget_repo):
    return PurchasingService(repo, budget_repo=budget_repo)


async def test_create_supplier_populates_audit_fields(service):
    supplier = await service.create_supplier(
        name="Thermo Fisher",
        created_by="user-1",
        updated_by="user-1",
    )

    assert supplier.created_by == "user-1"
    assert supplier.updated_by == "user-1"


async def test_create_supplier_defaults_updated_by_to_created_by(service):
    supplier = await service.create_supplier(
        name="Sigma-Aldrich",
        created_by="user-2",
    )

    assert supplier.created_by == "user-2"
    assert supplier.updated_by == "user-2"


async def test_create_purchase_order_populates_audit_fields(service):
    supplier = await service.create_supplier(name="VWR", created_by="user-1")

    po = await service.create_purchase_order(
        supplier_id=supplier.id,
        reference="PO-AUDIT-001",
        order_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        status="pending",
        notes="",
        lines=[
            {"part_id": None, "quantity": 1, "price": Decimal("10.00"), "notes": ""},
        ],
        created_by="user-3",
        updated_by="user-3",
    )

    assert po.created_by == "user-3"
    assert po.updated_by == "user-3"


async def test_create_purchase_order_propagates_audit_to_lines(service, repo):
    supplier = await service.create_supplier(name="Bio-Rad", created_by="user-1")

    po = await service.create_purchase_order(
        supplier_id=supplier.id,
        reference="PO-AUDIT-002",
        order_date=datetime(2024, 2, 1, tzinfo=timezone.utc),
        status="pending",
        notes="",
        lines=[
            {"part_id": None, "quantity": 1, "price": Decimal("10.00"), "notes": ""},
        ],
        created_by="user-3",
    )

    lines = await repo.get_po_lines(po.id)
    assert len(lines) == 1
    assert lines[0].created_by == "user-3"
    assert lines[0].updated_by == "user-3"


async def test_import_csv_uses_system_as_actor(service, repo):
    csv_content = (
        "reference,supplier,order_date,status,notes\n"
        "PO-IMPORT-001,NewSupplier,2024-01-15,pending,bulk import\n"
    )

    result = await service.import_csv(csv_content)
    assert result == {"imported": 1, "skipped": 0}

    po = await repo.get_purchase_order_by_reference("PO-IMPORT-001")
    assert po is not None
    assert po.created_by == "system"
    assert po.updated_by == "system"

    supplier = await repo.get_supplier_by_name("NewSupplier")
    assert supplier is not None
    assert supplier.created_by == "system"
    assert supplier.updated_by == "system"


async def test_create_funding_source_populates_audit_fields(purchasing_with_budget):
    source = await purchasing_with_budget.create_funding_source(
        name="R01 CA12345",
        total_amount=100000.0,
        created_by="user-4",
        updated_by="user-4",
    )

    assert source.created_by == "user-4"
    assert source.updated_by == "user-4"


async def test_create_allocation_populates_audit_fields(purchasing_with_budget):
    from uuid import uuid4

    allocation = await purchasing_with_budget.create_allocation(
        funding_source_id=uuid4(),
        category="reagents",
        amount=5000.0,
        period="FY2026",
        created_by="user-5",
        updated_by="user-5",
    )

    assert allocation.created_by == "user-5"
    assert allocation.updated_by == "user-5"


async def test_budget_service_create_funding_source_populates_audit_fields(budget_service):
    source = await budget_service.create_funding_source(
        name="Departmental Funds",
        total_amount=25000.0,
        created_by="user-6",
        updated_by="user-6",
    )

    assert source.created_by == "user-6"
    assert source.updated_by == "user-6"


async def test_budget_service_create_funding_source_defaults_updated_by(budget_service):
    source = await budget_service.create_funding_source(
        name="Bridge Fund",
        total_amount=10000.0,
        created_by="user-7",
    )

    assert source.created_by == "user-7"
    assert source.updated_by == "user-7"


async def test_budget_service_update_funding_source_writes_updated_by(budget_service):
    source = await budget_service.create_funding_source(
        name="Original",
        total_amount=10000.0,
        created_by="user-7",
    )

    updated = await budget_service.update_funding_source(
        source_id=source.id,
        name="Renamed",
        updated_by="user-8",
    )

    assert updated.created_by == "user-7"
    assert updated.updated_by == "user-8"


async def test_budget_service_create_allocation_populates_audit_fields(budget_service):
    from uuid import uuid4

    allocation = await budget_service.create_allocation(
        funding_source_id=uuid4(),
        category="consumables",
        amount=2500.0,
        period="Q1-2026",
        created_by="user-9",
        updated_by="user-9",
    )

    assert allocation.created_by == "user-9"
    assert allocation.updated_by == "user-9"


# ---------------------------------------------------------------------------
# F-08-04 — batch spending summary
# ---------------------------------------------------------------------------


async def test_get_spending_aggregates_by_supplier_sums_correctly(service, repo):
    """get_spending_aggregates returns correct per-supplier totals in one call."""
    supplier1 = await service.create_supplier(name="Thermo Fisher")
    supplier2 = await service.create_supplier(name="Sigma-Aldrich")
    from uuid import uuid4

    part_id = uuid4()

    await service.create_purchase_order(
        supplier_id=supplier1.id,
        reference="PO-AGG-001",
        order_date=datetime(2024, 3, 1, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id, "quantity": 2, "price": Decimal("50.00"), "notes": ""},
        ],
    )
    await service.create_purchase_order(
        supplier_id=supplier2.id,
        reference="PO-AGG-002",
        order_date=datetime(2024, 3, 15, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id, "quantity": 4, "price": Decimal("25.00"), "notes": ""},
        ],
    )

    rows = await repo.get_spending_aggregates(group_by="supplier")

    assert len(rows) == 2
    thermo = next(r for r in rows if r["key"] == "Thermo Fisher")
    sigma = next(r for r in rows if r["key"] == "Sigma-Aldrich")
    assert thermo["total"] == Decimal("100.00")   # 2 * 50
    assert sigma["total"] == Decimal("100.00")    # 4 * 25


async def test_get_spending_summary_uses_batch_aggregates(service, repo):
    """get_spending_summary calls get_spending_aggregates once (not per-supplier loops)."""
    supplier = await service.create_supplier(name="VWR International")
    from uuid import uuid4

    part_id = uuid4()

    await service.create_purchase_order(
        supplier_id=supplier.id,
        reference="PO-BATCH-SPEND-001",
        order_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id, "quantity": 3, "price": Decimal("20.00"), "notes": ""},
        ],
    )

    calls: list[dict] = []
    original = repo.get_spending_aggregates

    async def tracking_aggregate(**kwargs):
        calls.append(kwargs)
        return await original(**kwargs)

    repo.get_spending_aggregates = tracking_aggregate

    summary = await service.get_spending_summary()

    # One batch call, not a per-supplier loop
    assert len(calls) == 1
    assert summary["total_spend"] == Decimal("60.00")   # 3 * 20
    assert len(summary["by_supplier"]) == 1
    assert summary["by_supplier"][0]["supplier_name"] == "VWR International"


async def test_get_spending_summary_consistent_with_original(service, repo):
    """The refactored path produces identical totals to the manual sum that tests verify."""
    supplier1 = await service.create_supplier(name="Thermo Fisher")
    supplier2 = await service.create_supplier(name="Sigma-Aldrich")
    from uuid import uuid4

    part_id_a = uuid4()
    part_id_b = uuid4()

    await service.create_purchase_order(
        supplier_id=supplier1.id,
        reference="PO-CONS-001",
        order_date=datetime(2024, 3, 1, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id_a, "quantity": 2, "price": Decimal("50.00"), "notes": ""},
            {"part_id": part_id_b, "quantity": 1, "price": Decimal("30.00"), "notes": ""},
        ],
    )
    await service.create_purchase_order(
        supplier_id=supplier1.id,
        reference="PO-CONS-002",
        order_date=datetime(2024, 4, 1, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id_a, "quantity": 3, "price": Decimal("55.00"), "notes": ""},
        ],
    )
    await service.create_purchase_order(
        supplier_id=supplier2.id,
        reference="PO-CONS-003",
        order_date=datetime(2024, 3, 15, tzinfo=timezone.utc),
        status="complete",
        notes="",
        lines=[
            {"part_id": part_id_b, "quantity": 4, "price": Decimal("25.00"), "notes": ""},
        ],
    )

    summary = await service.get_spending_summary()

    # Thermo Fisher: (2*50) + (1*30) + (3*55) = 100 + 30 + 165 = 295
    # Sigma-Aldrich: (4*25) = 100
    assert summary["total_spend"] == Decimal("395.00")
    assert len(summary["by_supplier"]) == 2

    thermo = next(s for s in summary["by_supplier"] if s["supplier_name"] == "Thermo Fisher")
    sigma = next(s for s in summary["by_supplier"] if s["supplier_name"] == "Sigma-Aldrich")
    assert thermo["total"] == Decimal("295.00")
    assert sigma["total"] == Decimal("100.00")


# ---------------------------------------------------------------------------
# B2 — PO list total/line_count, line part enrichment, item-name search
# ---------------------------------------------------------------------------


async def _seed_part(repo, name: str, ipn: str):
    from src.domain.inventory.entities import Part

    part = Part(name=name, ipn=ipn)
    repo.parts[part.id] = part
    return part


async def test_get_po_aggregates_totals_and_line_count(service, repo):
    supplier = await service.create_supplier(name="Thermo Fisher")
    po = await service.create_purchase_order(
        supplier_id=supplier.id,
        reference="PO-AGG-001",
        order_date=datetime(2024, 6, 15, tzinfo=timezone.utc),
        status="pending",
        notes="",
        lines=[
            {"part_id": None, "quantity": 2, "price": Decimal("50.00"), "notes": ""},
            {"part_id": None, "quantity": 3, "price": Decimal("10.00"), "notes": ""},
        ],
    )

    aggregates = await repo.get_po_aggregates([po.id])
    assert aggregates[po.id]["total"] == Decimal("130.00")  # 2*50 + 3*10
    assert aggregates[po.id]["line_count"] == 2


async def test_get_po_aggregates_missing_po_absent(service, repo):
    from uuid import uuid4

    aggregates = await repo.get_po_aggregates([uuid4()])
    assert aggregates == {} or all(v["line_count"] == 0 for v in aggregates.values())


async def test_get_part_info_for_lines(service, repo):
    part = await _seed_part(repo, "PEI", "CHM-0001")
    info = await repo.get_part_info_for_lines([part.id])
    assert info[part.id]["name"] == "PEI"
    assert info[part.id]["ipn"] == "CHM-0001"


async def test_list_purchase_orders_search_by_reference(service, repo):
    supplier = await service.create_supplier(name="VWR")
    await service.create_purchase_order(
        supplier_id=supplier.id, reference="PO-FIND-ME",
        order_date=None, status="pending", notes="", lines=[],
    )
    await service.create_purchase_order(
        supplier_id=supplier.id, reference="PO-OTHER",
        order_date=None, status="pending", notes="", lines=[],
    )

    orders, _ = await repo.list_purchase_orders(search="find")
    refs = {o.reference for o in orders}
    assert "PO-FIND-ME" in refs
    assert "PO-OTHER" not in refs


async def test_list_purchase_orders_search_by_notes(service, repo):
    supplier = await service.create_supplier(name="VWR")
    await service.create_purchase_order(
        supplier_id=supplier.id, reference="PO-N1",
        order_date=None, status="pending", notes="contains widget", lines=[],
    )
    await service.create_purchase_order(
        supplier_id=supplier.id, reference="PO-N2",
        order_date=None, status="pending", notes="nothing", lines=[],
    )

    orders, _ = await repo.list_purchase_orders(search="widget")
    refs = {o.reference for o in orders}
    assert refs == {"PO-N1"}


async def test_list_purchase_orders_search_by_part_name(service, repo):
    part = await _seed_part(repo, "Special Reagent", "CHM-9999")
    supplier = await service.create_supplier(name="VWR")
    po = await service.create_purchase_order(
        supplier_id=supplier.id, reference="PO-WITH-PART",
        order_date=None, status="pending", notes="", lines=[],
    )
    # attach a line referencing the seeded part
    from src.domain.purchasing.entities import POLine

    await repo.create_po_line(
        POLine(purchase_order_id=po.id, part_id=part.id, quantity=1, price=Decimal("1"))
    )
    await service.create_purchase_order(
        supplier_id=supplier.id, reference="PO-NO-PART",
        order_date=None, status="pending", notes="", lines=[],
    )

    orders, _ = await repo.list_purchase_orders(search="special")
    refs = {o.reference for o in orders}
    assert "PO-WITH-PART" in refs
    assert "PO-NO-PART" not in refs


async def test_list_purchase_orders_search_by_part_ipn(service, repo):
    part = await _seed_part(repo, "Reagent X", "CHM-7777")
    supplier = await service.create_supplier(name="VWR")
    po = await service.create_purchase_order(
        supplier_id=supplier.id, reference="PO-IPN",
        order_date=None, status="pending", notes="", lines=[],
    )
    from src.domain.purchasing.entities import POLine

    await repo.create_po_line(
        POLine(purchase_order_id=po.id, part_id=part.id, quantity=1, price=Decimal("1"))
    )

    orders, _ = await repo.list_purchase_orders(search="CHM-7777")
    assert {o.reference for o in orders} == {"PO-IPN"}
