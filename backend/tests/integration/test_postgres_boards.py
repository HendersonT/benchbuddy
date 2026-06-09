from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from src.adapters.postgres.boards import PostgresBoardRepository
from src.domain.tasks.entities import (
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    STATUS_TODO,
    Board,
    BoardColumn,
)

UTC = timezone.utc


async def test_create_get_list(engine):
    repo = PostgresBoardRepository(engine)
    now = datetime.now(UTC)
    b = await repo.create(
        Board(id=uuid4(), name="b1", slug="b1", created_at=now, updated_at=now)
    )
    got = await repo.get(b.id)
    assert got and got.slug == "b1"
    by_slug = await repo.get_by_slug("b1")
    assert by_slug and by_slug.id == b.id
    rows = await repo.list()
    assert any(x.id == b.id for x in rows)


async def test_columns_crud(engine):
    repo = PostgresBoardRepository(engine)
    now = datetime.now(UTC)
    b = await repo.create(Board(id=uuid4(), name="b", created_at=now, updated_at=now))
    c1 = await repo.add_column(
        BoardColumn(
            id=uuid4(),
            board_id=b.id,
            name="Todo",
            semantic_status=STATUS_TODO,
            sort_order=0,
            created_at=now,
            updated_at=now,
        )
    )
    c2 = await repo.add_column(
        BoardColumn(
            id=uuid4(),
            board_id=b.id,
            name="Doing",
            semantic_status=STATUS_IN_PROGRESS,
            sort_order=1,
            created_at=now,
            updated_at=now,
        )
    )
    cols = await repo.list_columns(b.id)
    assert [c.id for c in cols] == [c1.id, c2.id]
    c1.name = "Backlog"
    await repo.update_column(c1)
    refreshed = await repo.get_column(c1.id)
    assert refreshed.name == "Backlog"
    await repo.remove_column(c2.id)
    after = await repo.list_columns(b.id)
    assert [c.id for c in after] == [c1.id]
