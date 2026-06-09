from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from src.domain.experiments.entities import (
    Experiment,
    ExperimentMaterial,
    ExperimentResult,
)
from src.domain.inventory.entities import StockItem, StockTransaction


class ExperimentRepository(ABC):
    @abstractmethod
    async def get(self, experiment_id: UUID) -> Experiment | None: ...

    @abstractmethod
    async def list(
        self,
        project_id: UUID | None = None,
        experimenter: str | None = None,
        protocol_id: UUID | None = None,
        status: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        search: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[Experiment], str | None]: ...

    @abstractmethod
    async def create(self, experiment: Experiment) -> Experiment: ...

    @abstractmethod
    async def update(self, experiment: Experiment) -> Experiment: ...

    @abstractmethod
    async def get_materials(self, experiment_id: UUID) -> list[ExperimentMaterial]: ...

    @abstractmethod
    async def add_material(self, material: ExperimentMaterial) -> ExperimentMaterial: ...
    """Deprecated: prefer add_material_with_stock_changes when deducting inventory."""

    @abstractmethod
    async def add_material_with_stock_changes(
        self,
        material: ExperimentMaterial,
        stock_item: StockItem,
        stock_txn: StockTransaction,
    ) -> tuple[ExperimentMaterial, StockItem, StockTransaction]:
        """Atomic: insert experiment_material, update stock_item, and insert
        stock_transaction in one DB transaction.  All three succeed or all
        roll back."""

    @abstractmethod
    async def update_material(self, material: ExperimentMaterial) -> ExperimentMaterial: ...

    @abstractmethod
    async def get_results(self, experiment_id: UUID) -> list[ExperimentResult]: ...

    @abstractmethod
    async def add_result(self, result: ExperimentResult) -> ExperimentResult: ...

    @abstractmethod
    async def delete_result(self, result_id: UUID) -> None: ...

    @abstractmethod
    async def delete_experiment(self, experiment_id: UUID) -> None:
        """Hard-delete an experiment row (used for compensating rollback only)."""
