from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    experiment_materials,
    experiment_results,
    experiments,
    stock_items,
    stock_transactions,
)
from src.domain.experiments.entities import (
    Experiment,
    ExperimentMaterial,
    ExperimentResult,
)
from src.domain.experiments.ports import ExperimentRepository
from src.domain.inventory.entities import StockItem, StockTransaction


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _encode_cursor(row_id: UUID) -> str:
    return base64.b64encode(json.dumps({"id": str(row_id)}).encode()).decode()


def _decode_cursor(cursor: str) -> str:
    return json.loads(base64.b64decode(cursor))["id"]


class PostgresExperimentRepository(ExperimentRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    # -- row → entity helpers ------------------------------------------------

    @staticmethod
    def _row_to_experiment(row) -> Experiment:
        return Experiment(
            id=row.id,
            title=row.title,
            date=row.date,
            experimenter=row.experimenter or "",
            protocol_version_id=row.protocol_version_id,
            project_id=row.project_id,
            status=row.status or "in_progress",
            notes=row.notes or "",
            tags=row.tags or [],
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_material(row) -> ExperimentMaterial:
        return ExperimentMaterial(
            id=row.id,
            experiment_id=row.experiment_id,
            part_id=row.part_id,
            stock_item_id=row.stock_item_id,
            planned_quantity=row.planned_quantity or 0,
            actual_quantity=row.actual_quantity or 0,
            unit=row.unit or "each",
            lot_number=row.lot_number,
            notes=row.notes or "",
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    @staticmethod
    def _row_to_result(row) -> ExperimentResult:
        return ExperimentResult(
            id=row.id,
            experiment_id=row.experiment_id,
            result_type=row.result_type or "",
            title=row.title or "",
            description=row.description or "",
            file_path=row.file_path,
            data=row.data,
            created_at=row.created_at,
            updated_at=row.updated_at,
            created_by=row.created_by,
            updated_by=row.updated_by,
        )

    # -- Experiment methods --------------------------------------------------

    async def get(self, experiment_id: UUID) -> Experiment | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(experiments).where(experiments.c.id == experiment_id)
            )
            row = result.first()
            return self._row_to_experiment(row) if row else None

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
        query = sa.select(experiments)

        if project_id is not None:
            query = query.where(experiments.c.project_id == project_id)
        if experimenter:
            query = query.where(experiments.c.experimenter == experimenter)
        if protocol_id is not None:
            query = query.where(experiments.c.protocol_version_id == protocol_id)
        if status:
            query = query.where(experiments.c.status == status)
        if date_from is not None:
            query = query.where(experiments.c.date >= date_from)
        if date_to is not None:
            query = query.where(experiments.c.date <= date_to)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                sa.or_(
                    experiments.c.title.ilike(pattern),
                    experiments.c.notes.ilike(pattern),
                )
            )
        if cursor:
            cursor_id = _decode_cursor(cursor)
            query = query.where(experiments.c.id > cursor_id)

        query = query.order_by(experiments.c.id).limit(limit + 1)

        async with self._engine.connect() as conn:
            result = await conn.execute(query)
            rows = result.fetchall()

        items = [self._row_to_experiment(r) for r in rows[:limit]]
        next_cursor = None
        if len(rows) > limit:
            next_cursor = _encode_cursor(items[-1].id)
        return items, next_cursor

    async def create(self, experiment: Experiment) -> Experiment:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(experiments).values(
                    id=experiment.id,
                    title=experiment.title,
                    date=experiment.date,
                    experimenter=experiment.experimenter,
                    protocol_version_id=experiment.protocol_version_id,
                    project_id=experiment.project_id,
                    status=experiment.status,
                    notes=experiment.notes,
                    tags=experiment.tags,
                    created_at=now,
                    updated_at=now,
                    created_by=experiment.created_by,
                    updated_by=experiment.updated_by,
                )
            )
        experiment.created_at = now
        experiment.updated_at = now
        return experiment

    async def update(self, experiment: Experiment) -> Experiment:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(experiments)
                .where(experiments.c.id == experiment.id)
                .values(
                    title=experiment.title,
                    date=experiment.date,
                    experimenter=experiment.experimenter,
                    protocol_version_id=experiment.protocol_version_id,
                    project_id=experiment.project_id,
                    status=experiment.status,
                    notes=experiment.notes,
                    tags=experiment.tags,
                    updated_at=now,
                    updated_by=experiment.updated_by,
                )
            )
        experiment.updated_at = now
        return experiment

    # -- Material methods ----------------------------------------------------

    async def get_materials(self, experiment_id: UUID) -> list[ExperimentMaterial]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(experiment_materials).where(
                    experiment_materials.c.experiment_id == experiment_id
                )
            )
            return [self._row_to_material(r) for r in result.fetchall()]

    async def add_material(self, material: ExperimentMaterial) -> ExperimentMaterial:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(experiment_materials).values(
                    id=material.id,
                    experiment_id=material.experiment_id,
                    part_id=material.part_id,
                    stock_item_id=material.stock_item_id,
                    planned_quantity=material.planned_quantity,
                    actual_quantity=material.actual_quantity,
                    unit=material.unit,
                    lot_number=material.lot_number,
                    notes=material.notes,
                    created_at=now,
                    updated_at=now,
                    created_by=material.created_by,
                    updated_by=material.updated_by,
                )
            )
        material.created_at = now
        material.updated_at = now
        return material

    async def add_material_with_stock_changes(
        self,
        material: ExperimentMaterial,
        stock_item: StockItem,
        stock_txn: StockTransaction,
    ) -> tuple[ExperimentMaterial, StockItem, StockTransaction]:
        """Atomic: insert experiment_material, update stock_item, and insert
        stock_transaction in one DB transaction.  All three succeed or all
        roll back."""
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(experiment_materials).values(
                    id=material.id,
                    experiment_id=material.experiment_id,
                    part_id=material.part_id,
                    stock_item_id=material.stock_item_id,
                    planned_quantity=material.planned_quantity,
                    actual_quantity=material.actual_quantity,
                    unit=material.unit,
                    lot_number=material.lot_number,
                    notes=material.notes,
                    created_at=now,
                    updated_at=now,
                    created_by=material.created_by,
                    updated_by=material.updated_by,
                )
            )
            await conn.execute(
                sa.update(stock_items)
                .where(stock_items.c.id == stock_item.id)
                .values(
                    quantity=stock_item.quantity,
                    lot_number=stock_item.lot_number,
                    expiry_date=stock_item.expiry_date,
                    location_id=stock_item.location_id,
                    status=stock_item.status,
                    notes=stock_item.notes,
                    updated_at=now,
                    updated_by=stock_item.updated_by,
                )
            )
            await conn.execute(
                sa.insert(stock_transactions).values(
                    id=stock_txn.id,
                    stock_item_id=stock_txn.stock_item_id,
                    transaction_type=stock_txn.transaction_type,
                    quantity=stock_txn.quantity,
                    reason=stock_txn.reason,
                    experiment_id=stock_txn.experiment_id,
                    performed_by=stock_txn.performed_by,
                    created_at=now,
                    updated_at=now,
                    created_by=stock_txn.created_by,
                    updated_by=stock_txn.updated_by,
                )
            )
        material.created_at = now
        material.updated_at = now
        stock_item.updated_at = now
        stock_txn.created_at = now
        stock_txn.updated_at = now
        return material, stock_item, stock_txn

    async def update_material(self, material: ExperimentMaterial) -> ExperimentMaterial:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(experiment_materials)
                .where(experiment_materials.c.id == material.id)
                .values(
                    planned_quantity=material.planned_quantity,
                    actual_quantity=material.actual_quantity,
                    unit=material.unit,
                    lot_number=material.lot_number,
                    notes=material.notes,
                    updated_at=now,
                    updated_by=material.updated_by,
                )
            )
        material.updated_at = now
        return material

    # -- Result methods ------------------------------------------------------

    async def get_results(self, experiment_id: UUID) -> list[ExperimentResult]:
        async with self._engine.connect() as conn:
            result = await conn.execute(
                sa.select(experiment_results).where(
                    experiment_results.c.experiment_id == experiment_id
                )
            )
            return [self._row_to_result(r) for r in result.fetchall()]

    async def add_result(self, result: ExperimentResult) -> ExperimentResult:
        now = _utcnow()
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(experiment_results).values(
                    id=result.id,
                    experiment_id=result.experiment_id,
                    result_type=result.result_type,
                    title=result.title,
                    description=result.description,
                    file_path=result.file_path,
                    data=result.data,
                    created_at=now,
                    updated_at=now,
                    created_by=result.created_by,
                    updated_by=result.updated_by,
                )
            )
        result.created_at = now
        result.updated_at = now
        return result

    async def delete_experiment(self, experiment_id: UUID) -> None:
        """Hard-delete an experiment row (used for compensating rollback only)."""
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(experiments).where(experiments.c.id == experiment_id)
            )

    async def delete_result(self, result_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(experiment_results).where(
                    experiment_results.c.id == result_id
                )
            )
