from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    BoardColumnCreate,
    BoardColumnResponse,
    BoardColumnUpdate,
    BoardCreate,
    BoardResponse,
    BoardUpdate,
    BoardView,
    BoardViewColumn,
    TaskSummary,
)
from src.dependencies import get_board_service, get_task_service
from src.domain.tasks.errors import (
    BoardNotFoundError,
    DuplicateColumnSemanticError,
    InvalidStatusTransitionError,
)
from src.domain.tasks.services import BoardService, TaskService

router = APIRouter(prefix="/api/v1", tags=["boards"])


async def _board_response(svc: BoardService, board_id: UUID) -> BoardResponse:
    board = await svc.get_board(board_id)
    cols = await svc.list_columns(board_id)
    return BoardResponse(
        id=board.id,
        name=board.name,
        slug=board.slug,
        description=board.description,
        owner_id=board.owner_id,
        filter_json=board.filter_json,
        is_archived=board.is_archived,
        columns=[
            BoardColumnResponse(
                id=c.id,
                board_id=c.board_id,
                name=c.name,
                semantic_status=c.semantic_status,
                sort_order=c.sort_order,
                wip_limit=c.wip_limit,
            )
            for c in cols
        ],
    )


@router.post("/boards", response_model=ApiResponse[BoardResponse], status_code=201)
async def create_board(
    body: BoardCreate,
    user: AuthUser = Depends(require_writer),
    svc: BoardService = Depends(get_board_service),
):
    try:
        board = await svc.create_board(
            name=body.name,
            slug=body.slug,
            description=body.description,
            filter_json=body.filter_json,
            columns=[c.model_dump() for c in body.columns],
            owner_id=user.id,
            created_by=user.name,
        )
    except (DuplicateColumnSemanticError, InvalidStatusTransitionError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(data=await _board_response(svc, board.id))


@router.get("/boards", response_model=ApiResponse[list[BoardResponse]])
async def list_boards(
    user: AuthUser = Depends(get_current_user),
    svc: BoardService = Depends(get_board_service),
):
    boards = await svc.list_boards(owner_id=user.id)
    return ApiResponse(data=[await _board_response(svc, b.id) for b in boards])


@router.get("/boards/{board_id_or_slug}", response_model=ApiResponse[BoardResponse])
async def get_board(
    board_id_or_slug: str,
    user: AuthUser = Depends(get_current_user),
    svc: BoardService = Depends(get_board_service),
):
    board_id = await _resolve(svc, board_id_or_slug)
    return ApiResponse(data=await _board_response(svc, board_id))


@router.get("/boards/{board_id_or_slug}/view", response_model=ApiResponse[BoardView])
async def board_view(
    board_id_or_slug: str,
    user: AuthUser = Depends(get_current_user),
    svc: BoardService = Depends(get_board_service),
    task_svc: TaskService = Depends(get_task_service),
):
    board_id = await _resolve(svc, board_id_or_slug)
    board_resp = await _board_response(svc, board_id)
    board = await svc.get_board(board_id)
    filt = board.filter_json or {}
    columns: list[BoardViewColumn] = []
    from src.api.v1.tasks import _summarize  # avoid circular at module level

    for col in board_resp.columns:
        rows, _ = await task_svc._repo.list_all(
            status=[col.semantic_status],
            tags_any=filt.get("tags_any"),
            priority_min=filt.get("priority_min"),
            assignee_id=UUID(filt["assignee_id"]) if filt.get("assignee_id") else None,
            include_archived=False,
            limit=200,
        )
        summaries: list[TaskSummary] = [await _summarize(task_svc, t) for t in rows]
        columns.append(BoardViewColumn(**col.model_dump(), tasks=summaries))
    return ApiResponse(data=BoardView(board=board_resp, columns=columns))


@router.patch("/boards/{board_id}", response_model=ApiResponse[BoardResponse])
async def update_board(
    board_id: UUID,
    body: BoardUpdate,
    user: AuthUser = Depends(require_writer),
    svc: BoardService = Depends(get_board_service),
):
    fields = body.model_dump(exclude_unset=True)
    try:
        await svc.update_board(board_id, **fields)
    except BoardNotFoundError:
        raise HTTPException(status_code=404)
    return ApiResponse(data=await _board_response(svc, board_id))


@router.delete("/boards/{board_id}", status_code=204)
async def archive_board(
    board_id: UUID,
    user: AuthUser = Depends(require_writer),
    svc: BoardService = Depends(get_board_service),
):
    try:
        await svc.archive_board(board_id)
    except BoardNotFoundError:
        raise HTTPException(status_code=404)


@router.post(
    "/boards/{board_id}/columns",
    response_model=ApiResponse[BoardColumnResponse],
    status_code=201,
)
async def add_column(
    board_id: UUID,
    body: BoardColumnCreate,
    user: AuthUser = Depends(require_writer),
    svc: BoardService = Depends(get_board_service),
):
    try:
        col = await svc.add_column(board_id, **body.model_dump())
    except DuplicateColumnSemanticError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(
        data=BoardColumnResponse(
            id=col.id,
            board_id=col.board_id,
            name=col.name,
            semantic_status=col.semantic_status,
            sort_order=col.sort_order,
            wip_limit=col.wip_limit,
        )
    )


@router.patch(
    "/boards/{board_id}/columns/{column_id}",
    response_model=ApiResponse[BoardColumnResponse],
)
async def update_column(
    board_id: UUID,
    column_id: UUID,
    body: BoardColumnUpdate,
    user: AuthUser = Depends(require_writer),
    svc: BoardService = Depends(get_board_service),
):
    fields = body.model_dump(exclude_unset=True)
    try:
        col = await svc.update_column(board_id, column_id, **fields)
    except DuplicateColumnSemanticError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except BoardNotFoundError:
        raise HTTPException(status_code=404)
    return ApiResponse(
        data=BoardColumnResponse(
            id=col.id,
            board_id=col.board_id,
            name=col.name,
            semantic_status=col.semantic_status,
            sort_order=col.sort_order,
            wip_limit=col.wip_limit,
        )
    )


@router.delete("/boards/{board_id}/columns/{column_id}", status_code=204)
async def remove_column(
    board_id: UUID,
    column_id: UUID,
    user: AuthUser = Depends(require_writer),
    svc: BoardService = Depends(get_board_service),
):
    await svc.remove_column(board_id, column_id)


@router.post("/boards/{board_id}/columns/reorder")
async def reorder_columns(
    board_id: UUID,
    body: dict,
    user: AuthUser = Depends(require_writer),
    svc: BoardService = Depends(get_board_service),
):
    column_ids: list[UUID] = [UUID(x) for x in body["column_ids"]]
    for idx, cid in enumerate(column_ids):
        await svc.update_column(board_id, cid, sort_order=idx)
    return ApiResponse(data={"ok": True})


async def _resolve(svc: BoardService, board_id_or_slug: str) -> UUID:
    try:
        return UUID(board_id_or_slug)
    except ValueError:
        pass
    board = await svc._repo.get_by_slug(board_id_or_slug)
    if board is None:
        raise HTTPException(status_code=404)
    return board.id
