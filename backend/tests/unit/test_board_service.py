from __future__ import annotations

from uuid import uuid4

import pytest

from src.domain.tasks.entities import (
    STATUS_BACKLOG,
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    STATUS_TODO,
)
from src.domain.tasks.errors import (
    BoardNotFoundError,
    DuplicateColumnSemanticError,
)
from src.domain.tasks.services import BoardService
from tests.fakes.tasks import InMemoryBoardRepository


def make_service() -> tuple[BoardService, InMemoryBoardRepository]:
    repo = InMemoryBoardRepository()
    return BoardService(repo), repo


async def test_create_board_with_columns():
    svc, repo = make_service()
    board = await svc.create_board(
        name="Lab Chores",
        slug="lab-chores",
        columns=[
            {"name": "Todo", "semantic_status": STATUS_TODO, "sort_order": 0},
            {"name": "Doing", "semantic_status": STATUS_IN_PROGRESS, "sort_order": 1},
            {"name": "Done", "semantic_status": STATUS_DONE, "sort_order": 2},
        ],
    )
    assert board.slug == "lab-chores"
    cols = await repo.list_columns(board.id)
    assert len(cols) == 3


async def test_create_board_rejects_duplicate_semantics():
    svc, _repo = make_service()
    with pytest.raises(DuplicateColumnSemanticError):
        await svc.create_board(
            name="Bad",
            columns=[
                {"name": "Doing", "semantic_status": STATUS_IN_PROGRESS, "sort_order": 0},
                {"name": "Cooking", "semantic_status": STATUS_IN_PROGRESS, "sort_order": 1},
            ],
        )


async def test_add_column_rejects_duplicate_semantic():
    svc, _repo = make_service()
    board = await svc.create_board(
        name="b",
        columns=[
            {"name": "Backlog", "semantic_status": STATUS_BACKLOG, "sort_order": 0},
        ],
    )
    with pytest.raises(DuplicateColumnSemanticError):
        await svc.add_column(
            board.id, name="Backlog 2", semantic_status=STATUS_BACKLOG, sort_order=1
        )


async def test_get_board_missing_raises():
    svc, _repo = make_service()
    with pytest.raises(BoardNotFoundError):
        await svc.get_board(uuid4())


async def test_remove_column_works():
    svc, repo = make_service()
    board = await svc.create_board(
        name="b",
        columns=[
            {"name": "Backlog", "semantic_status": STATUS_BACKLOG, "sort_order": 0},
            {"name": "Todo", "semantic_status": STATUS_TODO, "sort_order": 1},
        ],
    )
    cols = await repo.list_columns(board.id)
    await svc.remove_column(board.id, cols[0].id)
    cols2 = await repo.list_columns(board.id)
    assert len(cols2) == 1


# ---------------------------------------------------------------------------
# update_board / archive_board
# ---------------------------------------------------------------------------

async def test_update_board_changes_name():
    svc, repo = make_service()
    board = await svc.create_board(name="Original")
    updated = await svc.update_board(board.id, name="Renamed")
    assert updated.name == "Renamed"
    assert repo.boards[board.id].name == "Renamed"


async def test_archive_board_sets_archived():
    svc, repo = make_service()
    board = await svc.create_board(name="Active Board")
    archived = await svc.archive_board(board.id)
    assert archived.is_archived is True


# ---------------------------------------------------------------------------
# list_boards / list_columns
# ---------------------------------------------------------------------------

async def test_list_boards_excludes_archived_by_default():
    svc, _repo = make_service()
    visible = await svc.create_board(name="Visible")
    hidden = await svc.create_board(name="Hidden")
    await svc.archive_board(hidden.id)
    boards = await svc.list_boards()
    ids = {b.id for b in boards}
    assert visible.id in ids
    assert hidden.id not in ids


async def test_list_boards_includes_archived_when_requested():
    svc, _repo = make_service()
    board = await svc.create_board(name="Old")
    await svc.archive_board(board.id)
    boards = await svc.list_boards(include_archived=True)
    assert any(b.id == board.id for b in boards)


async def test_list_columns_requires_valid_board():
    svc, _repo = make_service()
    from src.domain.tasks.errors import BoardNotFoundError
    with pytest.raises(BoardNotFoundError):
        await svc.list_columns(uuid4())


async def test_list_columns_returns_board_columns():
    svc, _repo = make_service()
    board = await svc.create_board(
        name="b",
        columns=[
            {"name": "Backlog", "semantic_status": STATUS_BACKLOG, "sort_order": 0},
            {"name": "Todo", "semantic_status": STATUS_TODO, "sort_order": 1},
        ],
    )
    cols = await svc.list_columns(board.id)
    assert len(cols) == 2


# ---------------------------------------------------------------------------
# add_column: rejects unknown semantic_status
# ---------------------------------------------------------------------------

async def test_add_column_rejects_unknown_semantic():
    svc, _repo = make_service()
    board = await svc.create_board(name="b")
    from src.domain.tasks.errors import InvalidStatusTransitionError
    with pytest.raises(InvalidStatusTransitionError):
        await svc.add_column(board.id, name="Mystery", semantic_status="mystery")


# ---------------------------------------------------------------------------
# update_column: name change and collision guard
# ---------------------------------------------------------------------------

async def test_update_column_changes_name():
    svc, repo = make_service()
    board = await svc.create_board(
        name="b",
        columns=[{"name": "Backlog", "semantic_status": STATUS_BACKLOG, "sort_order": 0}],
    )
    cols = await repo.list_columns(board.id)
    updated = await svc.update_column(board.id, cols[0].id, name="Queue")
    assert updated.name == "Queue"


async def test_update_column_rejects_colliding_semantic():
    svc, repo = make_service()
    board = await svc.create_board(
        name="b",
        columns=[
            {"name": "Backlog", "semantic_status": STATUS_BACKLOG, "sort_order": 0},
            {"name": "Todo", "semantic_status": STATUS_TODO, "sort_order": 1},
        ],
    )
    cols = await repo.list_columns(board.id)
    # Try to give the second column the same semantic as the first
    with pytest.raises(DuplicateColumnSemanticError):
        await svc.update_column(board.id, cols[1].id, semantic_status=STATUS_BACKLOG)


# ---------------------------------------------------------------------------
# remove_column: silent no-ops for missing/wrong-board cases
# ---------------------------------------------------------------------------

async def test_remove_column_silent_when_column_missing():
    svc, _repo = make_service()
    board = await svc.create_board(name="b")
    # Should not raise even though the column doesn't exist
    await svc.remove_column(board.id, uuid4())


async def test_remove_column_silent_when_wrong_board():
    svc, repo = make_service()
    board_a = await svc.create_board(
        name="a",
        columns=[{"name": "Backlog", "semantic_status": STATUS_BACKLOG, "sort_order": 0}],
    )
    board_b = await svc.create_board(name="b")
    cols_a = await repo.list_columns(board_a.id)
    # Pass board_b as the board — column belongs to board_a, so it's a no-op
    await svc.remove_column(board_b.id, cols_a[0].id)
    # Column should still exist on board_a
    remaining = await repo.list_columns(board_a.id)
    assert len(remaining) == 1
