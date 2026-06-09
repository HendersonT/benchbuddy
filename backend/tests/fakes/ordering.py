from __future__ import annotations

from uuid import UUID

from src.domain.purchasing.entities import OrderComment, OrderRequest
from src.domain.purchasing.ordering_ports import OrderingRepository


class InMemoryOrderingRepository(OrderingRepository):
    def __init__(self):
        self.requests: dict[UUID, OrderRequest] = {}
        self.comments: dict[UUID, OrderComment] = {}
        self._po_sequences: dict[int, int] = {}  # year -> last used sequence

    async def get_request(self, request_id: UUID) -> OrderRequest | None:
        return self.requests.get(request_id)

    async def list_requests(
        self,
        status: str | None = None,
        requester_id: UUID | None = None,
        limit: int = 50,
    ) -> list[OrderRequest]:
        result = list(self.requests.values())
        if status is not None:
            result = [r for r in result if r.status == status]
        if requester_id is not None:
            result = [r for r in result if r.requester_id == requester_id]
        return result[:limit]

    async def create_request(self, request: OrderRequest) -> OrderRequest:
        self.requests[request.id] = request
        return request

    async def update_request(self, request: OrderRequest) -> OrderRequest:
        self.requests[request.id] = request
        return request

    async def get_comments(self, request_id: UUID) -> list[OrderComment]:
        return [c for c in self.comments.values() if c.request_id == request_id]

    async def add_comment(self, comment: OrderComment) -> OrderComment:
        self.comments[comment.id] = comment
        return comment

    async def get_next_po_sequence(self, year: int) -> int:
        current = self._po_sequences.get(year, 0)
        next_seq = current + 1
        self._po_sequences[year] = next_seq
        return next_seq

    async def count_urgent_in_month(
        self, requester_id: UUID, year: int, month: int
    ) -> int:
        count = 0
        for req in self.requests.values():
            if req.requester_id != requester_id:
                continue
            if req.urgency not in ("urgent", "critical"):
                continue
            created = req.created_at
            if created is None:
                continue
            if created.year == year and created.month == month:
                count += 1
        return count
