from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    categories,
    locations,
    parts,
    stock_items,
    stock_transactions,
)
from src.domain.inventory.entities import (
    Category,
    Location,
    Part,
    StockItem,
    StockTransaction,
)
from src.domain.inventory.ports import InventoryRepository, LocationRepository


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _encode_cursor(row_id: UUID) -> str:
    return base64.b64encode(json.dumps({"id": str(row_id)}).encode()).decode()


def _decode_cursor(cursor: str) -> str:
    return json.loads(base64.b64decode(cursor))["id"]


# ---------------------------------------------------------------------------
# PostgresInventoryRepository
# ---------------------------------------------------------------------------


class PostgresInventoryRepository(InventoryRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    # -- row → entity helpers ------------------------------------------------

    @staticmethod
    def _row_to_part(row) -> Part:
        return Part(
            id=row.id,
            ipn=row.ipn,
            name=row.name,
            description=row.description or "",
            category_id=row.category_id,
            units=row.units or "each",
            cas_number=row.cas_number,
            reorder_threshold=(
                Decimal(str(row.reorder_threshold))
                if row.reorder_threshold is not None
                else Decimal("0")
            ),
            notes=row.notes or "",
            is_archived=row.is_archived,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_stock_item(row) -> StockItem:
        return StockItem(
            id=row.id,
            part_id=row.part_id,
            quantity=(
                Decimal(str(row.quantity)) if row.quantity is not None else Decimal("0")
            ),
            lot_number=row.lot_number,
            expiry_date=row.expiry_date,
            location_id=row.location_id,
            status=row.status or "in_stock",
            notes=row.notes or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_transaction(row) -> StockTransaction:
        return StockTransaction(
            id=row.id,
            stock_item_id=row.stock_item_id,
            transaction_type=row.transaction_type,
            quantity=(
                Decimal(str(row.quantity)) if row.quantity is not None else Decimal("0")
            ),
            reason=row.reason or "",
            experiment_id=row.experiment_id,
            performed_by=row.performed_by or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_category(row) -> Category:
        return Category(
            id=row.id,
            name=row.name,
            parent_id=row.parent_id,
            description=row.description or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    # -- Part methods --------------------------------------------------------

    async def get_part(self, part_id: UUID) -> Part | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(parts).where(parts.c.id == part_id)
            )
            row = result.first()
            return self._row_to_part(row) if row else None

    async def get_part_by_ipn(self, ipn: str) -> Part | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(parts).where(parts.c.ipn == ipn)
            )
            row = result.first()
            return self._row_to_part(row) if row else None

    async def list_parts(
        self,
        category_id: UUID | None = None,
        search: str | None = None,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Part], str | None]:
        query = sa.select(parts)

        if not include_archived:
            query = query.where(parts.c.is_archived == False)  # noqa: E712
        if category_id is not None:
            query = query.where(parts.c.category_id == category_id)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                sa.or_(
                    parts.c.name.ilike(pattern),
                    parts.c.ipn.ilike(pattern),
                    parts.c.description.ilike(pattern),
                )
            )
        if cursor:
            cursor_id = _decode_cursor(cursor)
            query = query.where(parts.c.id > cursor_id)

        query = query.order_by(parts.c.id).limit(limit + 1)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        items = [self._row_to_part(r) for r in rows[: limit]]
        next_cursor = None
        if len(rows) > limit:
            next_cursor = _encode_cursor(items[-1].id)
        return items, next_cursor

    async def create_part(self, part: Part) -> Part:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(parts).values(
                    id=part.id,
                    ipn=part.ipn,
                    name=part.name,
                    description=part.description,
                    category_id=part.category_id,
                    units=part.units,
                    cas_number=part.cas_number,
                    reorder_threshold=part.reorder_threshold,
                    notes=part.notes,
                    is_archived=part.is_archived,
                    created_at=now,
                    updated_at=now,
                    created_by=part.created_by,
                    updated_by=part.updated_by,
                )
            )
        part.created_at = now
        part.updated_at = now
        return part

    async def update_part(self, part: Part) -> Part:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(parts)
                .where(parts.c.id == part.id)
                .values(
                    ipn=part.ipn,
                    name=part.name,
                    description=part.description,
                    category_id=part.category_id,
                    units=part.units,
                    cas_number=part.cas_number,
                    reorder_threshold=part.reorder_threshold,
                    notes=part.notes,
                    is_archived=part.is_archived,
                    updated_at=now,
                    updated_by=part.updated_by,
                )
            )
        part.updated_at = now
        return part

    # -- StockItem methods ---------------------------------------------------

    async def get_stock_items(self, part_id: UUID) -> list[StockItem]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(stock_items).where(stock_items.c.part_id == part_id)
            )
            return [self._row_to_stock_item(r) for r in result.fetchall()]

    async def get_stock_item(self, stock_id: UUID) -> StockItem | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(stock_items).where(stock_items.c.id == stock_id)
            )
            row = result.first()
            return self._row_to_stock_item(row) if row else None

    async def create_stock_item(self, item: StockItem) -> StockItem:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(stock_items).values(
                    id=item.id,
                    part_id=item.part_id,
                    quantity=item.quantity,
                    lot_number=item.lot_number,
                    expiry_date=item.expiry_date,
                    location_id=item.location_id,
                    status=item.status,
                    notes=item.notes,
                    created_at=now,
                    updated_at=now,
                    created_by=item.created_by,
                    updated_by=item.updated_by,
                )
            )
        item.created_at = now
        item.updated_at = now
        return item

    async def update_stock_item(self, item: StockItem) -> StockItem:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(stock_items)
                .where(stock_items.c.id == item.id)
                .values(
                    quantity=item.quantity,
                    lot_number=item.lot_number,
                    expiry_date=item.expiry_date,
                    location_id=item.location_id,
                    status=item.status,
                    notes=item.notes,
                    updated_at=now,
                    updated_by=item.updated_by,
                )
            )
        item.updated_at = now
        return item

    async def update_stock_item_with_transaction(
        self,
        item: StockItem,
        txn: StockTransaction,
    ) -> tuple[StockItem, StockTransaction]:
        """Atomic: update stock_item and insert the ledger transaction in one
        DB transaction.  Both succeed or both roll back."""
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(stock_items)
                .where(stock_items.c.id == item.id)
                .values(
                    quantity=item.quantity,
                    lot_number=item.lot_number,
                    expiry_date=item.expiry_date,
                    location_id=item.location_id,
                    status=item.status,
                    notes=item.notes,
                    updated_at=now,
                    updated_by=item.updated_by,
                )
            )
            await conn.execute(
                sa.insert(stock_transactions).values(
                    id=txn.id,
                    stock_item_id=txn.stock_item_id,
                    transaction_type=txn.transaction_type,
                    quantity=txn.quantity,
                    reason=txn.reason,
                    experiment_id=txn.experiment_id,
                    performed_by=txn.performed_by,
                    created_at=now,
                    updated_at=now,
                    created_by=txn.created_by,
                    updated_by=txn.updated_by,
                )
            )
        item.updated_at = now
        txn.created_at = now
        txn.updated_at = now
        return item, txn

    # -- StockTransaction methods --------------------------------------------

    async def add_transaction(self, txn: StockTransaction) -> StockTransaction:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(stock_transactions).values(
                    id=txn.id,
                    stock_item_id=txn.stock_item_id,
                    transaction_type=txn.transaction_type,
                    quantity=txn.quantity,
                    reason=txn.reason,
                    experiment_id=txn.experiment_id,
                    performed_by=txn.performed_by,
                    created_at=now,
                    updated_at=now,
                    created_by=txn.created_by,
                    updated_by=txn.updated_by,
                )
            )
        txn.created_at = now
        txn.updated_at = now
        return txn

    async def get_transactions(
        self,
        stock_item_id: UUID | None = None,
        part_id: UUID | None = None,
        limit: int = 50,
    ) -> list[StockTransaction]:
        query = sa.select(stock_transactions)

        if stock_item_id is not None:
            query = query.where(
                stock_transactions.c.stock_item_id == stock_item_id
            )
        elif part_id is not None:
            # Sub-select: get stock_item IDs for the given part
            sub = sa.select(stock_items.c.id).where(
                stock_items.c.part_id == part_id
            )
            query = query.where(stock_transactions.c.stock_item_id.in_(sub))

        query = query.order_by(stock_transactions.c.created_at.desc()).limit(limit)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_transaction(r) for r in result.fetchall()]

    # -- Aggregate queries ---------------------------------------------------

    async def get_current_stock(self, part_id: UUID) -> Decimal:
        query = sa.select(
            sa.func.coalesce(sa.func.sum(stock_items.c.quantity), 0)
        ).where(stock_items.c.part_id == part_id)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return Decimal(str(result.scalar() or 0))

    async def search_parts(self, query: str, limit: int = 20) -> list[Part]:
        pattern = f"%{query}%"
        stmt = (
            sa.select(parts)
            .where(
                parts.c.is_archived == False,  # noqa: E712
                sa.or_(
                    parts.c.name.ilike(pattern),
                    parts.c.description.ilike(pattern),
                    parts.c.ipn.ilike(pattern),
                ),
            )
            .limit(limit)
        )
        async with self._engine.connect() as conn:
            result = await conn.execute(stmt)
            return [self._row_to_part(r) for r in result.fetchall()]

    # -- Category methods ----------------------------------------------------

    async def get_category(self, category_id: UUID) -> Category | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(categories).where(categories.c.id == category_id)
            )
            row = result.first()
            return self._row_to_category(row) if row else None

    async def list_categories(
        self, parent_id: UUID | None = None, include_all: bool = False,
    ) -> list[Category]:
        query = sa.select(categories)
        if not include_all:
            if parent_id is not None:
                query = query.where(categories.c.parent_id == parent_id)
            else:
                query = query.where(categories.c.parent_id.is_(None))
        query = query.order_by(categories.c.name)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_category(r) for r in result.fetchall()]

    async def create_category(self, category: Category) -> Category:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(categories).values(
                    id=category.id,
                    name=category.name,
                    parent_id=category.parent_id,
                    description=category.description,
                    created_at=now,
                    updated_at=now,
                    created_by=category.created_by,
                    updated_by=category.updated_by,
                )
            )
        category.created_at = now
        category.updated_at = now
        return category

    async def update_category(self, category: Category) -> Category:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(categories)
                .where(categories.c.id == category.id)
                .values(
                    name=category.name,
                    description=category.description,
                    parent_id=category.parent_id,
                    updated_at=now,
                    updated_by=category.updated_by,
                )
            )
        category.updated_at = now
        return category

    async def delete_category(self, category_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(categories).where(categories.c.id == category_id)
            )

    async def get_part_count_by_category(self, category_id: UUID) -> int:
        query = (
            sa.select(sa.func.count())
            .select_from(parts)
            .where(
                parts.c.category_id == category_id,
                parts.c.is_archived == False,  # noqa: E712
            )
        )
        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return int(result.scalar())

    async def reassign_parts_category(
        self, source_id: UUID, target_id: UUID
    ) -> int:
        now = _utcnow()
        async with self._engine.begin() as conn:
            result = await conn.execute(
                sa.update(parts)
                .where(parts.c.category_id == source_id)
                .values(category_id=target_id, updated_at=now)
            )
            return result.rowcount

    # -- Expiring stock items --------------------------------------------------

    async def get_expiring_stock_items(
        self, within_days: int = 30
    ) -> list[StockItem]:
        from datetime import timedelta

        now = _utcnow()
        cutoff = now + timedelta(days=within_days)
        query = (
            sa.select(stock_items)
            .where(
                stock_items.c.expiry_date.isnot(None),
                stock_items.c.expiry_date <= cutoff,
                stock_items.c.status != "depleted",
            )
            .order_by(stock_items.c.expiry_date)
        )

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_stock_item(r) for r in result.fetchall()]

    # -- Consumption transactions ----------------------------------------------

    async def get_consumption_transactions(
        self, part_id: UUID, since: datetime | None = None
    ) -> list[StockTransaction]:
        # Get stock item IDs for the part
        sub = sa.select(stock_items.c.id).where(
            stock_items.c.part_id == part_id
        )
        query = (
            sa.select(stock_transactions)
            .where(
                stock_transactions.c.stock_item_id.in_(sub),
                stock_transactions.c.transaction_type == "consumed",
            )
        )
        if since is not None:
            query = query.where(stock_transactions.c.created_at >= since)

        query = query.order_by(stock_transactions.c.created_at.desc())

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_transaction(r) for r in result.fetchall()]

    # -- Batch summary queries ------------------------------------------------

    async def get_stock_summary_for_parts(
        self,
        part_ids: list[UUID],
        burn_rate_window_days: int = 90,
    ) -> dict[UUID, dict]:
        """Return current stock and burn rate for all requested parts in two
        GROUP BY queries instead of 2*N individual round-trips."""
        if not part_ids:
            return {}

        # Query 1: current stock per part (sum of stock_items.quantity)
        stock_query = (
            sa.select(
                stock_items.c.part_id,
                sa.func.coalesce(sa.func.sum(stock_items.c.quantity), 0).label("total_qty"),
            )
            .where(stock_items.c.part_id.in_(part_ids))
            .group_by(stock_items.c.part_id)
        )

        # Query 2: consumed quantity per part over the trailing window
        window_start = datetime.now(timezone.utc) - timedelta(days=burn_rate_window_days)

        burn_query = (
            sa.select(
                stock_items.c.part_id,
                sa.func.coalesce(
                    sa.func.sum(sa.func.abs(stock_transactions.c.quantity)), 0
                ).label("consumed"),
            )
            .select_from(
                stock_transactions.join(
                    stock_items,
                    stock_transactions.c.stock_item_id == stock_items.c.id,
                )
            )
            .where(
                stock_items.c.part_id.in_(part_ids),
                stock_transactions.c.transaction_type == "consumed",
                stock_transactions.c.created_at >= window_start,
            )
            .group_by(stock_items.c.part_id)
        )

        async with self._engine.connect() as conn:
            stock_result = await conn.execute(stock_query)
            burn_result = await conn.execute(burn_query)

        current_stock: dict[UUID, Decimal] = {}
        for row in stock_result.fetchall():
            current_stock[row._mapping["part_id"]] = Decimal(
                str(row._mapping["total_qty"])
            )

        # consumed feeds the float burn-rate division — keep it float here.
        consumed: dict[UUID, float] = {}
        for row in burn_result.fetchall():
            consumed[row._mapping["part_id"]] = float(row._mapping["consumed"])

        result: dict[UUID, dict] = {}
        for part_id in part_ids:
            stock = current_stock.get(part_id, Decimal("0"))
            total_consumed = consumed.get(part_id, 0.0)
            burn_rate = total_consumed / burn_rate_window_days if burn_rate_window_days > 0 else 0.0
            projected_stockout = None
            if burn_rate > 0 and stock > 0:
                projected_stockout = datetime.now(timezone.utc) + timedelta(
                    days=float(stock) / burn_rate
                )
            result[part_id] = {
                "current_stock": stock,
                "burn_rate_per_day": burn_rate,
                "projected_stockout_date": projected_stockout,
            }
        return result


# ---------------------------------------------------------------------------
# PostgresLocationRepository
# ---------------------------------------------------------------------------


class PostgresLocationRepository(LocationRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_location(row) -> Location:
        return Location(
            id=row.id,
            name=row.name,
            location_type=row.location_type,
            parent_id=row.parent_id,
            row=row.row,
            col=row.col,
            temperature=row.temperature,
            description=row.description or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_stock_item(row) -> StockItem:
        return StockItem(
            id=row.id,
            part_id=row.part_id,
            quantity=(
                Decimal(str(row.quantity)) if row.quantity is not None else Decimal("0")
            ),
            lot_number=row.lot_number,
            expiry_date=row.expiry_date,
            location_id=row.location_id,
            status=row.status or "in_stock",
            notes=row.notes or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get_location(self, location_id: UUID) -> Location | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(locations).where(locations.c.id == location_id)
            )
            row = result.first()
            return self._row_to_location(row) if row else None

    async def list_locations(
        self, parent_id: UUID | None = None
    ) -> list[Location]:
        query = sa.select(locations)
        if parent_id is not None:
            query = query.where(locations.c.parent_id == parent_id)
        else:
            query = query.where(locations.c.parent_id.is_(None))
        query = query.order_by(locations.c.name)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_location(r) for r in result.fetchall()]

    async def create_location(self, location: Location) -> Location:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(locations).values(
                    id=location.id,
                    name=location.name,
                    location_type=location.location_type,
                    parent_id=location.parent_id,
                    row=location.row,
                    col=location.col,
                    temperature=location.temperature,
                    description=location.description,
                    created_at=now,
                    updated_at=now,
                    created_by=location.created_by,
                    updated_by=location.updated_by,
                )
            )
        location.created_at = now
        location.updated_at = now
        return location

    async def update_location(self, location: Location) -> Location:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(locations)
                .where(locations.c.id == location.id)
                .values(
                    name=location.name,
                    location_type=location.location_type,
                    parent_id=location.parent_id,
                    row=location.row,
                    col=location.col,
                    temperature=location.temperature,
                    description=location.description,
                    updated_at=now,
                    updated_by=location.updated_by,
                )
            )
        location.updated_at = now
        return location

    async def get_location_contents(
        self, location_id: UUID
    ) -> list[StockItem]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(stock_items).where(
                    stock_items.c.location_id == location_id
                )
            )
            return [self._row_to_stock_item(r) for r in result.fetchall()]

    async def get_location_tree(self) -> list[Location]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(locations).order_by(locations.c.name)
            )
            return [self._row_to_location(r) for r in result.fetchall()]

    async def get_grid(self, location_id: UUID) -> list[list[StockItem | None]]:
        # Get the location to determine grid dimensions
        location = await self.get_location(location_id)
        if location is None:
            return []

        # Get all stock items at this location
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(stock_items).where(
                    stock_items.c.location_id == location_id
                )
            )
            items = [self._row_to_stock_item(r) for r in result.fetchall()]

        if not items:
            rows = location.row or 1
            cols = location.col or 1
            return [[None for _ in range(cols)] for _ in range(rows)]

        rows = location.row or 1
        cols = location.col or 1
        grid: list[list[StockItem | None]] = [
            [None for _ in range(cols)] for _ in range(rows)
        ]
        for i, item in enumerate(items):
            r = i // cols
            c = i % cols
            if r < rows:
                grid[r][c] = item
        return grid
