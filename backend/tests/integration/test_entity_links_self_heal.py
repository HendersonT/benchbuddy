"""Integration tests for the entity_links self-heal worker.

Verifies:
  1. Running self_heal_entity_links on an empty DB returns zero counts without errors.
  2. After drift (entity has a wiki-link in its markdown but the entity_links
     row was deleted), self-heal re-creates the row.
  3. Running self-heal twice is idempotent (same row count both times).
"""

from __future__ import annotations

import datetime
from uuid import uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import entity_links, journal_entries, users
from src.workers.entity_links_self_heal import self_heal_entity_links


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _count_entity_links(engine: AsyncEngine) -> int:
    async with engine.connect() as conn:
        result = await conn.execute(sa.select(sa.func.count()).select_from(entity_links))
        return result.scalar_one()


async def _make_user(engine: AsyncEngine) -> object:
    user_id = uuid4()
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=user_id,
                email=f"test-{user_id}@example.com",
                name="Test User",
                hashed_password="$2b$12$placeholder",
                role="lab_member",
            )
        )
    return user_id


async def _insert_journal_entry(
    engine: AsyncEngine, content: str, author_id: object
) -> object:
    entry_id = uuid4()
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(journal_entries).values(
                id=entry_id,
                title="Test entry",
                content=content,
                author_id=author_id,
                date=datetime.date.today(),
            )
        )
    return entry_id


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_self_heal_empty_db_returns_zero_counts(engine: AsyncEngine) -> None:
    """Self-heal on an empty schema should complete without errors."""
    summary = await self_heal_entity_links(engine)
    assert summary["total"] == 0
    assert all(v == 0 for k, v in summary.items() if k != "total")


@pytest.mark.asyncio
async def test_self_heal_restores_drifted_entity_link(engine: AsyncEngine) -> None:
    """Create a journal entry with a wiki-link, delete the entity_links row
    (simulating a second-transaction failure), then run self-heal and verify
    the row is re-created.
    """
    author_id = await _make_user(engine)

    # Insert a plasmid so the wiki-link resolves to a real entity.
    from src.adapters.postgres.tables import plasmids

    plasmid_id = uuid4()
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(plasmids).values(
                id=plasmid_id,
                name="p999",
                description="",
                backbone="",
                resistance="",
                insert_description="",
                creator="tester",
            )
        )

    # Insert a journal entry that links to the plasmid via [[p999]].
    await _insert_journal_entry(engine, "We used [[p999]] in this experiment.", author_id)

    # Run self-heal once — the entity_links row should be created.
    summary1 = await self_heal_entity_links(engine)
    count_after_first = await _count_entity_links(engine)
    assert count_after_first >= 1, "expected at least one entity_links row after first heal"
    assert summary1["journal"] == 1

    # Simulate drift by deleting the entity_links rows.
    async with engine.begin() as conn:
        await conn.execute(sa.delete(entity_links))
    assert await _count_entity_links(engine) == 0

    # Run self-heal again — rows should be restored.
    await self_heal_entity_links(engine)
    count_after_heal = await _count_entity_links(engine)
    assert count_after_heal == count_after_first, (
        f"expected {count_after_first} rows after self-heal, got {count_after_heal}"
    )


@pytest.mark.asyncio
async def test_self_heal_is_idempotent(engine: AsyncEngine) -> None:
    """Running self-heal twice on the same data produces the same row count."""
    author_id = await _make_user(engine)
    await _insert_journal_entry(
        engine, "Nothing to link here, just plain text.", author_id
    )

    summary1 = await self_heal_entity_links(engine)
    count1 = await _count_entity_links(engine)

    summary2 = await self_heal_entity_links(engine)
    count2 = await _count_entity_links(engine)

    assert count1 == count2, "row count changed between two self-heal runs (not idempotent)"
    assert summary1["total"] == summary2["total"]
