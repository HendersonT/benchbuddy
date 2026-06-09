from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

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


class InMemoryChoreRepository(ChoreRepository):
    def __init__(self):
        self.chores: dict[UUID, Chore] = {}
        self.completions: list[ChoreCompletion] = []

    async def get(self, chore_id: UUID) -> Chore | None:
        return self.chores.get(chore_id)

    async def list(
        self,
        category: str | None = None,
        is_active: bool = True,
        limit: int = 50,
    ) -> list[Chore]:
        chores = list(self.chores.values())
        chores = [c for c in chores if c.is_active == is_active]
        if category:
            chores = [c for c in chores if c.category == category]
        return chores[:limit]

    async def create(self, chore: Chore) -> Chore:
        self.chores[chore.id] = chore
        return chore

    async def update(self, chore: Chore) -> Chore:
        self.chores[chore.id] = chore
        return chore

    async def get_completions(
        self, chore_id: UUID, limit: int = 20,
    ) -> list[ChoreCompletion]:
        comps = [c for c in self.completions if c.chore_id == chore_id]
        comps.sort(key=lambda c: c.completed_at, reverse=True)
        return comps[:limit]

    async def add_completion(self, completion: ChoreCompletion) -> ChoreCompletion:
        self.completions.append(completion)
        return completion

    async def get_due_chores(self) -> list[Chore]:
        now = datetime.now(timezone.utc)
        due = []
        for chore in self.chores.values():
            if not chore.is_active:
                continue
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


class InMemoryEquipmentRepository(EquipmentRepository):
    def __init__(self):
        self.equipment: dict[UUID, Equipment] = {}
        self.logs: list[MaintenanceLog] = []

    async def get(self, equipment_id: UUID) -> Equipment | None:
        return self.equipment.get(equipment_id)

    async def list(
        self,
        status: str | None = None,
        location_id: UUID | None = None,
        search: str | None = None,
        include_archived: bool = False,
        limit: int = 50,
    ) -> list[Equipment]:
        items = list(self.equipment.values())
        if not include_archived:
            items = [e for e in items if not e.is_archived]
        if status:
            items = [e for e in items if e.status == status]
        if location_id:
            items = [e for e in items if e.location_id == location_id]
        if search:
            q = search.lower()
            items = [
                e for e in items
                if q in e.name.lower() or q in e.model.lower() or q in e.manufacturer.lower()
            ]
        return items[:limit]

    async def create(self, equipment: Equipment) -> Equipment:
        self.equipment[equipment.id] = equipment
        return equipment

    async def update(self, equipment: Equipment) -> Equipment:
        self.equipment[equipment.id] = equipment
        return equipment

    async def get_maintenance_logs(
        self, equipment_id: UUID, limit: int = 20,
    ) -> list[MaintenanceLog]:
        logs = [l for l in self.logs if l.equipment_id == equipment_id]
        logs.sort(key=lambda l: l.performed_at, reverse=True)
        return logs[:limit]

    async def add_maintenance_log(self, log: MaintenanceLog) -> MaintenanceLog:
        self.logs.append(log)
        return log

    async def get_expiring_certifications(self, within_days: int = 30) -> list[Equipment]:
        now = datetime.now(timezone.utc)
        cutoff = now + timedelta(days=within_days)
        return [
            e for e in self.equipment.values()
            if not e.is_archived
            and e.certification_expiry is not None
            and e.certification_expiry <= cutoff
        ]
