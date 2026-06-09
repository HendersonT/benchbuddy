from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from src.domain.calendar.errors import (
    CalendarEventNotFoundError,
    InvalidCalendarRangeError,
)
from src.domain.experiments.errors import (
    ExperimentNotFoundError,
    InvalidExperimentStateError,
    MaterialNotFoundError,
)
from src.domain.inventory.errors import (
    CategoryNotEmptyError,
    CategoryNotFoundError,
    InsufficientStockError,
    LocationNotFoundError,
    PartNotFoundError,
    StockItemNotFoundError,
)
from src.domain.operations.errors import (
    ChoreNotFoundError,
    EquipmentNotFoundError,
)
from src.domain.plasmids.errors import (
    PlasmidNotFoundError,
    PrimerNotFoundError,
)
from src.domain.protocols.errors import (
    ProtocolNotFoundError,
    ProtocolVersionNotFoundError,
)
from src.domain.projects.errors import (
    InvalidMilestoneDependencyError,
    MilestoneNotFoundError,
    ProjectHasPendingMilestonesError,
    ProjectNotFoundError,
)
from src.domain.onboarding.errors import (
    AssignmentNotFoundError,
    ChecklistNotFoundError,
    ItemAlreadyCompletedError,
    ItemNotFoundError,
    SelfVerificationError,
)
from src.domain.journal.errors import (
    DuplicateJournalLinkError,
    JournalEntryNotFoundError,
    JournalLinkNotFoundError,
)
from src.domain.purchasing.errors import (
    DuplicatePOError,
    FundingSourceNotFoundError,
    InvalidOrderStatusTransitionError,
    OrderRequestNotFoundError,
    PurchaseOrderNotFoundError,
    SupplierNotFoundError,
    UrgentQuotaExceededError,
)


def register_error_handlers(app: FastAPI) -> None:
    """Register domain exception handlers that return structured error responses."""

    @app.exception_handler(PartNotFoundError)
    async def part_not_found(request: Request, exc: PartNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "PART_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(StockItemNotFoundError)
    async def stock_item_not_found(
        request: Request, exc: StockItemNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "STOCK_ITEM_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(LocationNotFoundError)
    async def location_not_found(
        request: Request, exc: LocationNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "LOCATION_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(CategoryNotFoundError)
    async def category_not_found(
        request: Request, exc: CategoryNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "CATEGORY_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(CategoryNotEmptyError)
    async def category_not_empty(
        request: Request, exc: CategoryNotEmptyError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "CATEGORY_NOT_EMPTY", "message": str(exc)}],
            },
        )

    @app.exception_handler(SupplierNotFoundError)
    async def supplier_not_found(
        request: Request, exc: SupplierNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "SUPPLIER_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(PurchaseOrderNotFoundError)
    async def po_not_found(
        request: Request, exc: PurchaseOrderNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "PO_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(InsufficientStockError)
    async def insufficient_stock(
        request: Request, exc: InsufficientStockError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "INSUFFICIENT_STOCK", "message": str(exc)}],
            },
        )

    @app.exception_handler(DuplicatePOError)
    async def duplicate_po(request: Request, exc: DuplicatePOError) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "DUPLICATE_PO", "message": str(exc)}],
            },
        )

    @app.exception_handler(ExperimentNotFoundError)
    async def experiment_not_found(
        request: Request, exc: ExperimentNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "EXPERIMENT_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(InvalidExperimentStateError)
    async def invalid_experiment_state(
        request: Request, exc: InvalidExperimentStateError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "INVALID_EXPERIMENT_STATE", "message": str(exc)}],
            },
        )

    @app.exception_handler(ProtocolNotFoundError)
    async def protocol_not_found(
        request: Request, exc: ProtocolNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "PROTOCOL_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(ProtocolVersionNotFoundError)
    async def protocol_version_not_found(
        request: Request, exc: ProtocolVersionNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "PROTOCOL_VERSION_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(ChoreNotFoundError)
    async def chore_not_found(
        request: Request, exc: ChoreNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "CHORE_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(EquipmentNotFoundError)
    async def equipment_not_found(
        request: Request, exc: EquipmentNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "EQUIPMENT_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(PlasmidNotFoundError)
    async def plasmid_not_found(
        request: Request, exc: PlasmidNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "PLASMID_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(PrimerNotFoundError)
    async def primer_not_found(
        request: Request, exc: PrimerNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "PRIMER_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(MaterialNotFoundError)
    async def material_not_found(
        request: Request, exc: MaterialNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "MATERIAL_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(ProjectNotFoundError)
    async def project_not_found(
        request: Request, exc: ProjectNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "PROJECT_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(MilestoneNotFoundError)
    async def milestone_not_found(
        request: Request, exc: MilestoneNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "MILESTONE_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(ProjectHasPendingMilestonesError)
    async def project_has_pending_milestones(
        request: Request, exc: ProjectHasPendingMilestonesError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "data": None,
                "meta": {},
                "errors": [
                    {
                        "code": "PROJECT_HAS_PENDING_MILESTONES",
                        "message": str(exc),
                        "pending_milestone_ids": [str(mid) for mid in exc.pending_ids],
                    }
                ],
            },
        )

    @app.exception_handler(InvalidMilestoneDependencyError)
    async def invalid_milestone_dependency(
        request: Request, exc: InvalidMilestoneDependencyError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "INVALID_MILESTONE_DEPENDENCY", "message": str(exc)}],
            },
        )

    @app.exception_handler(FundingSourceNotFoundError)
    async def funding_source_not_found(
        request: Request, exc: FundingSourceNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "FUNDING_SOURCE_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(ChecklistNotFoundError)
    async def checklist_not_found(
        request: Request, exc: ChecklistNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "CHECKLIST_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(AssignmentNotFoundError)
    async def assignment_not_found(
        request: Request, exc: AssignmentNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "ASSIGNMENT_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(ItemNotFoundError)
    async def item_not_found(
        request: Request, exc: ItemNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "ITEM_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(ItemAlreadyCompletedError)
    async def item_already_completed(
        request: Request, exc: ItemAlreadyCompletedError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "ITEM_ALREADY_COMPLETED", "message": str(exc)}],
            },
        )

    @app.exception_handler(SelfVerificationError)
    async def self_verification(
        request: Request, exc: SelfVerificationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "SELF_VERIFICATION_NOT_ALLOWED", "message": str(exc)}],
            },
        )

    @app.exception_handler(OrderRequestNotFoundError)
    async def order_request_not_found(
        request: Request, exc: OrderRequestNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "ORDER_REQUEST_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(InvalidOrderStatusTransitionError)
    async def invalid_order_status(
        request: Request, exc: InvalidOrderStatusTransitionError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "INVALID_ORDER_STATUS_TRANSITION", "message": str(exc)}],
            },
        )

    @app.exception_handler(UrgentQuotaExceededError)
    async def urgent_quota_exceeded(
        request: Request, exc: UrgentQuotaExceededError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "data": None,
                "meta": {},
                "errors": [
                    {
                        "code": "URGENT_QUOTA_EXCEEDED",
                        "message": (
                            f"You've used all {exc.limit} urgent/critical order "
                            f"requests for this month ({exc.used} of {exc.limit}). "
                            f"Submit as routine or wait until next month."
                        ),
                        "used": exc.used,
                        "limit": exc.limit,
                    }
                ],
            },
        )

    @app.exception_handler(JournalEntryNotFoundError)
    async def journal_entry_not_found(
        request: Request, exc: JournalEntryNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "JOURNAL_ENTRY_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(JournalLinkNotFoundError)
    async def journal_link_not_found(
        request: Request, exc: JournalLinkNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "JOURNAL_LINK_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(DuplicateJournalLinkError)
    async def duplicate_journal_link(
        request: Request, exc: DuplicateJournalLinkError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "DUPLICATE_JOURNAL_LINK", "message": str(exc)}],
            },
        )

    @app.exception_handler(CalendarEventNotFoundError)
    async def calendar_event_not_found(
        request: Request, exc: CalendarEventNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "CALENDAR_EVENT_NOT_FOUND", "message": str(exc)}],
            },
        )

    @app.exception_handler(InvalidCalendarRangeError)
    async def invalid_calendar_range(
        request: Request, exc: InvalidCalendarRangeError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "data": None,
                "meta": {},
                "errors": [{"code": "INVALID_CALENDAR_RANGE", "message": str(exc)}],
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        import logging
        logging.getLogger("benchbuddy").exception("Unhandled exception")
        return JSONResponse(
            status_code=500,
            content={
                "data": None,
                "meta": {"total": None, "cursor": None, "has_more": False},
                "errors": [{"code": "INTERNAL_ERROR", "message": "An unexpected error occurred."}],
            },
        )
