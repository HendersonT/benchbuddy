from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from src.domain.common.events import DomainEvent, EventBus
from src.domain.operations.entities import (
    Chore,
    ChoreCompletion,
    Equipment,
    MaintenanceLog,
)
from src.domain.operations.errors import ChoreNotFoundError, EquipmentNotFoundError
from src.domain.operations.ports import ChoreRepository, EquipmentRepository


@dataclass
class ChoreCompleted(DomainEvent):
    chore_id: UUID = None
    chore_name: str = ""
    completed_by: str = ""


class OperationsService:
    def __init__(
        self,
        chore_repo: ChoreRepository,
        equipment_repo: EquipmentRepository,
        event_bus: EventBus,
    ):
        self._chore_repo = chore_repo
        self._equipment_repo = equipment_repo
        self._event_bus = event_bus

    # ------------------------------------------------------------------
    # Chore operations
    # ------------------------------------------------------------------

    async def create_chore(
        self,
        name: str,
        category: str,
        frequency: str,
        rotation: list[str],
        description: str = "",
        custom_interval_days: int | None = None,
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> Chore:
        chore = Chore(
            name=name,
            description=description,
            category=category,
            frequency=frequency,
            custom_interval_days=custom_interval_days,
            rotation=rotation,
            current_assignee_index=0,
            is_active=True,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._chore_repo.create(chore)

    async def complete_chore(
        self,
        chore_id: UUID,
        person: str,
        notes: str = "",
        updated_by: str | None = None,
    ) -> Chore:
        chore = await self._chore_repo.get(chore_id)
        if chore is None:
            raise ChoreNotFoundError(chore_id)

        now = datetime.now(timezone.utc)

        completion = ChoreCompletion(
            chore_id=chore_id,
            completed_by=person,
            completed_at=now,
            notes=notes,
        )
        await self._chore_repo.add_completion(completion)

        chore.last_completed_at = now
        chore.last_completed_by = person

        # Advance rotation
        if chore.rotation:
            chore.current_assignee_index = (
                (chore.current_assignee_index + 1) % len(chore.rotation)
            )

        chore.updated_at = now
        if updated_by is not None:
            chore.updated_by = updated_by
        await self._chore_repo.update(chore)

        await self._event_bus.publish(
            ChoreCompleted(
                chore_id=chore.id,
                chore_name=chore.name,
                completed_by=person,
            )
        )

        return chore

    async def get_chore_dashboard(self) -> dict:
        due = await self._chore_repo.get_due_chores()
        all_active = await self._chore_repo.list(is_active=True)
        not_due = [c for c in all_active if c not in due]
        return {
            "due": due,
            "upcoming": not_due,
        }

    async def get_due_chores(self) -> list[Chore]:
        return await self._chore_repo.get_due_chores()

    async def get_chore(self, chore_id: UUID) -> Chore | None:
        return await self._chore_repo.get(chore_id)

    async def list_chores(
        self,
        category: str | None = None,
        is_active: bool = True,
        limit: int = 50,
    ) -> list[Chore]:
        return await self._chore_repo.list(
            category=category, is_active=is_active, limit=limit,
        )

    async def update_chore(self, chore: Chore) -> Chore:
        return await self._chore_repo.update(chore)

    async def get_completions(
        self, chore_id: UUID, limit: int = 20,
    ) -> list[ChoreCompletion]:
        return await self._chore_repo.get_completions(chore_id, limit=limit)

    # ------------------------------------------------------------------
    # Equipment operations
    # ------------------------------------------------------------------

    async def create_equipment(
        self,
        name: str,
        model: str,
        manufacturer: str,
        serial_number: str | None = None,
        location_id: UUID | None = None,
        notes: str = "",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> Equipment:
        equipment = Equipment(
            name=name,
            model=model,
            manufacturer=manufacturer,
            serial_number=serial_number,
            location_id=location_id,
            status="operational",
            notes=notes,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._equipment_repo.create(equipment)

    async def log_maintenance(
        self,
        equipment_id: UUID,
        maintenance_type: str,
        description: str,
        performed_by: str,
        next_due: datetime | None = None,
        cost: float | None = None,
        notes: str = "",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> MaintenanceLog:
        equipment = await self._equipment_repo.get(equipment_id)
        if equipment is None:
            raise EquipmentNotFoundError(equipment_id)

        log = MaintenanceLog(
            equipment_id=equipment_id,
            maintenance_type=maintenance_type,
            description=description,
            performed_by=performed_by,
            performed_at=datetime.now(timezone.utc),
            next_due=next_due,
            cost=cost,
            notes=notes,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._equipment_repo.add_maintenance_log(log)

    async def get_equipment_alerts(self, within_days: int = 30) -> list[Equipment]:
        return await self._equipment_repo.get_expiring_certifications(within_days)

    async def get_equipment(self, equipment_id: UUID) -> Equipment | None:
        return await self._equipment_repo.get(equipment_id)

    async def list_equipment(
        self,
        status: str | None = None,
        location_id: UUID | None = None,
        search: str | None = None,
        include_archived: bool = False,
        limit: int = 50,
    ) -> list[Equipment]:
        return await self._equipment_repo.list(
            status=status, location_id=location_id, search=search,
            include_archived=include_archived, limit=limit,
        )

    async def update_equipment(self, equipment: Equipment) -> Equipment:
        return await self._equipment_repo.update(equipment)

    async def get_maintenance_logs(
        self, equipment_id: UUID, limit: int = 20,
    ) -> list[MaintenanceLog]:
        return await self._equipment_repo.get_maintenance_logs(equipment_id, limit=limit)
