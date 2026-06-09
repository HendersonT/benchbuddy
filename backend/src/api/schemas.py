from __future__ import annotations

import datetime as _dt
from datetime import datetime, time
from decimal import Decimal
from typing import Any, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")


# ---------------------------------------------------------------------------
# Response Envelope
# ---------------------------------------------------------------------------


class Meta(BaseModel):
    total: int | None = None
    cursor: str | None = None
    has_more: bool = False
    page: int | None = None
    page_size: int | None = None


class ApiResponse(BaseModel, Generic[T]):
    data: T
    meta: Meta = Meta()
    errors: list[dict[str, Any]] = []


class ErrorResponse(BaseModel):
    data: None = None
    meta: Meta = Meta()
    errors: list[dict[str, Any]]


# ---------------------------------------------------------------------------
# Part
# ---------------------------------------------------------------------------


class PartCreate(BaseModel):
    ipn: str
    name: str
    description: str = ""
    category_id: UUID | None = None
    units: str = "each"
    cas_number: str | None = None
    reorder_threshold: Decimal = Decimal("0")
    notes: str = ""


class PartUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    category_id: UUID | None = None
    units: str | None = None
    cas_number: str | None = None
    reorder_threshold: Decimal | None = None
    notes: str | None = None


class PartResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ipn: str
    name: str
    description: str
    category_id: UUID | None
    units: str
    cas_number: str | None
    # Response: emit a JSON number (Decimal would serialize as a string and
    # break the frontend's numeric handling). Domain/DB stay exact Decimal;
    # rounding only ever happens here at the display boundary.
    reorder_threshold: float
    notes: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Stock
# ---------------------------------------------------------------------------


class StockItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    part_id: UUID
    quantity: float  # JSON number on the wire (domain/DB stay exact Decimal)
    lot_number: str | None
    expiry_date: datetime | None
    location_id: UUID | None
    status: str
    notes: str
    created_at: datetime


class ReceiveStockRequest(BaseModel):
    quantity: Decimal
    lot_number: str | None = None
    location_id: UUID | None = None


class DeductStockRequest(BaseModel):
    quantity: Decimal
    reason: str
    experiment_id: UUID | None = None


class MoveStockRequest(BaseModel):
    new_location_id: UUID


class StockItemUpdate(BaseModel):
    notes: str | None = None
    status: str | None = None
    lot_number: str | None = None


class AdjustStockRequest(BaseModel):
    new_quantity: Decimal
    reason: str


# ---------------------------------------------------------------------------
# Transaction
# ---------------------------------------------------------------------------


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    stock_item_id: UUID
    transaction_type: str
    quantity: float  # JSON number on the wire (domain/DB stay exact Decimal)
    reason: str
    experiment_id: UUID | None
    performed_by: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Category
# ---------------------------------------------------------------------------


class CategoryCreate(BaseModel):
    name: str
    parent_id: UUID | None = None
    description: str = ""


class CategoryUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class CategoryMergeRequest(BaseModel):
    target_category_id: UUID


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    parent_id: UUID | None
    description: str


class CategoryWithCount(CategoryResponse):
    part_count: int


# ---------------------------------------------------------------------------
# Location
# ---------------------------------------------------------------------------


class LocationCreate(BaseModel):
    name: str
    location_type: str
    parent_id: UUID | None = None
    row: int | None = None
    col: int | None = None
    temperature: str | None = None
    description: str = ""


class LocationUpdate(BaseModel):
    name: str | None = None
    location_type: str | None = None
    parent_id: UUID | None = None
    row: int | None = None
    col: int | None = None
    temperature: str | None = None
    description: str | None = None


class LocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    location_type: str
    parent_id: UUID | None
    row: int | None
    col: int | None
    temperature: str | None
    description: str


# ---------------------------------------------------------------------------
# Supplier
# ---------------------------------------------------------------------------


class SupplierCreate(BaseModel):
    name: str
    description: str = ""
    website: str = ""
    phone: str = ""
    address: str = ""


class SupplierUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    website: str | None = None
    phone: str | None = None
    address: str | None = None


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    website: str
    phone: str
    address: str
    is_archived: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# Purchase Order
# ---------------------------------------------------------------------------


class PurchaseOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    supplier_id: UUID
    reference: str
    order_date: datetime | None
    status: str
    notes: str
    created_at: datetime
    # Aggregates over the PO's lines (populated by the list endpoint).
    total: Decimal | None = None
    line_count: int | None = None


class POLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    purchase_order_id: UUID
    part_id: UUID
    quantity: int
    price: Decimal
    received: int
    notes: str
    # Enrichment from the parts catalog (populated by the PO detail endpoint).
    part_name: str | None = None
    part_ipn: str | None = None


class SupplierPartResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    part_id: UUID
    supplier_id: UUID
    sku: str
    manufacturer: str
    mpn: str
    price: Decimal
    pack_size: str
    note: str


# ---------------------------------------------------------------------------
# Primer
# ---------------------------------------------------------------------------


class PlasmidCreate(BaseModel):
    name: str
    description: str = ""
    backbone: str = ""
    resistance: str = ""
    insert_description: str = ""
    creator: str = ""
    size_bp: int | None = None
    location_id: UUID | None = None
    tags: list[str] = []


class PlasmidUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    backbone: str | None = None
    resistance: str | None = None
    insert_description: str | None = None
    size_bp: int | None = None
    location_id: UUID | None = None
    tags: list[str] | None = None


class PlasmidResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    backbone: str
    resistance: str
    insert_description: str
    creator: str
    size_bp: int | None
    genbank_filename: str | None
    location_id: UUID | None
    is_archived: bool
    tags: list[str]
    lab_id: str | None = None
    status: str = "unknown"
    created_at: datetime
    updated_at: datetime


class PrimerCreate(BaseModel):
    name: str
    sequence: str = ""
    description: str = ""
    melting_temp: float | None = None
    plasmid_id: UUID | None = None
    direction: str | None = None
    purpose: str = ""


class PrimerUpdate(BaseModel):
    name: str | None = None
    sequence: str | None = None
    description: str | None = None
    melting_temp: float | None = None
    plasmid_id: UUID | None = None
    direction: str | None = None
    purpose: str | None = None


class PrimerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    sequence: str
    description: str
    melting_temp: float | None
    plasmid_id: UUID | None
    direction: str | None
    purpose: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


class RecentTransaction(BaseModel):
    id: UUID
    stock_item_id: UUID
    transaction_type: str
    quantity: float  # JSON number on the wire (domain/DB stay exact Decimal)
    reason: str
    performed_by: str
    created_at: datetime
    part_name: str
    part_ipn: str


class LowStockPart(BaseModel):
    id: UUID
    ipn: str
    name: str
    units: str
    # JSON numbers on the wire (domain/DB stay exact Decimal)
    reorder_threshold: float
    current_stock: float


class DashboardSummary(BaseModel):
    total_parts: int
    total_stock_items: int
    pending_po_count: int
    recent_transactions: list[RecentTransaction]
    low_stock_parts: list[LowStockPart]


# ---------------------------------------------------------------------------
# Experiment
# ---------------------------------------------------------------------------


class ExperimentCreate(BaseModel):
    title: str
    experimenter: str
    protocol_version_id: UUID | None = None
    project_id: UUID | None = None
    notes: str = ""
    tags: list[str] = []


class ExperimentUpdate(BaseModel):
    title: str | None = None
    notes: str | None = None
    tags: list[str] | None = None
    status: str | None = None


class ExperimentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    date: datetime
    experimenter: str
    protocol_version_id: UUID | None
    project_id: UUID | None
    status: str
    notes: str
    tags: list[str]
    created_at: datetime
    updated_at: datetime


class ExperimentMaterialCreate(BaseModel):
    part_id: UUID
    stock_item_id: UUID | None = None
    planned_quantity: float = 0
    actual_quantity: float = 0
    unit: str = "each"
    lot_number: str | None = None
    notes: str = ""


class ExperimentMaterialUpdate(BaseModel):
    planned_quantity: float | None = None
    actual_quantity: float | None = None
    unit: str | None = None
    lot_number: str | None = None
    notes: str | None = None


class ExperimentMaterialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    experiment_id: UUID
    part_id: UUID
    stock_item_id: UUID | None
    planned_quantity: float
    actual_quantity: float
    unit: str
    lot_number: str | None
    notes: str
    created_at: datetime


class ExperimentResultCreate(BaseModel):
    result_type: str
    title: str
    description: str = ""
    file_path: str | None = None
    data: dict | None = None


class ExperimentResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    experiment_id: UUID
    result_type: str
    title: str
    description: str
    file_path: str | None
    data: dict | None
    created_at: datetime


# ---------------------------------------------------------------------------
# Protocol
# ---------------------------------------------------------------------------


class ProtocolStepInput(BaseModel):
    title: str
    description: str = ""
    step_order: int = 0
    duration_minutes: int | None = None
    warnings: str = ""
    expected_materials: list[dict] = []
    expected_equipment: list[str] = []


class ProtocolCreate(BaseModel):
    name: str
    description: str = ""
    category: str = "general"
    steps: list[ProtocolStepInput] = []


class ProtocolUpdateRequest(BaseModel):
    changelog: str = ""
    steps: list[ProtocolStepInput] = []


class ProtocolResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    category: str
    author: str
    is_archived: bool
    current_version: int
    created_at: datetime
    updated_at: datetime


class ProtocolVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    protocol_id: UUID
    version: int
    changelog: str
    created_by: str
    created_at: datetime


class ProtocolStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    protocol_version_id: UUID
    step_order: int
    title: str
    description: str
    duration_minutes: int | None
    warnings: str
    expected_materials: list[dict]
    expected_equipment: list[str]


class ProtocolDetailResponse(BaseModel):
    protocol: ProtocolResponse
    version: ProtocolVersionResponse
    steps: list[ProtocolStepResponse]


# ---------------------------------------------------------------------------
# Chore
# ---------------------------------------------------------------------------


class ChoreCreate(BaseModel):
    name: str
    description: str = ""
    category: str
    frequency: str
    custom_interval_days: int | None = None
    rotation: list[str] = []


class ChoreUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    category: str | None = None
    frequency: str | None = None
    custom_interval_days: int | None = None
    rotation: list[str] | None = None
    is_active: bool | None = None


class ChoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    category: str
    frequency: str
    custom_interval_days: int | None
    rotation: list[str]
    current_assignee_index: int
    is_active: bool
    last_completed_at: datetime | None
    last_completed_by: str | None
    created_at: datetime
    updated_at: datetime


class ChoreCompleteRequest(BaseModel):
    person: str
    notes: str = ""


class ChoreCompletionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    chore_id: UUID
    completed_by: str
    completed_at: datetime
    notes: str


class ChoreDashboardResponse(BaseModel):
    due: list[ChoreResponse]
    upcoming: list[ChoreResponse]


# ---------------------------------------------------------------------------
# Equipment
# ---------------------------------------------------------------------------


class EquipmentCreate(BaseModel):
    name: str
    model: str
    manufacturer: str
    serial_number: str | None = None
    location_id: UUID | None = None
    notes: str = ""


class EquipmentUpdate(BaseModel):
    name: str | None = None
    model: str | None = None
    manufacturer: str | None = None
    serial_number: str | None = None
    location_id: UUID | None = None
    status: str | None = None
    notes: str | None = None


class EquipmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    model: str
    serial_number: str | None
    manufacturer: str
    location_id: UUID | None
    status: str
    purchase_date: datetime | None
    warranty_expiry: datetime | None
    certification_expiry: datetime | None
    notes: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class MaintenanceLogCreate(BaseModel):
    maintenance_type: str
    description: str
    performed_by: str
    next_due: datetime | None = None
    cost: float | None = None
    notes: str = ""


class MaintenanceLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    equipment_id: UUID
    maintenance_type: str
    description: str
    performed_by: str
    performed_at: datetime
    next_due: datetime | None
    cost: float | None
    notes: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Agent — log-experiment
# ---------------------------------------------------------------------------


class AgentMaterialInput(BaseModel):
    part_name: str
    quantity: float
    unit: str = "each"


class AgentLogExperimentRequest(BaseModel):
    title: str
    date: str | None = None  # ISO date string, defaults to today
    experimenter: str
    protocol_name: str | None = None
    project_name: str | None = None
    materials: list[AgentMaterialInput] = []
    notes: str = ""


class AgentResolvedMaterial(BaseModel):
    part_name: str
    part_id: UUID
    quantity: float
    unit: str


class AgentLogExperimentResponse(BaseModel):
    experiment: ExperimentResponse
    materials: list[AgentResolvedMaterial]


# ---------------------------------------------------------------------------
# Project
# ---------------------------------------------------------------------------


class ProjectCreate(BaseModel):
    name: str
    pi: str = ""
    description: str = ""
    start_date: datetime | None = None
    target_end_date: datetime | None = None
    notes: str = ""


class ProjectUpdate(BaseModel):
    name: str | None = None
    pi: str | None = None
    description: str | None = None
    status: str | None = None
    start_date: datetime | None = None
    target_end_date: datetime | None = None
    notes: str | None = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    status: str
    pi: str
    start_date: datetime | None
    target_end_date: datetime | None
    actual_end_date: datetime | None
    notes: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class MilestoneCreate(BaseModel):
    title: str
    description: str = ""
    due_date: datetime | None = None
    sort_order: int = 0
    dependencies: list[str] = []
    assigned_to: str = ""
    notes: str = ""


class MilestoneUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: str | None = None
    due_date: datetime | None = None
    sort_order: int | None = None
    dependencies: list[str] | None = None
    assigned_to: str | None = None
    notes: str | None = None


class MilestoneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    title: str
    description: str
    status: str
    due_date: datetime | None
    completed_date: datetime | None
    sort_order: int
    dependencies: list[str]
    assigned_to: str
    notes: str
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Budget / Funding
# ---------------------------------------------------------------------------


class FundingSourceCreate(BaseModel):
    name: str
    total_amount: float
    start_date: datetime | None = None
    end_date: datetime | None = None
    notes: str = ""


class FundingSourceUpdate(BaseModel):
    name: str | None = None
    total_amount: float | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    status: str | None = None
    notes: str | None = None


class FundingSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    total_amount: float
    start_date: datetime | None
    end_date: datetime | None
    status: str
    notes: str
    created_at: datetime
    updated_at: datetime


class BudgetAllocationCreate(BaseModel):
    category: str
    amount: float
    period: str


class BudgetAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    funding_source_id: UUID
    category: str
    amount: float
    period: str
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Onboarding
# ---------------------------------------------------------------------------


class ChecklistItemInput(BaseModel):
    title: str
    description: str = ""
    category: str = "general"
    order_index: int = 0
    estimated_minutes: int = 30
    required: bool = True


class ChecklistCreate(BaseModel):
    name: str
    role: str
    description: str = ""
    items: list[ChecklistItemInput] = []


class ChecklistResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    role: str
    description: str
    created_at: datetime
    updated_at: datetime


class ChecklistItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    checklist_id: UUID
    title: str
    description: str
    category: str
    order_index: int
    estimated_minutes: int
    required: bool
    created_at: datetime


class AssignmentCreate(BaseModel):
    checklist_id: UUID
    user_id: UUID
    assigned_by: str = ""
    due_date: datetime | None = None


class AssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    checklist_id: UUID
    user_id: UUID
    assigned_by: str
    assigned_at: datetime
    due_date: datetime | None
    completed_at: datetime | None
    status: str
    created_at: datetime
    updated_at: datetime


class AssignmentProgressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    assignment_id: UUID
    item_id: UUID
    completed_at: datetime | None
    completed_by: str
    notes: str
    verified_by: str | None
    created_at: datetime


class CompleteItemRequest(BaseModel):
    notes: str = ""


class VerifyItemRequest(BaseModel):
    pass


class ChecklistDetailResponse(BaseModel):
    checklist: ChecklistResponse
    items: list[ChecklistItemResponse]


class AssignmentDetailResponse(BaseModel):
    assignment: AssignmentResponse
    progress: list[AssignmentProgressResponse]


# ---------------------------------------------------------------------------
# Ordering
# ---------------------------------------------------------------------------


class TelegramStatusResponse(BaseModel):
    bound: bool
    bot_username: str | None
    bot_link: str | None  # https://t.me/<username> or None when bot not configured


class TelegramBindCodeResponse(BaseModel):
    code: str
    expires_at: datetime
    deeplink: str | None  # https://t.me/<bot>?start=<code> when bot username known


class OrderRequestCreate(BaseModel):
    description: str
    quantity: float
    justification: str = ""
    urgency: str = "routine"
    part_id: UUID | None = None
    supplier_part_id: UUID | None = None
    funding_source_id: UUID | None = None
    status: str = "submitted"


class OrderRequestUpdate(BaseModel):
    status: str


class OrderRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    requester_id: UUID
    requester_name: str | None = None
    part_id: UUID | None
    supplier_part_id: UUID | None
    description: str
    quantity: float
    justification: str
    urgency: str
    funding_source_id: UUID | None
    status: str
    purchase_order_id: UUID | None
    created_at: datetime
    updated_at: datetime


class UrgentQuotaResponse(BaseModel):
    limit: int
    used: int
    remaining: int
    resets_on: str  # ISO date (first of next calendar month)


class OrderCommentCreate(BaseModel):
    comment: str


class OrderCommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    request_id: UUID
    user_id: UUID
    comment: str
    created_at: datetime


class ConvertToPORequest(BaseModel):
    supplier_id: UUID
    part_id: UUID


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    type: str
    title: str
    message: str
    channel: str
    related_entity_type: str | None
    related_entity_id: UUID | None
    sent_at: datetime
    read_at: datetime | None
    is_read: bool
    created_at: datetime


class NotificationPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    preferences: dict[str, dict[str, bool]]
    quiet_hours_start: str | None  # "HH:MM" format
    quiet_hours_end: str | None    # "HH:MM" format


class NotificationPreferenceUpdate(BaseModel):
    preferences: dict[str, dict[str, bool]] | None = None
    quiet_hours_start: time | None = None  # parsed from "HH:MM" or null to clear
    quiet_hours_end: time | None = None    # parsed from "HH:MM" or null to clear

    @field_validator("quiet_hours_start", "quiet_hours_end", mode="before")
    @classmethod
    def _parse_quiet_time(cls, v: object) -> time | None:
        """Accept None (clears the field) or a valid 'HH:MM' string.

        Rejects empty strings, non-numeric parts, and out-of-range values
        so the API returns 422 rather than an uncaught 500 ValueError.
        """
        if v is None:
            return None
        if not isinstance(v, str):
            raise ValueError("must be a string in HH:MM format or null")
        parts = v.split(":")
        if len(parts) != 2:
            raise ValueError("time must be in HH:MM format")
        h_str, m_str = parts
        try:
            h = int(h_str)
            m = int(m_str)
        except ValueError:
            raise ValueError("time hours and minutes must be numeric")
        try:
            return time(h, m)
        except ValueError:
            raise ValueError(f"invalid time '{v}': hours must be 0-23, minutes 0-59")


class NotificationListResponse(BaseModel):
    notifications: list[NotificationResponse]
    unread_count: int


class NotificationTestCreate(BaseModel):
    type: str = "system"
    title: str = "Test notification"
    message: str = "This is a test notification from BenchBuddy."
    related_entity_type: str | None = None
    related_entity_id: UUID | None = None


# ---------------------------------------------------------------------------
# Reference
# ---------------------------------------------------------------------------


class ReferenceCreate(BaseModel):
    title: str
    authors: str = ""
    year: int | None = None
    journal: str = ""
    doi: str = ""
    pubmed_id: str = ""
    abstract: str = ""
    reference_type: str = "paper"
    url: str = ""
    notes: str = ""
    tags: list[str] = []


class ReferenceUpdate(BaseModel):
    title: str | None = None
    authors: str | None = None
    year: int | None = None
    journal: str | None = None
    doi: str | None = None
    pubmed_id: str | None = None
    abstract: str | None = None
    reference_type: str | None = None
    url: str | None = None
    notes: str | None = None
    tags: list[str] | None = None


class ReferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    authors: str
    year: int | None
    journal: str
    doi: str
    pubmed_id: str
    abstract: str
    reference_type: str
    url: str
    notes: str
    tags: list[str]
    is_archived: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Collection
# ---------------------------------------------------------------------------


class CollectionCreate(BaseModel):
    name: str
    description: str = ""


class CollectionUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class CollectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    reference_count: int = 0


class CollectionDetailResponse(BaseModel):
    collection: CollectionResponse
    references: list[ReferenceResponse]


# ---------------------------------------------------------------------------
# Lab File
# ---------------------------------------------------------------------------


class LabFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    storage_path: str
    file_size: int
    mime_type: str
    description: str
    folder_id: UUID | None
    tags: list[str]
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class FileUpdate(BaseModel):
    description: str | None = None
    tags: list[str] | None = None


class FileMoveRequest(BaseModel):
    folder_id: UUID | None = None


# ---------------------------------------------------------------------------
# Folder
# ---------------------------------------------------------------------------


class FolderCreate(BaseModel):
    name: str
    parent_id: UUID | None = None
    description: str = ""


class FolderUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class FolderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    parent_id: UUID | None
    description: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class FolderContentsResponse(BaseModel):
    folder: FolderResponse
    subfolders: list[FolderResponse]
    files: list[LabFileResponse]
    breadcrumbs: list[FolderResponse]


# ---------------------------------------------------------------------------
# Journal
# ---------------------------------------------------------------------------


class JournalEntryCreate(BaseModel):
    title: str
    content: str = ""
    date: _dt.date | None = None
    author_id: UUID | None = None
    project_id: UUID | None = None
    tags: list[str] = []
    status: str = "draft"


class JournalEntryUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    date: _dt.date | None = None
    project_id: UUID | None = None
    tags: list[str] | None = None
    status: str | None = None


class JournalEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    author_id: UUID
    author_name: str | None = None
    date: _dt.date
    title: str
    content: str
    tags: list[str]
    status: str
    project_id: UUID | None
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class JournalLinkCreate(BaseModel):
    entity_type: str
    entity_id: UUID
    label: str = ""


class JournalLinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    journal_entry_id: UUID
    entity_type: str
    entity_id: UUID
    label: str
    created_at: datetime


class DailyActivityResponse(BaseModel):
    chore_completions: list[dict] = []
    experiments: list[dict] = []


class JournalEntryDetailResponse(JournalEntryResponse):
    links: list[JournalLinkResponse] = []
    auto_activity: DailyActivityResponse = DailyActivityResponse()


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------


class CalendarEventCreate(BaseModel):
    title: str
    start_at: datetime
    end_at: datetime | None = None
    all_day: bool = False
    event_type: str = "general"
    description: str = ""
    notes: str = ""
    tags: list[str] = []
    owner: str = ""
    attendees: list[str] = []
    project_id: UUID | None = None
    experiment_id: UUID | None = None
    milestone_id: UUID | None = None
    location_id: UUID | None = None


class CalendarEventUpdate(BaseModel):
    title: str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    all_day: bool | None = None
    event_type: str | None = None
    description: str | None = None
    notes: str | None = None
    tags: list[str] | None = None
    owner: str | None = None
    attendees: list[str] | None = None
    project_id: UUID | None = None
    experiment_id: UUID | None = None
    milestone_id: UUID | None = None
    location_id: UUID | None = None
    is_cancelled: bool | None = None


class CalendarEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str
    notes: str
    start_at: datetime
    end_at: datetime | None
    all_day: bool
    event_type: str
    tags: list[str]
    owner: str
    attendees: list[str]
    project_id: UUID | None
    experiment_id: UUID | None
    milestone_id: UUID | None
    location_id: UUID | None
    is_cancelled: bool
    created_at: datetime
    updated_at: datetime


class CalendarOccurrenceResponse(BaseModel):
    """Unified item for the calendar grid — native event OR derived occurrence."""

    id: str
    title: str
    start_at: datetime
    end_at: datetime | None
    all_day: bool
    event_type: str
    source: str
    source_id: UUID | None = None
    tags: list[str] = []
    owner: str = ""
    attendees: list[str] = []
    description: str = ""
    project_id: UUID | None = None
    experiment_id: UUID | None = None
    milestone_id: UUID | None = None
    location_id: UUID | None = None
    is_cancelled: bool = False


# ---------------------------------------------------------------------------
# Admin · System monitoring
# ---------------------------------------------------------------------------


class HostMetricsOut(BaseModel):
    cpu_percent: float | None = None
    load_1: float | None = None
    mem_total_bytes: int | None = None
    mem_used_bytes: int | None = None
    mem_cached_bytes: int | None = None
    swap_used_bytes: int | None = None
    disk_total_bytes: int | None = None
    disk_used_bytes: int | None = None


class ContainerMetricsOut(BaseModel):
    container_name: str
    cpu_percent: float | None = None
    mem_used_bytes: int | None = None
    mem_limit_bytes: int | None = None


class StorageBreakdownOut(BaseModel):
    buckets: dict[str, int]


class TableSizeOut(BaseModel):
    name: str
    size_bytes: int
    row_estimate: int


class AdminSystemLive(BaseModel):
    sampled_at: datetime
    host: HostMetricsOut
    containers: list[ContainerMetricsOut]
    storage: StorageBreakdownOut
    top_tables: list[TableSizeOut]


class AdminSystemHistory(BaseModel):
    window: str
    interval_seconds: int
    series: list[dict]


class AdminSystemStorage(BaseModel):
    disk_total_bytes: int
    disk_used_bytes: int
    disk_free_bytes: int
    breakdown: StorageBreakdownOut
    top_tables: list[TableSizeOut]


class AdminSystemStatus(BaseModel):
    running: bool
    last_sample_at: datetime | None
    sample_count: int
    retention_days: int
    reader_errors: dict[str, str]


# ---------------------------------------------------------------------------
# Tasks (Phase 5)
# ---------------------------------------------------------------------------


class TaskAttachmentRef(BaseModel):
    entity_type: Literal[
        "plasmid",
        "part",
        "protocol",
        "person",
        "project",
        "experiment",
        "journal",
        "file",
        "equipment",
        "supplier",
        "primer",
        "location",
        "reference",
        "collection",
        "order",
        "purchase_order",
        "chore",
        "checklist",
        "calendar_event",
        "task",
    ]
    entity_id: UUID


class TaskAttachmentResponse(BaseModel):
    id: UUID
    entity_type: str
    entity_id: UUID
    attached_at: datetime


class TaskAssigneeResponse(BaseModel):
    user_id: UUID
    assigned_at: datetime


class TaskCommentCreate(BaseModel):
    body: str


class TaskCommentUpdate(BaseModel):
    body: str


class TaskCommentResponse(BaseModel):
    id: UUID
    task_id: UUID
    author_id: UUID
    body: str
    created_at: datetime
    updated_at: datetime


class TaskCreate(BaseModel):
    title: str
    description: str = ""
    status: str = "todo"
    priority: int = Field(3, ge=1, le=5)
    due_date: datetime | None = None
    start_date: datetime | None = None
    parent_task_id: UUID | None = None
    recurrence_kind: str = "none"
    recurrence_interval_days: int | None = None
    recurrence_until: datetime | None = None
    rotation_user_ids: list[UUID] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    assignees: list[UUID] = Field(default_factory=list)
    attachments: list[TaskAttachmentRef] = Field(default_factory=list)


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    priority: int | None = Field(None, ge=1, le=5)
    due_date: datetime | None = None
    start_date: datetime | None = None
    parent_task_id: UUID | None = None
    recurrence_kind: str | None = None
    recurrence_interval_days: int | None = None
    recurrence_until: datetime | None = None
    rotation_user_ids: list[UUID] | None = None
    tags: list[str] | None = None
    sort_order: int | None = None


class TaskStatusChange(BaseModel):
    status: str


class TaskSummary(BaseModel):
    id: UUID
    title: str
    status: str
    priority: int
    due_date: datetime | None
    completed_at: datetime | None
    parent_task_id: UUID | None
    sort_order: int
    tags: list[str]
    assignee_ids: list[UUID]
    attachment_count: int
    comment_count: int
    has_subtasks: bool


class TaskDetail(TaskSummary):
    description: str
    start_date: datetime | None
    recurrence_kind: str
    recurrence_interval_days: int | None
    recurrence_until: datetime | None
    rotation_user_ids: list[UUID]
    current_rotation_index: int
    is_archived: bool
    spawned_from_task_id: UUID | None
    last_completed_at: datetime | None
    last_completed_by: str | None
    attachments: list[TaskAttachmentResponse]
    assignees: list[TaskAssigneeResponse]
    sub_tasks: list[TaskSummary]
    recent_comments: list[TaskCommentResponse]
    created_at: datetime
    updated_at: datetime


class TaskCompleteWarning(BaseModel):
    code: str
    message: str


class TaskCompleteResponse(BaseModel):
    task: TaskSummary
    spawned: TaskSummary | None
    warnings: list[TaskCompleteWarning]


class MyTaskSummary(BaseModel):
    due_today: list[TaskSummary]
    overdue: list[TaskSummary]
    in_progress: list[TaskSummary]
    this_week: list[TaskSummary]


# ---- Boards ----


class BoardColumnCreate(BaseModel):
    name: str
    semantic_status: str
    sort_order: int = 0
    wip_limit: int | None = None


class BoardColumnUpdate(BaseModel):
    name: str | None = None
    semantic_status: str | None = None
    sort_order: int | None = None
    wip_limit: int | None = None


class BoardColumnResponse(BaseModel):
    id: UUID
    board_id: UUID
    name: str
    semantic_status: str
    sort_order: int
    wip_limit: int | None


class BoardCreate(BaseModel):
    name: str
    slug: str | None = None
    description: str = ""
    filter_json: dict = Field(default_factory=dict)
    columns: list[BoardColumnCreate]


class BoardUpdate(BaseModel):
    name: str | None = None
    slug: str | None = None
    description: str | None = None
    filter_json: dict | None = None


class BoardResponse(BaseModel):
    id: UUID
    name: str
    slug: str | None
    description: str
    owner_id: UUID | None
    filter_json: dict
    is_archived: bool
    columns: list[BoardColumnResponse]


class BoardViewColumn(BoardColumnResponse):
    tasks: list[TaskSummary]


class BoardView(BaseModel):
    board: BoardResponse
    columns: list[BoardViewColumn]


# ---- Agent ----


class AgentLogTaskAttachment(BaseModel):
    type: str
    name: str


class AgentLogTaskRequest(BaseModel):
    title: str
    description: str = ""
    due_date: datetime | None = None
    priority: int = Field(3, ge=1, le=5)
    assignees: list[str] = Field(default_factory=list)  # usernames or names
    attachments: list[AgentLogTaskAttachment] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class AgentLogTaskUnresolved(BaseModel):
    attachments: list[AgentLogTaskAttachment] = Field(default_factory=list)


class AgentLogTaskResponse(BaseModel):
    task: TaskSummary
    unresolved: AgentLogTaskUnresolved
