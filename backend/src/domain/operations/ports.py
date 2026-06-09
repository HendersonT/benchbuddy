from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from src.domain.operations.entities import (
    Chore,
    ChoreCompletion,
    Equipment,
    MaintenanceLog,
)


class ChoreRepository(ABC):
    @abstractmethod
    async def get(self, chore_id: UUID) -> Chore | None: ...

    @abstractmethod
    async def list(
        self,
        category: str | None = None,
        is_active: bool = True,
        limit: int = 50,
    ) -> list[Chore]: ...

    @abstractmethod
    async def create(self, chore: Chore) -> Chore: ...

    @abstractmethod
    async def update(self, chore: Chore) -> Chore: ...

    @abstractmethod
    async def get_completions(
        self, chore_id: UUID, limit: int = 20,
    ) -> list[ChoreCompletion]: ...

    @abstractmethod
    async def add_completion(self, completion: ChoreCompletion) -> ChoreCompletion: ...

    @abstractmethod
    async def get_due_chores(self) -> list[Chore]: ...


class EquipmentRepository(ABC):
    @abstractmethod
    async def get(self, equipment_id: UUID) -> Equipment | None: ...

    @abstractmethod
    async def list(
        self,
        status: str | None = None,
        location_id: UUID | None = None,
        search: str | None = None,
        include_archived: bool = False,
        limit: int = 50,
    ) -> list[Equipment]: ...

    @abstractmethod
    async def create(self, equipment: Equipment) -> Equipment: ...

    @abstractmethod
    async def update(self, equipment: Equipment) -> Equipment: ...

    @abstractmethod
    async def get_maintenance_logs(
        self, equipment_id: UUID, limit: int = 20,
    ) -> list[MaintenanceLog]: ...

    @abstractmethod
    async def add_maintenance_log(self, log: MaintenanceLog) -> MaintenanceLog: ...

    @abstractmethod
    async def get_expiring_certifications(self, within_days: int = 30) -> list[Equipment]: ...
