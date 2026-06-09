from __future__ import annotations

from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import board_columns as t_cols, boards as t_boards
from src.domain.tasks.entities import Board, BoardColumn
from src.domain.tasks.ports import BoardRepository


def _row_to_board(row) -> Board:
    return Board(
        id=row.id,
        name=row.name,
        slug=row.slug,
        description=row.description,
        owner_id=row.owner_id,
        filter_json=row.filter_json or {},
        is_archived=row.is_archived,
        created_at=row.created_at,
        updated_at=row.updated_at,
        created_by=row.created_by,
        updated_by=row.updated_by,
    )


def _row_to_column(row) -> BoardColumn:
    return BoardColumn(
        id=row.id,
        board_id=row.board_id,
        name=row.name,
        semantic_status=row.semantic_status,
        sort_order=row.sort_order,
        wip_limit=row.wip_limit,
        created_at=row.created_at,
        updated_at=row.updated_at,
        created_by=row.created_by,
        updated_by=row.updated_by,
    )


class PostgresBoardRepository(BoardRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def get(self, board_id: UUID) -> Board | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(t_boards).where(t_boards.c.id == board_id)
                )
            ).first()
        return _row_to_board(row) if row else None

    async def get_by_slug(self, slug: str) -> Board | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(t_boards).where(t_boards.c.slug == slug)
                )
            ).first()
        return _row_to_board(row) if row else None

    async def list(
        self, *, owner_id: UUID | None = None, include_archived: bool = False
    ) -> list[Board]:
        stmt = sa.select(t_boards)
        if not include_archived:
            stmt = stmt.where(t_boards.c.is_archived.is_(False))
        if owner_id is not None:
            stmt = stmt.where(
                sa.or_(
                    t_boards.c.owner_id == owner_id,
                    t_boards.c.owner_id.is_(None),
                )
            )
        stmt = stmt.order_by(t_boards.c.created_at.desc())
        async with self._engine.connect() as conn:
            rows = await conn.execute(stmt)
            return [_row_to_board(r) for r in rows]

    async def create(self, board: Board) -> Board:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(t_boards).values(
                    id=board.id,
                    name=board.name,
                    slug=board.slug,
                    description=board.description,
                    owner_id=board.owner_id,
                    filter_json=board.filter_json,
                    is_archived=board.is_archived,
                    created_at=board.created_at,
                    updated_at=board.updated_at,
                    created_by=board.created_by,
                    updated_by=board.updated_by,
                )
            )
        return board

    async def update(self, board: Board) -> Board:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(t_boards)
                .where(t_boards.c.id == board.id)
                .values(
                    name=board.name,
                    slug=board.slug,
                    description=board.description,
                    owner_id=board.owner_id,
                    filter_json=board.filter_json,
                    is_archived=board.is_archived,
                    updated_at=board.updated_at,
                    updated_by=board.updated_by,
                )
            )
        return board

    async def list_columns(self, board_id: UUID) -> list[BoardColumn]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(
                sa.select(t_cols)
                .where(t_cols.c.board_id == board_id)
                .order_by(t_cols.c.sort_order, t_cols.c.created_at)
            )
            return [_row_to_column(r) for r in rows]

    async def add_column(self, column: BoardColumn) -> BoardColumn:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.insert(t_cols).values(
                    id=column.id,
                    board_id=column.board_id,
                    name=column.name,
                    semantic_status=column.semantic_status,
                    sort_order=column.sort_order,
                    wip_limit=column.wip_limit,
                    created_at=column.created_at,
                    updated_at=column.updated_at,
                    created_by=column.created_by,
                    updated_by=column.updated_by,
                )
            )
        return column

    async def update_column(self, column: BoardColumn) -> BoardColumn:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.update(t_cols)
                .where(t_cols.c.id == column.id)
                .values(
                    name=column.name,
                    semantic_status=column.semantic_status,
                    sort_order=column.sort_order,
                    wip_limit=column.wip_limit,
                    updated_at=column.updated_at,
                    updated_by=column.updated_by,
                )
            )
        return column

    async def remove_column(self, column_id: UUID) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                sa.delete(t_cols).where(t_cols.c.id == column_id)
            )

    async def get_column(self, column_id: UUID) -> BoardColumn | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(t_cols).where(t_cols.c.id == column_id)
                )
            ).first()
        return _row_to_column(row) if row else None
