"""Integration tests for stock_transactions FK constraint (F-10-01).

Verifies that deleting an experiment sets stock_transactions.experiment_id
to NULL rather than cascading or raising an error.
"""
from __future__ import annotations

from uuid import uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import (
    experiments,
    parts,
    stock_items,
    stock_transactions,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _insert_part(conn, *, name: str = "Test Part") -> dict:
    part_id = uuid4()
    await conn.execute(
        sa.insert(parts).values(
            id=part_id,
            ipn=f"TST-{str(part_id)[:8]}",
            name=name,
            units="each",
        )
    )
    return {"id": part_id}


async def _insert_stock_item(conn, *, part_id) -> dict:
    item_id = uuid4()
    await conn.execute(
        sa.insert(stock_items).values(
            id=item_id,
            part_id=part_id,
            quantity=100.0,
            status="in_stock",
        )
    )
    return {"id": item_id}


async def _insert_experiment(conn, *, title: str = "Test Experiment") -> dict:
    exp_id = uuid4()
    await conn.execute(
        sa.insert(experiments).values(
            id=exp_id,
            title=title,
            experimenter="test_user",
            status="in_progress",
        )
    )
    return {"id": exp_id}


async def _insert_stock_transaction(
    conn,
    *,
    stock_item_id,
    experiment_id=None,
    quantity: float = -10.0,
) -> dict:
    txn_id = uuid4()
    await conn.execute(
        sa.insert(stock_transactions).values(
            id=txn_id,
            stock_item_id=stock_item_id,
            transaction_type="consumed",
            quantity=quantity,
            experiment_id=experiment_id,
            performed_by="test_user",
        )
    )
    return {"id": txn_id}


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestStockTransactionExperimentFK:
    async def test_delete_experiment_nullifies_stock_transaction_experiment_id(
        self, engine: AsyncEngine
    ):
        """ON DELETE SET NULL: deleting an experiment must set experiment_id to NULL
        on all linked stock_transactions, not cascade-delete or raise an error.
        """
        async with engine.begin() as conn:
            part = await _insert_part(conn)
            stock_item = await _insert_stock_item(conn, part_id=part["id"])
            exp = await _insert_experiment(conn)
            txn = await _insert_stock_transaction(
                conn,
                stock_item_id=stock_item["id"],
                experiment_id=exp["id"],
            )

        # Delete the experiment
        async with engine.begin() as conn:
            await conn.execute(
                sa.delete(experiments).where(experiments.c.id == exp["id"])
            )

        # The stock_transaction must still exist with experiment_id = NULL
        async with engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(stock_transactions.c.experiment_id).where(
                        stock_transactions.c.id == txn["id"]
                    )
                )
            ).fetchone()

        assert row is not None, "stock_transaction was deleted — expected SET NULL, got CASCADE"
        assert row[0] is None, (
            f"Expected experiment_id to be NULL after experiment deletion, got {row[0]}"
        )

    async def test_stock_transaction_with_null_experiment_id_is_always_valid(
        self, engine: AsyncEngine
    ):
        """Baseline: transactions not linked to any experiment must work fine."""
        async with engine.begin() as conn:
            part = await _insert_part(conn)
            stock_item = await _insert_stock_item(conn, part_id=part["id"])
            txn = await _insert_stock_transaction(
                conn,
                stock_item_id=stock_item["id"],
                experiment_id=None,
            )

        async with engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(stock_transactions.c.experiment_id).where(
                        stock_transactions.c.id == txn["id"]
                    )
                )
            ).fetchone()

        assert row is not None
        assert row[0] is None

    async def test_stock_transaction_references_valid_experiment(
        self, engine: AsyncEngine
    ):
        """Sanity: FK must accept a valid experiment_id."""
        async with engine.begin() as conn:
            part = await _insert_part(conn)
            stock_item = await _insert_stock_item(conn, part_id=part["id"])
            exp = await _insert_experiment(conn)
            txn = await _insert_stock_transaction(
                conn,
                stock_item_id=stock_item["id"],
                experiment_id=exp["id"],
            )

        async with engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(stock_transactions.c.experiment_id).where(
                        stock_transactions.c.id == txn["id"]
                    )
                )
            ).fetchone()

        assert row is not None
        assert row[0] == exp["id"]
