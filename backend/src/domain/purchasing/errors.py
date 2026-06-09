from __future__ import annotations

from uuid import UUID


class SupplierNotFoundError(Exception):
    def __init__(self, supplier_id: UUID):
        self.supplier_id = supplier_id
        super().__init__(f"Supplier not found: {supplier_id}")


class PurchaseOrderNotFoundError(Exception):
    def __init__(self, po_id: UUID):
        self.po_id = po_id
        super().__init__(f"Purchase order not found: {po_id}")


class DuplicatePOError(Exception):
    def __init__(self, reference: str):
        self.reference = reference
        super().__init__(f"Purchase order already exists: {reference}")


class FundingSourceNotFoundError(Exception):
    def __init__(self, source_id: UUID):
        self.source_id = source_id
        super().__init__(f"Funding source not found: {source_id}")


class OrderRequestNotFoundError(Exception):
    def __init__(self, request_id: UUID):
        self.request_id = request_id
        super().__init__(f"Order request not found: {request_id}")


class UrgentQuotaExceededError(Exception):
    def __init__(self, used: int, limit: int):
        self.used = used
        self.limit = limit
        super().__init__(
            f"Urgent/critical request quota exceeded: {used} of {limit} used "
            f"this calendar month"
        )


class InvalidOrderStatusTransitionError(Exception):
    def __init__(self, request_id: UUID, current_status: str, target_status: str):
        self.request_id = request_id
        self.current_status = current_status
        self.target_status = target_status
        super().__init__(
            f"Cannot transition order request {request_id} "
            f"from '{current_status}' to '{target_status}'"
        )
