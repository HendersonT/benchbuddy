from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from src.domain.common.events import DomainEvent, EventBus
from src.domain.experiments.entities import (
    Experiment,
    ExperimentMaterial,
    ExperimentResult,
)
from src.domain.experiments.errors import (
    ExperimentNotFoundError,
    InvalidExperimentStateError,
)
from src.domain.experiments.ports import ExperimentRepository
from src.domain.inventory.services import InventoryService


@dataclass
class ExperimentCompleted(DomainEvent):
    experiment_id: UUID = None
    title: str = ""
    experimenter: str = ""


class ExperimentService:
    def __init__(
        self,
        repo: ExperimentRepository,
        inventory_service: InventoryService,
        event_bus: EventBus,
    ):
        self._repo = repo
        self._inventory_service = inventory_service
        self._event_bus = event_bus
        # Wire inventory repo reference into the experiment repo so in-memory
        # fakes can implement add_material_with_stock_changes without a real
        # DB connection.  Production adapters ignore this attribute.
        inv_repo = getattr(inventory_service, "_repo", None)
        if inv_repo is not None:
            repo._inventory_repo = inv_repo  # type: ignore[attr-defined]

    async def create_experiment(
        self,
        title: str,
        experimenter: str,
        protocol_version_id: UUID | None = None,
        project_id: UUID | None = None,
        notes: str = "",
        tags: list[str] | None = None,
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> Experiment:
        experiment = Experiment(
            title=title,
            date=datetime.now(timezone.utc),
            experimenter=experimenter,
            protocol_version_id=protocol_version_id,
            project_id=project_id,
            status="in_progress",
            notes=notes,
            tags=tags or [],
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._repo.create(experiment)

    async def update_experiment(
        self,
        experiment_id: UUID,
        title: str | None = None,
        notes: str | None = None,
        tags: list[str] | None = None,
        status: str | None = None,
        updated_by: str | None = None,
    ) -> Experiment:
        experiment = await self._repo.get(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)

        if title is not None:
            experiment.title = title
        if notes is not None:
            experiment.notes = notes
        if tags is not None:
            experiment.tags = tags
        if status is not None:
            experiment.status = status
        if updated_by is not None:
            experiment.updated_by = updated_by
        experiment.updated_at = datetime.now(timezone.utc)

        return await self._repo.update(experiment)

    async def add_material(
        self,
        experiment_id: UUID,
        part_id: UUID,
        stock_item_id: UUID | None,
        planned_quantity: float,
        actual_quantity: float,
        unit: str,
        performed_by: str,
        lot_number: str | None = None,
        notes: str = "",
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> ExperimentMaterial:
        experiment = await self._repo.get(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)

        if experiment.status in ("completed", "abandoned"):
            raise InvalidExperimentStateError(
                experiment_id=experiment_id,
                current_status=experiment.status,
                action="add material",
            )

        material = ExperimentMaterial(
            experiment_id=experiment_id,
            part_id=part_id,
            stock_item_id=stock_item_id,
            planned_quantity=planned_quantity,
            actual_quantity=actual_quantity,
            unit=unit,
            lot_number=lot_number,
            notes=notes,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )

        # Deduct from inventory if a specific stock item is referenced — atomically
        if stock_item_id is not None and actual_quantity > 0:
            stock_item = await self._inventory_service.get_stock_item(stock_item_id)
            if stock_item is not None:
                # experiment_materials columns stay float; convert at the
                # inventory boundary so Decimal arithmetic in the ledger is exact
                # and mixed Decimal/float operations don't raise TypeError.
                stock_item, stock_txn = self._inventory_service._prepare_deduct_stock(
                    stock_item=stock_item,
                    quantity=Decimal(str(actual_quantity)),
                    reason=f"Used in experiment: {experiment.title}",
                    performed_by=performed_by,
                    experiment_id=experiment_id,
                )
                material, stock_item, _ = await self._repo.add_material_with_stock_changes(
                    material, stock_item, stock_txn
                )
                # Check low stock threshold after atomic write
                part = await self._inventory_service.get_part(stock_item.part_id)
                if part and part.reorder_threshold > 0:
                    from src.domain.inventory.services import LowStockAlert
                    total_stock = await self._inventory_service.get_current_stock(part.id)
                    if total_stock <= part.reorder_threshold:
                        await self._event_bus.publish(
                            LowStockAlert(
                                part_id=part.id,
                                part_name=part.name,
                                current_stock=total_stock,
                                threshold=part.reorder_threshold,
                            )
                        )
            else:
                # stock_item not found — fall back to plain material insert, no deduction
                material = await self._repo.add_material(material)
        else:
            material = await self._repo.add_material(material)

        return material

    async def record_result(
        self,
        experiment_id: UUID,
        result_type: str,
        title: str,
        description: str = "",
        file_path: str | None = None,
        data: dict | None = None,
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> ExperimentResult:
        experiment = await self._repo.get(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)

        result = ExperimentResult(
            experiment_id=experiment_id,
            result_type=result_type,
            title=title,
            description=description,
            file_path=file_path,
            data=data,
            created_by=created_by,
            updated_by=updated_by if updated_by is not None else created_by,
        )
        return await self._repo.add_result(result)

    async def delete_result(self, result_id: UUID) -> None:
        await self._repo.delete_result(result_id)

    async def complete_experiment(self, experiment_id: UUID) -> Experiment:
        experiment = await self._repo.get(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)

        if experiment.status != "in_progress":
            raise InvalidExperimentStateError(
                experiment_id=experiment_id,
                current_status=experiment.status,
                action="complete",
            )

        experiment.status = "completed"
        experiment.updated_at = datetime.now(timezone.utc)
        experiment = await self._repo.update(experiment)

        await self._event_bus.publish(
            ExperimentCompleted(
                experiment_id=experiment.id,
                title=experiment.title,
                experimenter=experiment.experimenter,
            )
        )

        return experiment

    async def create_experiment_with_materials(
        self,
        title: str,
        experimenter: str,
        materials: list[dict],
        protocol_version_id: UUID | None = None,
        project_id: UUID | None = None,
        notes: str = "",
        tags: list[str] | None = None,
        created_by: str | None = None,
        updated_by: str | None = None,
    ) -> tuple[Experiment, list[ExperimentMaterial]]:
        """Create an experiment and attach all materials atomically.

        Each material dict must contain:
            part_id, stock_item_id (or None), planned_quantity,
            actual_quantity, unit, performed_by
        and optionally: lot_number, notes.

        If any material write fails the experiment is hard-deleted
        (compensating rollback) and the exception is re-raised.
        The per-material inventory deduction uses the compound
        add_material_with_stock_changes so the material row and
        stock ledger are in a single DB transaction.
        """
        experiment = await self.create_experiment(
            title=title,
            experimenter=experimenter,
            protocol_version_id=protocol_version_id,
            project_id=project_id,
            notes=notes,
            tags=tags,
            created_by=created_by,
            updated_by=updated_by,
        )

        created_materials: list[ExperimentMaterial] = []
        try:
            for mat in materials:
                material = await self.add_material(
                    experiment_id=experiment.id,
                    part_id=mat["part_id"],
                    stock_item_id=mat.get("stock_item_id"),
                    planned_quantity=mat["planned_quantity"],
                    actual_quantity=mat["actual_quantity"],
                    unit=mat["unit"],
                    performed_by=mat["performed_by"],
                    lot_number=mat.get("lot_number"),
                    notes=mat.get("notes", ""),
                    created_by=created_by,
                    updated_by=updated_by,
                )
                created_materials.append(material)
        except Exception:
            # Compensating rollback: remove the experiment so callers see a
            # clean failure rather than a dangling experiment with no materials.
            await self._repo.delete_experiment(experiment.id)
            raise

        return experiment, created_materials

    # ------------------------------------------------------------------
    # Read operations — delegate to repo
    # ------------------------------------------------------------------

    async def get_experiment(self, experiment_id: UUID) -> Experiment | None:
        return await self._repo.get(experiment_id)

    async def list_experiments(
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
        return await self._repo.list(
            project_id=project_id,
            experimenter=experimenter,
            protocol_id=protocol_id,
            status=status,
            date_from=date_from,
            date_to=date_to,
            search=search,
            cursor=cursor,
            limit=limit,
        )

    async def get_materials(self, experiment_id: UUID) -> list[ExperimentMaterial]:
        return await self._repo.get_materials(experiment_id)

    async def update_material(self, material: ExperimentMaterial) -> ExperimentMaterial:
        return await self._repo.update_material(material)

    async def get_results(self, experiment_id: UUID) -> list[ExperimentResult]:
        return await self._repo.get_results(experiment_id)
