from __future__ import annotations

import base64
import json
from datetime import datetime
from uuid import UUID

from src.domain.experiments.entities import (
    Experiment,
    ExperimentMaterial,
    ExperimentResult,
)
from src.domain.experiments.ports import ExperimentRepository
from src.domain.inventory.entities import StockItem, StockTransaction


class InMemoryExperimentRepository(ExperimentRepository):
    def __init__(self):
        self.experiments: dict[UUID, Experiment] = {}
        self.materials: dict[UUID, ExperimentMaterial] = {}
        self.results: dict[UUID, ExperimentResult] = {}

    async def get(self, experiment_id: UUID) -> Experiment | None:
        return self.experiments.get(experiment_id)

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
    ) -> tuple[list[Experiment], str | None]:
        exps = list(self.experiments.values())
        if project_id:
            exps = [e for e in exps if e.project_id == project_id]
        if experimenter:
            exps = [e for e in exps if e.experimenter == experimenter]
        if protocol_id:
            exps = [e for e in exps if e.protocol_version_id == protocol_id]
        if status:
            exps = [e for e in exps if e.status == status]
        if date_from:
            exps = [e for e in exps if e.date >= date_from]
        if date_to:
            exps = [e for e in exps if e.date <= date_to]
        if search:
            q = search.lower()
            exps = [e for e in exps if q in e.title.lower() or q in e.notes.lower()]
        exps.sort(key=lambda e: str(e.id))
        start = 0
        if cursor:
            cursor_id = json.loads(base64.b64decode(cursor))["id"]
            for i, e in enumerate(exps):
                if str(e.id) == cursor_id:
                    start = i + 1
                    break
        page = exps[start : start + limit]
        next_cursor = None
        if start + limit < len(exps):
            next_cursor = base64.b64encode(
                json.dumps({"id": str(page[-1].id)}).encode()
            ).decode()
        return page, next_cursor

    async def create(self, experiment: Experiment) -> Experiment:
        self.experiments[experiment.id] = experiment
        return experiment

    async def update(self, experiment: Experiment) -> Experiment:
        self.experiments[experiment.id] = experiment
        return experiment

    async def get_materials(self, experiment_id: UUID) -> list[ExperimentMaterial]:
        return [m for m in self.materials.values() if m.experiment_id == experiment_id]

    async def add_material(self, material: ExperimentMaterial) -> ExperimentMaterial:
        self.materials[material.id] = material
        return material

    def _get_inventory_repo(self):
        """Return the inventory repo reference, if wired up (used by compound method)."""
        return getattr(self, "_inventory_repo", None)

    async def add_material_with_stock_changes(
        self,
        material: ExperimentMaterial,
        stock_item: StockItem,
        stock_txn: StockTransaction,
    ) -> tuple[ExperimentMaterial, StockItem, StockTransaction]:
        """Atomic in-memory: all three writes happen together."""
        inv = self._get_inventory_repo()
        self.materials[material.id] = material
        if inv is not None:
            inv.stock_items[stock_item.id] = stock_item
            inv.transactions.append(stock_txn)
        return material, stock_item, stock_txn

    async def update_material(self, material: ExperimentMaterial) -> ExperimentMaterial:
        self.materials[material.id] = material
        return material

    async def get_results(self, experiment_id: UUID) -> list[ExperimentResult]:
        return [r for r in self.results.values() if r.experiment_id == experiment_id]

    async def add_result(self, result: ExperimentResult) -> ExperimentResult:
        self.results[result.id] = result
        return result

    async def delete_experiment(self, experiment_id: UUID) -> None:
        """Hard-delete (used for compensating rollback only)."""
        self.experiments.pop(experiment_id, None)

    async def delete_result(self, result_id: UUID) -> None:
        self.results.pop(result_id, None)
