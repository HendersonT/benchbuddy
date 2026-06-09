from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from src.domain.purchasing.entities import OrderComment, OrderRequest


class OrderingRepository(ABC):
    @abstractmethod
    async def get_request(self, request_id: UUID) -> OrderRequest | None: ...

    @abstractmethod
    async def list_requests(
        self,
        status: str | None = None,
        requester_id: UUID | None = None,
        limit: int = 50,
    ) -> list[OrderRequest]: ...

    @abstractmethod
    async def create_request(self, request: OrderRequest) -> OrderRequest: ...

    @abstractmethod
    async def update_request(self, request: OrderRequest) -> OrderRequest: ...

    @abstractmethod
    async def get_comments(self, request_id: UUID) -> list[OrderComment]: ...

    @abstractmethod
    async def add_comment(self, comment: OrderComment) -> OrderComment: ...

    @abstractmethod
    async def get_next_po_sequence(self, year: int) -> int: ...

    @abstractmethod
    async def count_urgent_in_month(
        self, requester_id: UUID, year: int, month: int
    ) -> int:
        """Count this requester's urgent+critical order requests created in the
        given calendar month."""
        ...
