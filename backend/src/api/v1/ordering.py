from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.schemas import (
    ApiResponse,
    ConvertToPORequest,
    Meta,
    OrderCommentCreate,
    OrderCommentResponse,
    OrderRequestCreate,
    OrderRequestResponse,
    OrderRequestUpdate,
    PurchaseOrderResponse,
    UrgentQuotaResponse,
)
from src.dependencies import get_ordering_service, get_user_repository, get_wiki_service
from src.domain.people.ports import UserRepository
from src.domain.purchasing.entities import OrderRequest
from src.domain.purchasing.errors import OrderRequestNotFoundError
from src.domain.purchasing.ordering_service import OrderingService
from src.domain.wiki.services import WikiService

router = APIRouter(prefix="/api/v1/ordering", tags=["ordering"])


def _order_link_text(req: OrderRequest) -> str:
    parts = [req.description or "", req.justification or ""]
    return "\n\n".join(p for p in parts if p)


async def _build_requester_name_map(
    requests: list[OrderRequest], user_repo: UserRepository
) -> dict[UUID, str]:
    unique_ids = {r.requester_id for r in requests if r.requester_id is not None}
    name_map: dict[UUID, str] = {}
    for uid in unique_ids:
        record = await user_repo.get_by_id(uid)
        if record is not None:
            name_map[uid] = record.name
    return name_map


def _to_response(
    request: OrderRequest, name_map: dict[UUID, str]
) -> OrderRequestResponse:
    response = OrderRequestResponse.model_validate(request, from_attributes=True)
    response.requester_name = name_map.get(request.requester_id)
    return response


@router.get("/requests")
async def list_requests(
    status: str | None = None,
    requester_id: UUID | None = None,
    limit: int = Query(default=50, le=200),
    service: OrderingService = Depends(get_ordering_service),
    user_repo: UserRepository = Depends(get_user_repository),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[OrderRequestResponse]]:
    requests = await service.list_requests(
        status=status, requester_id=requester_id, limit=limit,
    )
    name_map = await _build_requester_name_map(requests, user_repo)
    return ApiResponse(
        data=[_to_response(r, name_map) for r in requests],
    )


@router.post("/requests", status_code=201)
async def create_request(
    body: OrderRequestCreate,
    service: OrderingService = Depends(get_ordering_service),
    user_repo: UserRepository = Depends(get_user_repository),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[OrderRequestResponse]:
    request = await service.create_request(
        requester_id=user.id,
        description=body.description,
        quantity=body.quantity,
        justification=body.justification,
        urgency=body.urgency,
        part_id=body.part_id,
        supplier_part_id=body.supplier_part_id,
        funding_source_id=body.funding_source_id,
        status=body.status,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    await wiki.sync_links_from_markdown(
        "order", request.id, _order_link_text(request)
    )
    name_map = await _build_requester_name_map([request], user_repo)
    return ApiResponse(data=_to_response(request, name_map))


@router.get("/urgent-quota")
async def get_urgent_quota(
    service: OrderingService = Depends(get_ordering_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[UrgentQuotaResponse]:
    quota = await service.get_urgent_quota(user.id)
    return ApiResponse(data=UrgentQuotaResponse(**quota))


@router.get("/requests/{request_id}")
async def get_request(
    request_id: UUID,
    service: OrderingService = Depends(get_ordering_service),
    user_repo: UserRepository = Depends(get_user_repository),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[OrderRequestResponse]:
    request = await service.get_request(request_id)
    if request is None:
        raise OrderRequestNotFoundError(request_id)
    name_map = await _build_requester_name_map([request], user_repo)
    return ApiResponse(data=_to_response(request, name_map))


@router.patch("/requests/{request_id}")
async def update_request_status(
    request_id: UUID,
    body: OrderRequestUpdate,
    service: OrderingService = Depends(get_ordering_service),
    user_repo: UserRepository = Depends(get_user_repository),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[OrderRequestResponse]:
    request = await service.update_request_status(
        request_id=request_id,
        new_status=body.status,
        user_id=user.id,
        updated_by=str(user.id),
    )
    name_map = await _build_requester_name_map([request], user_repo)
    return ApiResponse(data=_to_response(request, name_map))


@router.post("/requests/{request_id}/comments", status_code=201)
async def add_comment(
    request_id: UUID,
    body: OrderCommentCreate,
    service: OrderingService = Depends(get_ordering_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[OrderCommentResponse]:
    comment = await service.add_comment(
        request_id=request_id,
        user_id=user.id,
        comment=body.comment,
        created_by=str(user.id),
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=OrderCommentResponse.model_validate(comment, from_attributes=True),
    )


@router.get("/requests/{request_id}/comments")
async def get_comments(
    request_id: UUID,
    service: OrderingService = Depends(get_ordering_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[OrderCommentResponse]]:
    comments = await service.get_comments(request_id)
    return ApiResponse(
        data=[
            OrderCommentResponse.model_validate(c, from_attributes=True)
            for c in comments
        ],
    )


@router.post("/requests/{request_id}/convert-to-po", status_code=201)
async def convert_to_po(
    request_id: UUID,
    body: ConvertToPORequest,
    service: OrderingService = Depends(get_ordering_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[PurchaseOrderResponse]:
    po = await service.convert_to_po(
        request_id=request_id,
        supplier_id=body.supplier_id,
        part_id=body.part_id,
        updated_by=str(user.id),
    )
    return ApiResponse(
        data=PurchaseOrderResponse.model_validate(po, from_attributes=True),
    )
