from __future__ import annotations

from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

metadata = sa.MetaData()

# ---------------------------------------------------------------------------
# Helper: common audit columns shared by every table
# ---------------------------------------------------------------------------

def _audit_columns() -> list[sa.Column]:
    """Return the standard set of columns present on every entity table."""
    return [
        sa.Column("id", sa.Uuid, primary_key=True, default=uuid4),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("created_by", sa.String, nullable=True),
        sa.Column("updated_by", sa.String, nullable=True),
    ]


# ---------------------------------------------------------------------------
# 1. categories
# ---------------------------------------------------------------------------

categories = sa.Table(
    "categories",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column(
        "parent_id",
        sa.Uuid,
        sa.ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 2. parts
# ---------------------------------------------------------------------------

parts = sa.Table(
    "parts",
    metadata,
    *_audit_columns(),
    sa.Column("ipn", sa.String, nullable=False, unique=True, index=True),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column(
        "category_id",
        sa.Uuid,
        sa.ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("units", sa.String, nullable=False, server_default="each"),
    sa.Column("cas_number", sa.String, nullable=True),
    sa.Column("reorder_threshold", sa.Numeric(16, 6), nullable=False, server_default="0"),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# 3. locations  (defined before stock_items because stock_items FK -> locations)
# ---------------------------------------------------------------------------

locations = sa.Table(
    "locations",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("location_type", sa.String, nullable=False),
    sa.Column(
        "parent_id",
        sa.Uuid,
        sa.ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("row", sa.Integer, nullable=True),
    sa.Column("col", sa.Integer, nullable=True),
    sa.Column("temperature", sa.String, nullable=True),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 4. stock_items
# ---------------------------------------------------------------------------

stock_items = sa.Table(
    "stock_items",
    metadata,
    *_audit_columns(),
    sa.Column(
        "part_id",
        sa.Uuid,
        sa.ForeignKey("parts.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("quantity", sa.Numeric(16, 6), nullable=False, server_default="0"),
    sa.Column("lot_number", sa.String, nullable=True),
    sa.Column("expiry_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column(
        "location_id",
        sa.Uuid,
        sa.ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("status", sa.String, nullable=False, server_default="in_stock"),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 5. stock_transactions
# ---------------------------------------------------------------------------

stock_transactions = sa.Table(
    "stock_transactions",
    metadata,
    *_audit_columns(),
    sa.Column(
        "stock_item_id",
        sa.Uuid,
        sa.ForeignKey("stock_items.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("transaction_type", sa.String, nullable=False),
    sa.Column("quantity", sa.Numeric(16, 6), nullable=False),
    sa.Column("reason", sa.Text, nullable=True, server_default=""),
    sa.Column("experiment_id", sa.Uuid, sa.ForeignKey("experiments.id", ondelete="SET NULL"), nullable=True),
    sa.Column("performed_by", sa.String, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 6. suppliers
# ---------------------------------------------------------------------------

suppliers = sa.Table(
    "suppliers",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False, unique=True),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("website", sa.String, nullable=True, server_default=""),
    sa.Column("phone", sa.String, nullable=True, server_default=""),
    sa.Column("address", sa.Text, nullable=True, server_default=""),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# 7. supplier_parts
# ---------------------------------------------------------------------------

supplier_parts = sa.Table(
    "supplier_parts",
    metadata,
    *_audit_columns(),
    sa.Column(
        "part_id",
        sa.Uuid,
        sa.ForeignKey("parts.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "supplier_id",
        sa.Uuid,
        sa.ForeignKey("suppliers.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("sku", sa.String, nullable=True, server_default=""),
    sa.Column("manufacturer", sa.String, nullable=True, server_default=""),
    sa.Column("mpn", sa.String, nullable=True, server_default=""),
    sa.Column("price", sa.Numeric(12, 2), nullable=True, server_default="0"),
    sa.Column("pack_size", sa.String, nullable=True, server_default="each"),
    sa.Column("note", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 8. purchase_orders
# ---------------------------------------------------------------------------

purchase_orders = sa.Table(
    "purchase_orders",
    metadata,
    *_audit_columns(),
    sa.Column(
        "supplier_id",
        sa.Uuid,
        sa.ForeignKey("suppliers.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("reference", sa.String, nullable=False, unique=True, index=True),
    sa.Column("order_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("status", sa.String, nullable=False, server_default="pending"),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# 9. po_lines
# ---------------------------------------------------------------------------

po_lines = sa.Table(
    "po_lines",
    metadata,
    *_audit_columns(),
    sa.Column(
        "purchase_order_id",
        sa.Uuid,
        sa.ForeignKey("purchase_orders.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "part_id",
        sa.Uuid,
        sa.ForeignKey("parts.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("quantity", sa.Integer, nullable=False, server_default="0"),
    sa.Column("price", sa.Numeric(12, 2), nullable=True, server_default="0"),
    sa.Column("received", sa.Integer, nullable=False, server_default="0"),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 10. users
# ---------------------------------------------------------------------------

users = sa.Table(
    "users",
    metadata,
    *_audit_columns(),
    sa.Column("email", sa.String, nullable=False, unique=True),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("hashed_password", sa.String, nullable=False),
    sa.Column("role", sa.String, nullable=False, server_default="lab_member"),
    sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
    # Optional Telegram chat ID for delivering notifications via the bot.
    # Set when the user binds their account through the /start flow.
    sa.Column("telegram_chat_id", sa.String, nullable=True),
)

# ---------------------------------------------------------------------------
# 10b. refresh_tokens (F-02-06b — rotation + reuse detection)
# ---------------------------------------------------------------------------

refresh_tokens = sa.Table(
    "refresh_tokens",
    metadata,
    sa.Column(
        "jti",
        sa.dialects.postgresql.UUID(as_uuid=True),
        primary_key=True,
    ),
    sa.Column(
        "family_id",
        sa.dialects.postgresql.UUID(as_uuid=True),
        nullable=False,
        index=True,
    ),
    sa.Column(
        "user_id",
        sa.dialects.postgresql.UUID(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "parent_jti",
        sa.dialects.postgresql.UUID(as_uuid=True),
        nullable=True,
    ),
    sa.Column(
        "issued_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    ),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("revoked_reason", sa.Text, nullable=True),
    sa.Index("ix_refresh_tokens_user_revoked", "user_id", "revoked_at"),
)

# ---------------------------------------------------------------------------
# 10c. agent_credentials (F-02-03b — per-agent API keys)
# ---------------------------------------------------------------------------

agent_credentials = sa.Table(
    "agent_credentials",
    metadata,
    sa.Column(
        "id",
        sa.dialects.postgresql.UUID(as_uuid=True),
        primary_key=True,
    ),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("prefix", sa.String(16), nullable=False, unique=True, index=True),
    sa.Column("hashed_key", sa.String, nullable=False),
    sa.Column("created_by", sa.String, nullable=True),
    sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    ),
    sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("revoked_by", sa.String, nullable=True),
)

# ---------------------------------------------------------------------------
# 11. primers
# ---------------------------------------------------------------------------

plasmids = sa.Table(
    "plasmids",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("backbone", sa.String, nullable=True, server_default=""),
    sa.Column("resistance", sa.String, nullable=True, server_default=""),
    sa.Column("insert_description", sa.Text, nullable=True, server_default=""),
    sa.Column("creator", sa.String, nullable=True, server_default=""),
    sa.Column("size_bp", sa.Integer, nullable=True),
    sa.Column("genbank_filename", sa.String, nullable=True),
    sa.Column(
        "location_id",
        sa.Uuid,
        sa.ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
    sa.Column("tags", sa.JSON, nullable=True, server_default="[]"),
    sa.Column("lab_id", sa.String, nullable=True),
    sa.Column("status", sa.String, nullable=False, server_default="unknown"),
)

primers = sa.Table(
    "primers",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("sequence", sa.Text, nullable=False, server_default=""),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("melting_temp", sa.Float, nullable=True),
    sa.Column(
        "plasmid_id",
        sa.Uuid,
        sa.ForeignKey("plasmids.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("direction", sa.String, nullable=True),
    sa.Column("purpose", sa.String, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 12. funding_sources  (purchasing domain)
# ---------------------------------------------------------------------------

funding_sources = sa.Table(
    "funding_sources",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("total_amount", sa.Numeric(12, 2), nullable=False, server_default="0"),
    sa.Column("start_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("end_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("status", sa.String, nullable=False, server_default="active"),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 12. budget_allocations  (purchasing domain)
# ---------------------------------------------------------------------------

budget_allocations = sa.Table(
    "budget_allocations",
    metadata,
    *_audit_columns(),
    sa.Column(
        "funding_source_id",
        sa.Uuid,
        sa.ForeignKey("funding_sources.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("category", sa.String, nullable=False, server_default=""),
    sa.Column("amount", sa.Numeric(12, 2), nullable=False, server_default="0"),
    sa.Column("period", sa.String, nullable=False, server_default=""),
)

# ---------------------------------------------------------------------------
# 13. experiments
# ---------------------------------------------------------------------------

experiments = sa.Table(
    "experiments",
    metadata,
    *_audit_columns(),
    sa.Column("title", sa.String, nullable=False),
    sa.Column("date", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column("experimenter", sa.String, nullable=False, server_default=""),
    sa.Column("protocol_version_id", sa.Uuid, nullable=True),
    sa.Column("project_id", sa.Uuid, nullable=True),
    sa.Column("status", sa.String, nullable=False, server_default="in_progress"),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
    sa.Column("tags", sa.JSON, nullable=True, server_default="[]"),
)

# ---------------------------------------------------------------------------
# 14. experiment_materials
# ---------------------------------------------------------------------------

experiment_materials = sa.Table(
    "experiment_materials",
    metadata,
    *_audit_columns(),
    sa.Column(
        "experiment_id",
        sa.Uuid,
        sa.ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "part_id",
        sa.Uuid,
        sa.ForeignKey("parts.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "stock_item_id",
        sa.Uuid,
        sa.ForeignKey("stock_items.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("planned_quantity", sa.Float, nullable=False, server_default="0"),
    sa.Column("actual_quantity", sa.Float, nullable=False, server_default="0"),
    sa.Column("unit", sa.String, nullable=False, server_default="each"),
    sa.Column("lot_number", sa.String, nullable=True),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 15. experiment_results
# ---------------------------------------------------------------------------

experiment_results = sa.Table(
    "experiment_results",
    metadata,
    *_audit_columns(),
    sa.Column(
        "experiment_id",
        sa.Uuid,
        sa.ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("result_type", sa.String, nullable=False, server_default=""),
    sa.Column("title", sa.String, nullable=False, server_default=""),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("file_path", sa.String, nullable=True),
    sa.Column("data", sa.JSON, nullable=True),
)

# ---------------------------------------------------------------------------
# 16. protocols
# ---------------------------------------------------------------------------

protocols = sa.Table(
    "protocols",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("category", sa.String, nullable=False, server_default="general"),
    sa.Column("author", sa.String, nullable=False, server_default=""),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
    sa.Column("current_version", sa.Integer, nullable=False, server_default="0"),
)

# ---------------------------------------------------------------------------
# 17. protocol_versions
# ---------------------------------------------------------------------------

protocol_versions = sa.Table(
    "protocol_versions",
    metadata,
    *_audit_columns(),
    sa.Column(
        "protocol_id",
        sa.Uuid,
        sa.ForeignKey("protocols.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("version", sa.Integer, nullable=False, server_default="1"),
    sa.Column("changelog", sa.Text, nullable=True, server_default=""),
    # created_by already covered by _audit_columns, but protocols spec has it
    # as a domain field — we reuse the audit column
)

# ---------------------------------------------------------------------------
# 18. protocol_steps
# ---------------------------------------------------------------------------

protocol_steps = sa.Table(
    "protocol_steps",
    metadata,
    *_audit_columns(),
    sa.Column(
        "protocol_version_id",
        sa.Uuid,
        sa.ForeignKey("protocol_versions.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("step_order", sa.Integer, nullable=False, server_default="0"),
    sa.Column("title", sa.String, nullable=False, server_default=""),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("duration_minutes", sa.Integer, nullable=True),
    sa.Column("warnings", sa.Text, nullable=True, server_default=""),
    sa.Column("expected_materials", sa.JSON, nullable=True, server_default="[]"),
    sa.Column("expected_equipment", sa.JSON, nullable=True, server_default="[]"),
)

# ---------------------------------------------------------------------------
# 19. chores
# ---------------------------------------------------------------------------

chores = sa.Table(
    "chores",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("category", sa.String, nullable=False, server_default=""),
    sa.Column("frequency", sa.String, nullable=False, server_default=""),
    sa.Column("custom_interval_days", sa.Integer, nullable=True),
    sa.Column("rotation", sa.JSON, nullable=True, server_default="[]"),
    sa.Column("current_assignee_index", sa.Integer, nullable=False, server_default="0"),
    sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
    sa.Column("last_completed_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("last_completed_by", sa.String, nullable=True),
)

# ---------------------------------------------------------------------------
# 20. chore_completions
# ---------------------------------------------------------------------------

chore_completions = sa.Table(
    "chore_completions",
    metadata,
    *_audit_columns(),
    sa.Column(
        "chore_id",
        sa.Uuid,
        sa.ForeignKey("chores.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("completed_by", sa.String, nullable=False, server_default=""),
    sa.Column("completed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 21. equipment
# ---------------------------------------------------------------------------

equipment = sa.Table(
    "equipment",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("model", sa.String, nullable=False, server_default=""),
    sa.Column("serial_number", sa.String, nullable=True),
    sa.Column("manufacturer", sa.String, nullable=False, server_default=""),
    sa.Column(
        "location_id",
        sa.Uuid,
        sa.ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("status", sa.String, nullable=False, server_default="operational"),
    sa.Column("purchase_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("warranty_expiry", sa.DateTime(timezone=True), nullable=True),
    sa.Column("certification_expiry", sa.DateTime(timezone=True), nullable=True),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# 22. maintenance_logs
# ---------------------------------------------------------------------------

maintenance_logs = sa.Table(
    "maintenance_logs",
    metadata,
    *_audit_columns(),
    sa.Column(
        "equipment_id",
        sa.Uuid,
        sa.ForeignKey("equipment.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("maintenance_type", sa.String, nullable=False, server_default=""),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("performed_by", sa.String, nullable=False, server_default=""),
    sa.Column("performed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column("next_due", sa.DateTime(timezone=True), nullable=True),
    sa.Column("cost", sa.Float, nullable=True),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 23. projects
# ---------------------------------------------------------------------------

projects = sa.Table(
    "projects",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("status", sa.String, nullable=False, server_default="active"),
    sa.Column("pi", sa.String, nullable=True, server_default=""),
    sa.Column("start_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("target_end_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("actual_end_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# 24. milestones
# ---------------------------------------------------------------------------

milestones = sa.Table(
    "milestones",
    metadata,
    *_audit_columns(),
    sa.Column(
        "project_id",
        sa.Uuid,
        sa.ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("title", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("status", sa.String, nullable=False, server_default="pending"),
    sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("completed_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("sort_order", sa.Integer, nullable=False, server_default="0"),
    sa.Column("dependencies", sa.JSON, nullable=True, server_default="[]"),
    sa.Column("assigned_to", sa.String, nullable=True, server_default=""),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 25. onboarding_checklists
# ---------------------------------------------------------------------------

onboarding_checklists = sa.Table(
    "onboarding_checklists",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("role", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
)

# ---------------------------------------------------------------------------
# 26. checklist_items
# ---------------------------------------------------------------------------

checklist_items = sa.Table(
    "checklist_items",
    metadata,
    *_audit_columns(),
    sa.Column(
        "checklist_id",
        sa.Uuid,
        sa.ForeignKey("onboarding_checklists.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("title", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("category", sa.String, nullable=False, server_default="general"),
    sa.Column("order_index", sa.Integer, nullable=False, server_default="0"),
    sa.Column("estimated_minutes", sa.Integer, nullable=False, server_default="30"),
    sa.Column("required", sa.Boolean, nullable=False, server_default=sa.text("true")),
)

# ---------------------------------------------------------------------------
# 27. onboarding_assignments
# ---------------------------------------------------------------------------

onboarding_assignments = sa.Table(
    "onboarding_assignments",
    metadata,
    *_audit_columns(),
    sa.Column(
        "checklist_id",
        sa.Uuid,
        sa.ForeignKey("onboarding_checklists.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "user_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("assigned_by", sa.String, nullable=True, server_default=""),
    sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("status", sa.String, nullable=False, server_default="in_progress"),
)

# ---------------------------------------------------------------------------
# 28. assignment_progress
# ---------------------------------------------------------------------------

assignment_progress = sa.Table(
    "assignment_progress",
    metadata,
    *_audit_columns(),
    sa.Column(
        "assignment_id",
        sa.Uuid,
        sa.ForeignKey("onboarding_assignments.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "item_id",
        sa.Uuid,
        sa.ForeignKey("checklist_items.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("completed_by", sa.String, nullable=True, server_default=""),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
    sa.Column("verified_by", sa.String, nullable=True),
    sa.UniqueConstraint("assignment_id", "item_id"),
)

# ---------------------------------------------------------------------------
# 29. order_requests
# ---------------------------------------------------------------------------

order_requests = sa.Table(
    "order_requests",
    metadata,
    *_audit_columns(),
    sa.Column(
        "requester_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "part_id",
        sa.Uuid,
        sa.ForeignKey("parts.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("supplier_part_id", sa.Uuid, nullable=True),
    sa.Column("description", sa.Text, nullable=False, server_default=""),
    sa.Column("quantity", sa.Float, nullable=False, server_default="0"),
    sa.Column("justification", sa.Text, nullable=True, server_default=""),
    sa.Column("urgency", sa.String, nullable=False, server_default="routine"),
    sa.Column(
        "funding_source_id",
        sa.Uuid,
        sa.ForeignKey("funding_sources.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("status", sa.String, nullable=False, server_default="draft"),
    sa.Column(
        "purchase_order_id",
        sa.Uuid,
        sa.ForeignKey("purchase_orders.id", ondelete="SET NULL"),
        nullable=True,
    ),
)

# ---------------------------------------------------------------------------
# 30. order_comments
# ---------------------------------------------------------------------------

order_comments = sa.Table(
    "order_comments",
    metadata,
    *_audit_columns(),
    sa.Column(
        "request_id",
        sa.Uuid,
        sa.ForeignKey("order_requests.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "user_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("comment", sa.Text, nullable=False, server_default=""),
)

# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

notifications = sa.Table(
    "notifications",
    metadata,
    *_audit_columns(),
    sa.Column(
        "user_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("type", sa.String, nullable=False),
    # type values: "order_status", "chore_reminder", "experiment_milestone",
    #              "low_stock", "system"
    sa.Column("title", sa.String, nullable=False),
    sa.Column("message", sa.Text, nullable=False, server_default=""),
    sa.Column("channel", sa.String, nullable=False, server_default="in_app"),
    # channel values: "in_app", "telegram", "sms"
    sa.Column("related_entity_type", sa.String, nullable=True),
    # values: "order_request", "chore", "experiment", "part", None
    sa.Column("related_entity_id", sa.Uuid, nullable=True),
    sa.Column(
        "sent_at",
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    ),
    sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
)

telegram_pending_bindings = sa.Table(
    "telegram_pending_bindings",
    metadata,
    *_audit_columns(),
    sa.Column(
        "user_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("code", sa.String, nullable=False, unique=True, index=True),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
)

notification_preferences = sa.Table(
    "notification_preferences",
    metadata,
    *_audit_columns(),
    sa.Column(
        "user_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    ),
    sa.Column(
        "preferences",
        sa.JSON,
        nullable=False,
        server_default=sa.text("'{}'::json"),
    ),
    sa.Column("quiet_hours_start", sa.Time, nullable=True),
    sa.Column("quiet_hours_end", sa.Time, nullable=True),
)

# ---------------------------------------------------------------------------
# 31. references  (reference manager)
# ---------------------------------------------------------------------------

references = sa.Table(
    "references",
    metadata,
    *_audit_columns(),
    sa.Column("title", sa.String, nullable=False),
    sa.Column("authors", sa.Text, nullable=True, server_default=""),
    sa.Column("year", sa.Integer, nullable=True),
    sa.Column("journal", sa.String, nullable=True, server_default=""),
    sa.Column("doi", sa.String, nullable=True, server_default="", index=True),
    sa.Column("pubmed_id", sa.String, nullable=True, server_default=""),
    sa.Column("abstract", sa.Text, nullable=True, server_default=""),
    sa.Column("reference_type", sa.String, nullable=False, server_default="paper"),
    sa.Column("url", sa.String, nullable=True, server_default=""),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
    sa.Column(
        "tags",
        JSONB,
        nullable=False,
        server_default="[]",
    ),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# 32. collections  (reference manager)
# ---------------------------------------------------------------------------

collections = sa.Table(
    "collections",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# 33. reference_collection_links  (reference manager)
# ---------------------------------------------------------------------------

reference_collection_links = sa.Table(
    "reference_collection_links",
    metadata,
    *_audit_columns(),
    sa.Column(
        "reference_id",
        sa.Uuid,
        sa.ForeignKey("references.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "collection_id",
        sa.Uuid,
        sa.ForeignKey("collections.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.UniqueConstraint("reference_id", "collection_id"),
)

# ---------------------------------------------------------------------------
# 34. folders  (file management)
# ---------------------------------------------------------------------------

folders = sa.Table(
    "folders",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column(
        "parent_id",
        sa.Uuid,
        sa.ForeignKey("folders.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# 35. lab_files  (file management)
# ---------------------------------------------------------------------------

lab_files = sa.Table(
    "lab_files",
    metadata,
    *_audit_columns(),
    sa.Column("filename", sa.String, nullable=False),
    sa.Column("storage_path", sa.String, nullable=False),
    sa.Column("file_size", sa.BigInteger, nullable=False, server_default="0"),
    sa.Column("mime_type", sa.String, nullable=False, server_default=""),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column(
        "folder_id",
        sa.Uuid,
        sa.ForeignKey("folders.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column(
        "tags",
        JSONB,
        nullable=False,
        server_default="[]",
    ),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# 36. journal_entries
# ---------------------------------------------------------------------------

journal_entries = sa.Table(
    "journal_entries",
    metadata,
    *_audit_columns(),
    sa.Column(
        "author_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("date", sa.Date, nullable=False, index=True),
    sa.Column("title", sa.String, nullable=False),
    sa.Column("content", sa.Text, nullable=True, server_default=""),
    sa.Column(
        "tags",
        JSONB,
        nullable=True,
        server_default="[]",
    ),
    sa.Column("status", sa.String, nullable=False, server_default="draft"),
    sa.Column(
        "project_id",
        sa.Uuid,
        sa.ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    ),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# 37. journal_entry_links
# ---------------------------------------------------------------------------

journal_entry_links = sa.Table(
    "journal_entry_links",
    metadata,
    sa.Column("id", sa.Uuid, primary_key=True, default=uuid4),
    sa.Column(
        "journal_entry_id",
        sa.Uuid,
        sa.ForeignKey("journal_entries.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("entity_type", sa.String, nullable=False),
    sa.Column("entity_id", sa.Uuid, nullable=False),
    sa.Column("label", sa.String, nullable=True, server_default=""),
    sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    ),
    sa.UniqueConstraint("journal_entry_id", "entity_type", "entity_id"),
    sa.Index("ix_journal_entry_links_entity", "entity_type", "entity_id"),
)

# ---------------------------------------------------------------------------
# 38. entity_links — parsed [[wiki-link]] edges between any two entities
# ---------------------------------------------------------------------------

entity_links = sa.Table(
    "entity_links",
    metadata,
    sa.Column("id", sa.Uuid, primary_key=True, default=uuid4),
    sa.Column("source_type", sa.String, nullable=False),
    sa.Column("source_id", sa.Uuid, nullable=False),
    sa.Column("target_type", sa.String, nullable=True),
    sa.Column("target_id", sa.Uuid, nullable=True),
    sa.Column("target_text", sa.String, nullable=False),
    sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    ),
    sa.Index("ix_entity_links_source", "source_type", "source_id"),
    sa.Index("ix_entity_links_target", "target_type", "target_id"),
    sa.Index("ix_entity_links_text", sa.func.lower(sa.text("target_text"))),
)

# ---------------------------------------------------------------------------
# 40. calendar_events — user-scheduled events for the lab calendar
# ---------------------------------------------------------------------------

calendar_events = sa.Table(
    "calendar_events",
    metadata,
    *_audit_columns(),
    sa.Column("title", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=True, server_default=""),
    sa.Column("notes", sa.Text, nullable=True, server_default=""),
    sa.Column("start_at", sa.DateTime(timezone=True), nullable=False, index=True),
    sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("all_day", sa.Boolean, nullable=False, server_default=sa.text("false")),
    sa.Column("event_type", sa.String, nullable=False, server_default="general", index=True),
    sa.Column("tags", sa.JSON, nullable=False, server_default="[]"),
    sa.Column("owner", sa.String, nullable=False, server_default=""),
    sa.Column("attendees", sa.JSON, nullable=False, server_default="[]"),
    sa.Column(
        "project_id",
        sa.Uuid,
        sa.ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column(
        "experiment_id",
        sa.Uuid,
        sa.ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column(
        "milestone_id",
        sa.Uuid,
        sa.ForeignKey("milestones.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column(
        "location_id",
        sa.Uuid,
        sa.ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("is_cancelled", sa.Boolean, nullable=False, server_default=sa.text("false")),
)

# ---------------------------------------------------------------------------
# Monitoring: system_samples + container_samples
# ---------------------------------------------------------------------------

system_samples = sa.Table(
    "system_samples",
    metadata,
    sa.Column("id", sa.Uuid, primary_key=True, default=uuid4),
    sa.Column(
        "sampled_at",
        sa.DateTime(timezone=True),
        nullable=False,
        index=True,
    ),
    sa.Column("cpu_percent", sa.Float, nullable=True),
    sa.Column("load_1", sa.Float, nullable=True),
    sa.Column("mem_total_bytes", sa.BigInteger, nullable=True),
    sa.Column("mem_used_bytes", sa.BigInteger, nullable=True),
    sa.Column("mem_cached_bytes", sa.BigInteger, nullable=True),
    sa.Column("swap_used_bytes", sa.BigInteger, nullable=True),
    sa.Column("disk_total_bytes", sa.BigInteger, nullable=True),
    sa.Column("disk_used_bytes", sa.BigInteger, nullable=True),
    sa.Column("storage_breakdown", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
)

container_samples = sa.Table(
    "container_samples",
    metadata,
    sa.Column("id", sa.Uuid, primary_key=True, default=uuid4),
    sa.Column("sampled_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("container_name", sa.String, nullable=False),
    sa.Column("cpu_percent", sa.Float, nullable=True),
    sa.Column("mem_used_bytes", sa.BigInteger, nullable=True),
    sa.Column("mem_limit_bytes", sa.BigInteger, nullable=True),
    sa.Index("ix_container_samples_at_name", "sampled_at", "container_name"),
)

# ---------------------------------------------------------------------------
# Tasks (Phase 5)
# ---------------------------------------------------------------------------

tasks = sa.Table(
    "tasks",
    metadata,
    *_audit_columns(),
    sa.Column("title", sa.String, nullable=False),
    sa.Column("description", sa.Text, nullable=False, server_default=""),
    sa.Column("status", sa.String, nullable=False, server_default="todo"),
    sa.Column("priority", sa.Integer, nullable=False, server_default="3"),
    sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("start_date", sa.DateTime(timezone=True), nullable=True),
    sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column(
        "parent_task_id",
        sa.Uuid,
        sa.ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("sort_order", sa.Integer, nullable=False, server_default="0"),
    sa.Column("recurrence_kind", sa.String, nullable=False, server_default="none"),
    sa.Column("recurrence_interval_days", sa.Integer, nullable=True),
    sa.Column("recurrence_until", sa.DateTime(timezone=True), nullable=True),
    sa.Column("rotation_user_ids", sa.JSON, nullable=False, server_default="[]"),
    sa.Column("current_rotation_index", sa.Integer, nullable=False, server_default="0"),
    sa.Column("last_completed_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("last_completed_by", sa.String, nullable=True),
    sa.Column(
        "spawned_from_task_id",
        sa.Uuid,
        sa.ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("tags", sa.JSON, nullable=False, server_default="[]"),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.false()),
    sa.Column("due_soon_emitted_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("overdue_emitted_at", sa.DateTime(timezone=True), nullable=True),
    sa.Index("ix_tasks_status_is_archived", "status", "is_archived"),
    sa.Index("ix_tasks_due_date", "due_date"),
    sa.Index("ix_tasks_parent_task_id", "parent_task_id"),
    sa.Index("ix_tasks_spawned_from_task_id", "spawned_from_task_id"),
)

task_assignees = sa.Table(
    "task_assignees",
    metadata,
    sa.Column(
        "task_id",
        sa.Uuid,
        sa.ForeignKey("tasks.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column(
        "user_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column(
        "assigned_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    ),
    sa.Column(
        "assigned_by",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Index("ix_task_assignees_user_id", "user_id"),
)

task_attachments = sa.Table(
    "task_attachments",
    metadata,
    sa.Column("id", sa.Uuid, primary_key=True, default=uuid4),
    sa.Column(
        "task_id",
        sa.Uuid,
        sa.ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("entity_type", sa.String, nullable=False),
    sa.Column("entity_id", sa.Uuid, nullable=False),
    sa.Column(
        "attached_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    ),
    sa.Column(
        "attached_by",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.UniqueConstraint(
        "task_id", "entity_type", "entity_id", name="uq_task_attachments"
    ),
    sa.Index("ix_task_attachments_entity", "entity_type", "entity_id"),
)

task_comments = sa.Table(
    "task_comments",
    metadata,
    *_audit_columns(),
    sa.Column(
        "task_id",
        sa.Uuid,
        sa.ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "author_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("body", sa.Text, nullable=False, server_default=""),
    sa.Index("ix_task_comments_task_id", "task_id"),
)

boards = sa.Table(
    "boards",
    metadata,
    *_audit_columns(),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("slug", sa.String, nullable=True, unique=True),
    sa.Column("description", sa.Text, nullable=False, server_default=""),
    sa.Column(
        "owner_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    ),
    sa.Column("filter_json", sa.JSON, nullable=False, server_default="{}"),
    sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.false()),
)

board_columns = sa.Table(
    "board_columns",
    metadata,
    *_audit_columns(),
    sa.Column(
        "board_id",
        sa.Uuid,
        sa.ForeignKey("boards.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("name", sa.String, nullable=False),
    sa.Column("semantic_status", sa.String, nullable=False),
    sa.Column("sort_order", sa.Integer, nullable=False, server_default="0"),
    sa.Column("wip_limit", sa.Integer, nullable=True),
    sa.UniqueConstraint(
        "board_id", "semantic_status", name="uq_board_columns_semantic"
    ),
)
