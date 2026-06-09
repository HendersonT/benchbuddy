from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    chore_completions,
    chores,
    equipment,
    maintenance_logs,
)
from src.domain.operations.entities import (
    Chore,
    ChoreCompletion,
    Equipment,
    MaintenanceLog,
)
from src.domain.operations.ports import ChoreRepository, EquipmentRepository

_FREQUENCY_DAYS = {
    "daily": 1,
    "weekly": 7,
    "biweekly": 14,
    "monthly": 30,
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PostgresChoreRepository(ChoreRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_chore(row) -> Chore:
        return Chore(
            id=row.id,
            name=row.name,
            description=row.description or "",
            category=row.category or "",
            frequency=row.frequency or "",
            custom_interval_days=row.custom_interval_days,
            rotation=row.rotation or [],
            current_assignee_index=row.current_assignee_index or 0,
            is_active=row.is_active,
            last_completed_at=row.last_completed_at,
            last_completed_by=row.last_completed_by,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_completion(row) -> ChoreCompletion:
        return ChoreCompletion(
            id=row.id,
            chore_id=row.chore_id,
            completed_by=row.completed_by or "",
            completed_at=row.completed_at,
            notes=row.notes or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get(self, chore_id: UUID) -> Chore | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(chores).where(chores.c.id == chore_id)
            )
            row = result.first()
            return self._row_to_chore(row) if row else None

    async def list(
        self,
        category: str | None = None,
        is_active: bool = True,
        limit: int = 50,
    ) -> list[Chore]:
        query = sa.select(chores).where(chores.c.is_active == is_active)
        if category:
            query = query.where(chores.c.category == category)
        query = query.order_by(chores.c.name).limit(limit)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_chore(r) for r in result.fetchall()]

    async def create(self, chore: Chore) -> Chore:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(chores).values(
                    id=chore.id,
                    name=chore.name,
                    description=chore.description,
                    category=chore.category,
                    frequency=chore.frequency,
                    custom_interval_days=chore.custom_interval_days,
                    rotation=chore.rotation,
                    current_assignee_index=chore.current_assignee_index,
                    is_active=chore.is_active,
                    last_completed_at=chore.last_completed_at,
                    last_completed_by=chore.last_completed_by,
                    created_at=now,
                    updated_at=now,
                    created_by=chore.created_by,
                    updated_by=chore.updated_by,
                )
            )
        chore.created_at = now
        chore.updated_at = now
        return chore

    async def update(self, chore: Chore) -> Chore:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(chores)
                .where(chores.c.id == chore.id)
                .values(
                    name=chore.name,
                    description=chore.description,
                    category=chore.category,
                    frequency=chore.frequency,
                    custom_interval_days=chore.custom_interval_days,
                    rotation=chore.rotation,
                    current_assignee_index=chore.current_assignee_index,
                    is_active=chore.is_active,
                    last_completed_at=chore.last_completed_at,
                    last_completed_by=chore.last_completed_by,
                    updated_at=now,
                    updated_by=chore.updated_by,
                )
            )
        chore.updated_at = now
        return chore

    async def get_completions(
        self, chore_id: UUID, limit: int = 20,
    ) -> list[ChoreCompletion]:
        query = (
            sa.select(chore_completions)
            .where(chore_completions.c.chore_id == chore_id)
            .order_by(chore_completions.c.completed_at.desc())
            .limit(limit)
        )
        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_completion(r) for r in result.fetchall()]

    async def add_completion(self, completion: ChoreCompletion) -> ChoreCompletion:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(chore_completions).values(
                    id=completion.id,
                    chore_id=completion.chore_id,
                    completed_by=completion.completed_by,
                    completed_at=completion.completed_at,
                    notes=completion.notes,
                    created_at=now,
                    updated_at=now,
                    created_by=completion.created_by,
                    updated_by=completion.updated_by,
                )
            )
        completion.created_at = now
        completion.updated_at = now
        return completion

    async def get_due_chores(self) -> list[Chore]:
        now = _utcnow()
        # Fetch all active chores, then filter in Python for due logic
        query = sa.select(chores).where(chores.c.is_active == True)  # noqa: E712
        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            all_chores = [self._row_to_chore(r) for r in result.fetchall()]

        due = []
        for chore in all_chores:
            if chore.last_completed_at is None:
                due.append(chore)
                continue
            interval = _FREQUENCY_DAYS.get(chore.frequency)
            if interval is None and chore.frequency == "custom":
                interval = chore.custom_interval_days
            if interval is None:
                continue
            next_due = chore.last_completed_at + timedelta(days=interval)
            if next_due <= now:
                due.append(chore)
        return due


class PostgresEquipmentRepository(EquipmentRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    @staticmethod
    def _row_to_equipment(row) -> Equipment:
        return Equipment(
            id=row.id,
            name=row.name,
            model=row.model or "",
            serial_number=row.serial_number,
            manufacturer=row.manufacturer or "",
            location_id=row.location_id,
            status=row.status or "operational",
            purchase_date=row.purchase_date,
            warranty_expiry=row.warranty_expiry,
            certification_expiry=row.certification_expiry,
            notes=row.notes or "",
            is_archived=row.is_archived,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_maintenance_log(row) -> MaintenanceLog:
        return MaintenanceLog(
            id=row.id,
            equipment_id=row.equipment_id,
            maintenance_type=row.maintenance_type or "",
            description=row.description or "",
            performed_by=row.performed_by or "",
            performed_at=row.performed_at,
            next_due=row.next_due,
            cost=row.cost,
            notes=row.notes or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    async def get(self, equipment_id: UUID) -> Equipment | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(equipment).where(equipment.c.id == equipment_id)
            )
            row = result.first()
            return self._row_to_equipment(row) if row else None

    async def list(
        self,
        status: str | None = None,
        location_id: UUID | None = None,
        search: str | None = None,
        include_archived: bool = False,
        limit: int = 50,
    ) -> list[Equipment]:
        query = sa.select(equipment)
        if not include_archived:
            query = query.where(equipment.c.is_archived == False)  # noqa: E712
        if status:
            query = query.where(equipment.c.status == status)
        if location_id is not None:
            query = query.where(equipment.c.location_id == location_id)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                sa.or_(
                    equipment.c.name.ilike(pattern),
                    equipment.c.model.ilike(pattern),
                    equipment.c.manufacturer.ilike(pattern),
                )
            )
        query = query.order_by(equipment.c.name).limit(limit)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_equipment(r) for r in result.fetchall()]

    async def create(self, equip: Equipment) -> Equipment:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(equipment).values(
                    id=equip.id,
                    name=equip.name,
                    model=equip.model,
                    serial_number=equip.serial_number,
                    manufacturer=equip.manufacturer,
                    location_id=equip.location_id,
                    status=equip.status,
                    purchase_date=equip.purchase_date,
                    warranty_expiry=equip.warranty_expiry,
                    certification_expiry=equip.certification_expiry,
                    notes=equip.notes,
                    is_archived=equip.is_archived,
                    created_at=now,
                    updated_at=now,
                    created_by=equip.created_by,
                    updated_by=equip.updated_by,
                )
            )
        equip.created_at = now
        equip.updated_at = now
        return equip

    async def update(self, equip: Equipment) -> Equipment:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(equipment)
                .where(equipment.c.id == equip.id)
                .values(
                    name=equip.name,
                    model=equip.model,
                    serial_number=equip.serial_number,
                    manufacturer=equip.manufacturer,
                    location_id=equip.location_id,
                    status=equip.status,
                    purchase_date=equip.purchase_date,
                    warranty_expiry=equip.warranty_expiry,
                    certification_expiry=equip.certification_expiry,
                    notes=equip.notes,
                    is_archived=equip.is_archived,
                    updated_at=now,
                    updated_by=equip.updated_by,
                )
            )
        equip.updated_at = now
        return equip

    async def get_maintenance_logs(
        self, equipment_id: UUID, limit: int = 20,
    ) -> list[MaintenanceLog]:
        query = (
            sa.select(maintenance_logs)
            .where(maintenance_logs.c.equipment_id == equipment_id)
            .order_by(maintenance_logs.c.performed_at.desc())
            .limit(limit)
        )
        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_maintenance_log(r) for r in result.fetchall()]

    async def add_maintenance_log(self, log: MaintenanceLog) -> MaintenanceLog:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(maintenance_logs).values(
                    id=log.id,
                    equipment_id=log.equipment_id,
                    maintenance_type=log.maintenance_type,
                    description=log.description,
                    performed_by=log.performed_by,
                    performed_at=log.performed_at,
                    next_due=log.next_due,
                    cost=log.cost,
                    notes=log.notes,
                    created_at=now,
                    updated_at=now,
                    created_by=log.created_by,
                    updated_by=log.updated_by,
                )
            )
        log.created_at = now
        log.updated_at = now
        return log

    async def get_expiring_certifications(self, within_days: int = 30) -> list[Equipment]:
        now = _utcnow()
        cutoff = now + timedelta(days=within_days)
        query = (
            sa.select(equipment)
            .where(equipment.c.is_archived == False)  # noqa: E712
            .where(equipment.c.certification_expiry.isnot(None))
            .where(equipment.c.certification_expiry <= cutoff)
        )
        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            return [self._row_to_equipment(r) for r in result.fetchall()]
