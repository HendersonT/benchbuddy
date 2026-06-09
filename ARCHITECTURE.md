# BenchBuddy — Architecture & Rationale

**Project:** BenchBuddy — Laboratory Management Platform for the Example Lab
**Author:** an AI coding agent (architecture) + Ada Lovelace (requirements, domain expertise)
**Date:** 2026-03-05
**Status:** Design Phase
**Working Name:** BenchBuddy (internal; may rename later)

---

## Table of Contents

1. [Problem Statement](#1-problem-statement)
2. [Design Goals](#2-design-goals)
3. [Architecture Overview](#3-architecture-overview)
4. [Hexagonal Architecture — Why and How](#4-hexagonal-architecture--why-and-how)
5. [Domain Model](#5-domain-model)
6. [Module Breakdown](#6-module-breakdown)
7. [External Integrations](#7-external-integrations)
8. [Tech Stack Decisions](#8-tech-stack-decisions)
9. [API Design](#9-api-design)
10. [Frontend Architecture](#10-frontend-architecture)
11. [Agent Integration](#11-agent-integration)
12. [Testing Strategy](#12-testing-strategy)
13. [Deployment Architecture](#13-deployment-architecture)
14. [Development Phases](#14-development-phases)
15. [Security Considerations](#15-security-considerations)
16. [Open Questions](#16-open-questions)

---

## 1. Problem Statement

The Example Lab currently uses:
- **the institutional purchasing system** for purchase orders (university procurement system — export-only, no API)
- **InvenTree** for inventory tracking (self-hosted, but its manufacturing-oriented data model is a poor fit for a molecular biology lab)
- **Benchling** (free academic tier) for plasmid maps and sequences (no API access on academic license)
- **Paper notebooks / scattered Google Docs** for experiment logging
- **Google Calendar** for scheduling
- **Mental tracking / Slack messages** for lab chores, equipment maintenance, and onboarding

This fragmentation creates several problems:
1. **No single source of truth** — reagent inventory, experiments, and protocols live in different systems with no cross-references
2. **Poor agent integration** — an AI lab assistant cannot programmatically query or update most of these systems
3. **Institutional knowledge loss** — when people rotate out (med students, fellows), their experimental knowledge leaves with them
4. **Operational friction** — lab chores, equipment maintenance, and onboarding are tracked informally, leading to missed tasks and redundant training
5. **InvenTree impedance mismatch** — concepts like "Bill of Materials," "Build Orders," and "Sales Orders" don't map to molecular biology workflows. Every interaction requires mentally translating between manufacturing vocabulary and lab vocabulary.

### What We're Building

A unified lab management platform that:
- Replaces InvenTree with a lab-native inventory system
- Integrates JBEI-ICE for plasmid/parts registry (rather than rebuilding sequence management)
- Adds experiment tracking, protocol management, lab operations, and project planning
- Provides a first-class API designed for AI agent interaction
- Is modular enough that any component can be tested, replaced, or maintained independently

### What We're NOT Building

- A general-purpose LIMS (we don't need sample chain-of-custody, accreditation compliance, etc.)
- A replacement for SnapGene/Benchling's deep sequence editing (JBEI-ICE handles this)
- An ERP system — we're not tracking financials beyond purchase history for reordering context

---

## 2. Design Goals

These are listed in priority order. When goals conflict, higher-priority goals win.

### 2.1 Agent-First API Design (Highest Priority)

**Rationale:** The primary consumer of this system will be an AI agent (an AI agent instance deployed as a "lab assistant"). Humans interact through a web UI, but the agent interacts through the API. If the API is clunky, the agent is crippled — and the agent is what makes this system dramatically more useful than alternatives.

**What this means in practice:**
- Every operation available in the UI is also available via the API (no UI-only features)
- API responses are structured for machine consumption — consistent schemas, predictable pagination, meaningful error codes
- Endpoints are designed around lab operations, not CRUD primitives: `POST /experiments/log` not just `POST /experiments`
- The API includes compound operations that match how an agent thinks: "log this experiment and deduct the reagents from inventory" is one call, not five
- OpenAPI spec is auto-generated and always current (FastAPI gives us this for free)

### 2.2 Low Friction for Humans

**Rationale:** The best system is one people actually use. Lab members (especially rotating med students) won't adopt a system that requires 15 clicks to log an experiment. The agent-intake model — someone texts the lab agent "ran PEI transfection with p109 today, 6-well plate" and the agent structures and logs it — is the primary human-entry path.

**What this means in practice:**
- The web UI is clean and fast, not feature-dense. Think "lab dashboard" not "enterprise admin panel"
- Most data entry happens via the agent (natural language → structured log)
- The UI is optimized for viewing, searching, and visual tasks (freezer maps, Gantt charts, dashboards)
- Barcode/QR scanning works from any phone browser — no app install
- Protocol templates reduce per-experiment data entry to "which protocol, what date, any deviations"

### 2.3 Modularity and Testability

**Rationale:** This system will be built and maintained primarily by AI coding agents (Claude Code, AI agents). Modular architecture with clear boundaries, well-defined interfaces, and comprehensive tests means an agent can confidently modify one module without breaking others. This isn't theoretical — it's the primary maintenance model.

**What this means in practice:**
- Hexagonal architecture: domain logic has no dependencies on frameworks, databases, or external services
- Each module has its own port interfaces and can be tested in complete isolation
- Integration tests verify that adapters correctly implement ports
- A coding agent can run `pytest tests/unit/inventory/` and know exactly whether their changes to the inventory module are correct, without standing up the whole system
- Replacing a component (e.g., swapping PostgreSQL for SQLite in dev) requires only writing a new adapter, not touching domain logic

### 2.4 Data Integrity and Auditability

**Rationale:** This is a research lab. Being able to answer "what reagent lot was used in experiment X on date Y" has scientific and compliance value. Data should never be silently lost or overwritten.

**What this means in practice:**
- Soft deletes everywhere (mark as archived, never physically delete)
- Audit trail on all mutations (who changed what, when)
- Protocol versioning (experiments link to a specific protocol version)
- Lot number tracking on reagents, linked to experiments

### 2.5 Progressive Deployment

**Rationale:** We can't build everything at once, and partial utility is better than delayed perfection. The system should be usable after Phase 1 and grow incrementally.

**What this means in practice:**
- Each phase delivers a working, tested, deployable system
- Modules have minimal cross-dependencies (inventory works without experiment tracking)
- Data migration paths exist between phases (Phase 1 inventory schema supports Phase 2 experiment links without breaking changes)

---

## 3. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLIENTS                                  │
│                                                                  │
│  ┌──────────┐  ┌──────────────┐  ┌────────────┐  ┌───────────┐ │
│  │  Web UI   │  │  Lab Agent   │  │  Barcode   │  │  Mobile   │ │
│  │ (Browser) │  │  (AI agent)  │  │  Scanner   │  │  (PWA)    │ │
│  └─────┬─────┘  └──────┬───────┘  └─────┬──────┘  └─────┬─────┘ │
│        │               │                │               │        │
│        └───────────────┼────────────────┼───────────────┘        │
│                        │                │                         │
│                   ┌────▼────────────────▼────┐                   │
│                   │      REST API (FastAPI)    │                  │
│                   │      + OpenAPI Spec        │                  │
│                   └────────────┬──────────────┘                  │
└────────────────────────────────┼─────────────────────────────────┘

┌────────────────────────────────┼─────────────────────────────────┐
│                        APPLICATION LAYER                         │
│                                │                                  │
│  ┌─────────────────────────────▼──────────────────────────────┐  │
│  │                    Service / Use Case Layer                  │  │
│  │                                                              │  │
│  │  LogExperiment   ReorderReagent   AssignChore   ImportPO    │  │
│  │  DeductStock     ScanBarcode      CreateProtocol   ...      │  │
│  └──────────────────────────┬──────────────────────────────────┘  │
│                              │                                    │
│  ┌──────────────────────────▼──────────────────────────────────┐  │
│  │                      DOMAIN CORE                             │  │
│  │                (Pure Python — no framework deps)             │  │
│  │                                                              │  │
│  │  ┌──────────┐ ┌───────────┐ ┌──────────┐ ┌──────────────┐  │  │
│  │  │Inventory │ │Experiments│ │Protocols │ │  Operations  │  │  │
│  │  │          │ │           │ │          │ │  (chores,    │  │  │
│  │  │ Parts    │ │ Entries   │ │ Templates│ │  maintenance,│  │  │
│  │  │ Stock    │ │ Results   │ │ Versions │ │  onboarding) │  │  │
│  │  │ Lots     │ │ Materials │ │ Steps    │ │              │  │  │
│  │  │ Locations│ │           │ │          │ │              │  │  │
│  │  └──────────┘ └───────────┘ └──────────┘ └──────────────┘  │  │
│  │                                                              │  │
│  │  ┌──────────┐ ┌───────────┐ ┌──────────┐ ┌──────────────┐  │  │
│  │  │Purchasing│ │ Projects  │ │ Plasmids │ │   People     │  │  │
│  │  │          │ │           │ │ (registry│ │              │  │  │
│  │  │ Orders   │ │ Tasks     │ │  + link  │ │  Roles       │  │  │
│  │  │ Suppliers│ │ Milestones│ │  to ICE) │ │  Training    │  │  │
│  │  │ Budgets  │ │ Gantt     │ │          │ │  Checklists  │  │  │
│  │  └──────────┘ └───────────┘ └──────────┘ └──────────────┘  │  │
│  │                                                              │  │
│  │          ▲ PORTS (interfaces) ▲                              │  │
│  └──────────┼──────────────────┼───────────────────────────────┘  │
│             │                  │                                   │
│  ┌──────────▼──────────────────▼───────────────────────────────┐  │
│  │                    ADAPTERS (implementations)                │  │
│  │                                                              │  │
│  │  ┌────────────┐ ┌──────────┐ ┌──────────┐ ┌─────────────┐  │  │
│  │  │ PostgreSQL │ │ JBEI-ICE │ │ Google   │ │  Filesystem │  │  │
│  │  │ Adapter    │ │ Adapter  │ │ Calendar │ │  (GenBank   │  │  │
│  │  │            │ │ (REST)   │ │ Adapter  │ │   files)    │  │  │
│  │  └────────────┘ └──────────┘ └──────────┘ └─────────────┘  │  │
│  │                                                              │  │
│  │  ┌────────────┐ ┌──────────┐ ┌──────────┐                   │  │
│  │  │ Barcode    │ │ Email /  │ │ AI agent │                   │  │
│  │  │ Generator  │ │ Notify   │ │ Webhook  │                   │  │
│  │  └────────────┘ └──────────┘ └──────────┘                   │  │
│  └──────────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────────┘
```

---

## 4. Hexagonal Architecture — Why and How

### Why Hexagonal (Ports and Adapters)?

The hexagonal architecture pattern (Alistair Cockburn, 2005) separates a system into three concentric regions:

1. **Domain Core** — pure business logic, no dependencies on frameworks, databases, or external services
2. **Ports** — interfaces (Python ABCs/Protocols) that define what the domain needs from the outside world
3. **Adapters** — concrete implementations of ports that connect to real infrastructure

**Why this matters for us specifically:**

**AI-maintained codebase.** The primary developer and maintainer of this system will be Claude Code or an AI agent. Hexagonal architecture gives an AI agent maximum leverage:
- **Isolation:** Change the database schema without touching domain logic. Add a new API endpoint without modifying how experiments work internally. The blast radius of any change is contained.
- **Testability:** Domain logic is tested with in-memory fakes. No database, no network, no Docker containers needed. An agent can run `pytest tests/unit/` in < 5 seconds and know if their logic is correct.
- **Replaceability:** Don't like PostgreSQL? Write a SQLite adapter. ICE API changing? Update one adapter file. The domain doesn't care.
- **Comprehensibility:** An agent reading the codebase sees clear boundaries. "This is what the inventory module does" (domain), "this is how it talks to the database" (adapter), "this is the contract between them" (port). No spaghetti.

**Progressive development.** We're building this in phases. Hexagonal architecture means Phase 1 code doesn't need to know about Phase 3 features. When we add experiment tracking in Phase 2, it interacts with inventory through the same ports that the API uses — we don't crack open the inventory module.

**Testing at multiple levels.** The test pyramid maps directly to the architecture:
- **Unit tests** exercise domain logic through ports with in-memory fakes
- **Integration tests** verify that real adapters correctly implement ports
- **End-to-end tests** verify full request/response cycles through the API

### How It Works in Practice

```python
# ─── PORT (interface) ─── domain/ports/inventory.py
from abc import ABC, abstractmethod

class InventoryRepository(ABC):
    """Port: how the domain accesses inventory storage."""

    @abstractmethod
    async def get_part(self, part_id: str) -> Part | None: ...

    @abstractmethod
    async def deduct_stock(self, part_id: str, quantity: float, lot: str | None,
                           reason: str, experiment_id: str | None) -> StockTransaction: ...

    @abstractmethod
    async def search_parts(self, query: str, category: str | None,
                           filters: PartFilters | None) -> list[Part]: ...


# ─── DOMAIN LOGIC ─── domain/services/inventory_service.py

class InventoryService:
    """Pure domain logic. Depends only on ports, never on concrete adapters."""

    def __init__(self, repo: InventoryRepository, events: EventBus):
        self._repo = repo
        self._events = events

    async def deduct_for_experiment(self, experiment_id: str,
                                     materials: list[MaterialUsage]) -> DeductionResult:
        """Deduct reagents used in an experiment. Domain rules enforced here."""
        results = []
        for mat in materials:
            part = await self._repo.get_part(mat.part_id)
            if part is None:
                results.append(DeductionFailure(mat.part_id, "Part not found"))
                continue
            if part.current_stock < mat.quantity:
                results.append(DeductionFailure(mat.part_id, "Insufficient stock",
                               available=part.current_stock, requested=mat.quantity))
                continue
            txn = await self._repo.deduct_stock(
                mat.part_id, mat.quantity, mat.lot_number,
                reason=f"Experiment {experiment_id}", experiment_id=experiment_id
            )
            results.append(DeductionSuccess(mat.part_id, txn))

            if part.current_stock - mat.quantity <= part.reorder_threshold:
                await self._events.publish(LowStockAlert(part=part))

        return DeductionResult(results)


# ─── ADAPTER (implementation) ─── adapters/postgres/inventory_adapter.py

class PostgresInventoryRepository(InventoryRepository):
    """Adapter: implements the inventory port using PostgreSQL."""

    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool

    async def get_part(self, part_id: str) -> Part | None:
        row = await self._pool.fetchrow("SELECT * FROM parts WHERE id = $1", part_id)
        return Part.from_row(row) if row else None

    # ... etc


# ─── TEST (pure domain, no infrastructure) ─── tests/unit/test_inventory_service.py

class InMemoryInventoryRepo(InventoryRepository):
    """Fake adapter for testing. No database needed."""

    def __init__(self):
        self.parts: dict[str, Part] = {}
        self.transactions: list[StockTransaction] = []

    async def get_part(self, part_id: str) -> Part | None:
        return self.parts.get(part_id)

    # ... etc

async def test_deduct_for_experiment_low_stock_alert():
    repo = InMemoryInventoryRepo()
    events = InMemoryEventBus()
    service = InventoryService(repo, events)

    repo.parts["REA-0001"] = Part(id="REA-0001", name="FBS", current_stock=2,
                                   reorder_threshold=5)

    result = await service.deduct_for_experiment("EXP-001",
        [MaterialUsage(part_id="REA-0001", quantity=1)])

    assert result.successes[0].part_id == "REA-0001"
    assert len(events.published) == 1
    assert isinstance(events.published[0], LowStockAlert)
```

This pattern repeats for every module. The domain core is always pure Python with no imports from FastAPI, SQLAlchemy, asyncpg, or any external library.

---

## 5. Domain Model

### Entity Relationship Overview

```
┌─────────────┐     ┌──────────────┐     ┌──────────────────┐
│   Supplier   │────<│ SupplierPart │>────│      Part        │
└─────────────┘     └──────────────┘     │                  │
                                          │  IPN, name, desc │
┌─────────────┐                          │  category, CAS#  │
│PurchaseOrder│────<┌──────────────┐     │  reorder_threshold│
│             │     │   PO Line    │>────│                  │
│ reference   │     │  qty, price  │     └────────┬─────────┘
│ supplier    │     └──────────────┘              │
│ date, status│                                    │ has many
└─────────────┘                          ┌────────▼─────────┐
                                          │    StockItem     │
                                          │                  │
                                          │  quantity, lot#  │
┌──────────────┐                          │  expiry_date     │
│   Location   │──────────────────────────│  location        │
│              │                          │  status          │
│  name, type  │                          └────────┬─────────┘
│  parent      │                                   │
│  row/col/pos │                                   │ consumed by
│  (freezer    │                          ┌────────▼─────────┐
│   grid)      │                          │ StockTransaction │
└──────────────┘                          │                  │
                                          │  type (in/out/   │
                                          │   adjust/move)   │
┌──────────────┐                          │  quantity, reason │
│   Protocol   │                          │  experiment_id   │
│   Template   │                          │  timestamp, user │
│              │──< ProtocolVersion       └──────────────────┘
│  name, area  │         │
│  author      │         │ references
│  category    │         │
└──────────────┘   ┌─────▼──────────┐
                    │  ProtocolStep   │
                    │                 │
                    │  order, text    │
                    │  duration       │
                    │  materials[]    │──> Part (expected reagents)
                    │  equipment[]    │
                    │  warnings       │
                    └─────────────────┘

┌──────────────┐     ┌──────────────────┐
│  Experiment  │────>│ ProtocolVersion  │  (which version was followed)
│              │     └──────────────────┘
│  date, user  │
│  status      │────<┌──────────────────┐
│  project     │     │ExperimentMaterial│──> Part + StockItem
│  notes       │     │  planned_qty     │     (what was actually used)
│  results[]   │     │  actual_qty      │
└──────┬───────┘     │  lot_number      │
       │             └──────────────────┘
       │
       │ belongs to
       │
┌──────▼───────┐     ┌──────────────────┐
│   Project    │────<│    Milestone     │
│              │     │                  │
│  name, desc  │     │  title, date     │
│  status      │     │  status          │
│  start/end   │     │  dependencies[]  │ (for Gantt)
│  PI          │     └──────────────────┘
└──────────────┘

┌──────────────┐     ┌──────────────────┐
│    Person    │────<│  TrainingRecord  │
│              │     │                  │
│  name, role  │     │  checklist_item  │
│  email       │     │  completed_date  │
│  start_date  │     │  verified_by     │
│  status      │     │  status (observed│
└──────────────┘     │   /assisted/     │
       │             │   independent)   │
       │             └──────────────────┘
       │
       │ assigned to
       │
┌──────▼───────┐     ┌──────────────────┐
│    Chore     │────<│  ChoreCompletion │
│              │     │                  │
│  name, desc  │     │  completed_date  │
│  frequency   │     │  completed_by    │
│  rotation[]  │     │  notes           │
│  category    │     └──────────────────┘
│  last_done   │
└──────────────┘

┌──────────────────┐     ┌──────────────────┐
│  FundingSource   │────<│ BudgetAllocation │
│                  │     │                  │
│  name (R01,      │     │  category        │
│   departmental)  │     │  amount          │
│  total_amount    │     │  period          │
│  start/end_date  │     └──────────────────┘
│  status          │
│  notes           │───< PO Lines (tagged with funding source)
└──────────────────┘

┌──────────────┐
│  Equipment   │────< MaintenanceLog
│              │       │
│  name, model │       │  date, type
│  serial#     │       │  performed_by
│  location    │       │  next_due
│  status      │       │  notes
│  cert_expiry │
└──────────────┘

┌──────────────────────────────┐
│       Plasmid (local)        │
│                              │
│  name (p001, p109, etc.)     │
│  ice_entry_id (FK → ICE)    │
│  backbone                    │
│  resistance                  │
│  insert_description          │
│  creator                     │
│  freezer_location → Location │
│  experiments[] → Experiment  │
│  genbank_file (cached)       │
└──────────────────────────────┘
        │
        │ synced with
        ▼
┌──────────────────────────────┐
│        JBEI-ICE              │
│   (external, via REST API)   │
│                              │
│  Sequence data               │
│  Annotations/features        │
│  Plasmid maps                │
│  Part lineage                │
└──────────────────────────────┘
```

### Key Design Decisions in the Domain Model

**Part vs StockItem separation.** A `Part` is a catalog entry ("FBS, Thermo Fisher, cat# 10082147"). A `StockItem` is a physical instance ("1 bottle of FBS, lot 2436789, in fridge 2, shelf B, expires 2026-09-15"). One Part has many StockItems. This matches how labs actually think: "do we have FBS?" (Part-level) vs "which lot should I use?" (StockItem-level).

**StockTransaction as an append-only ledger.** Stock quantities are never directly updated. Every change creates a StockTransaction (received, consumed, adjusted, moved, expired). Current stock is derived from the transaction ledger. This gives full traceability: "lot 2436789 was received on Feb 1, 500mL was consumed by experiment EXP-042, 200mL was consumed by EXP-051, 300mL remains."

**ProtocolVersion immutability.** Protocol templates can be edited, but each edit creates a new version. Experiments reference a specific version. You can always answer "what protocol was actually followed for this experiment?" even after the protocol has been updated.

**Location hierarchy with grid coordinates.** Locations form a tree: Building → Room → Freezer → Shelf → Rack → Box → Position. For freezer maps, the leaf nodes have row/column coordinates that map to a visual grid. This handles both "which room is the -80 in?" and "which position in box 3 has p109 glycerol stock?"

**Plasmid as a thin local entity.** The heavy lifting for sequence data, annotations, and map visualization lives in JBEI-ICE. The local `Plasmid` entity stores lab-specific metadata (freezer location, linked experiments, local naming convention) and a reference to the ICE entry. GenBank files are cached locally for the agent to use with Biopython/pydna without needing to hit ICE every time.

---

## 6. Module Breakdown

Each module is a self-contained package with:
- `domain/` — entities, value objects, domain services, ports (interfaces)
- `adapters/` — concrete implementations of ports
- `api/` — FastAPI router defining HTTP endpoints for this module
- `tests/unit/` — tests using in-memory fakes
- `tests/integration/` — tests using real adapters

### 6.1 Inventory Module
**Responsibility:** Parts catalog, stock tracking, locations, lot management, stock transactions, reorder alerts.

**Ports:**
- `InventoryRepository` — CRUD + search for parts and stock
- `LocationRepository` — location hierarchy and freezer grid management
- `BarcodeService` — generate and resolve barcodes/QR codes

**Key domain rules:**
- Stock is never negative (deductions fail with insufficient stock error, not silent negative)
- Expired stock items are automatically flagged but not auto-removed (requires human decision)
- Low stock alerts fire when any Part drops below its configured reorder threshold
- Every stock mutation creates a StockTransaction with a reason and optional experiment link

### 6.2 Purchasing Module
**Responsibility:** Purchase orders, suppliers, supplier parts, price tracking, order history, reorder suggestions, spending tracking, budget allocations.

**Ports:**
- `PurchaseRepository` — POs, PO lines, suppliers
- `BudgetRepository` — funding sources, allocations, spend tracking
- `NotificationService` — alert when POs arrive or are overdue, budget thresholds

**Key domain rules:**
- PO import from the institutional purchasing system CSV creates/updates Parts and StockItems (received quantities)
- Reorder suggestions are generated from burn rate analysis (consumption over trailing 90 days vs current stock)
- Suppliers link to parts via SupplierPart (one part may have multiple suppliers with different SKUs/prices)
- **Spending tracking:** All purchase order line items contribute to spend-by-category/supplier/time-period aggregations
- **Budget allocations (designed-in, built incrementally):** Funding sources (grants, departmental funds) can be created with total amounts and linked to spending categories. PO lines can be tagged with a funding source. Dashboard shows spend vs allocation per funding source. Data model supports this from Phase 1; full UI in Phase 3+.

### 6.3 Experiment Module
**Responsibility:** Experiment logging, material usage tracking, results/attachments, linking to protocols and projects.

**Ports:**
- `ExperimentRepository` — CRUD + search for experiments
- `ProtocolRepository` — protocol templates and versions (shared with Protocol module)
- `InventoryRepository` — stock deduction when logging material usage (shared with Inventory module)

**Key domain rules:**
- Logging an experiment against a protocol version auto-populates expected materials from the protocol
- Actual quantities can differ from expected (deviation tracking)
- Material usage triggers stock deduction and creates traceable StockTransactions
- Results attach as files (gel images, flow plots) with metadata
- Experiments belong to a Project and link to a Person

### 6.4 Protocol Module
**Responsibility:** Protocol templates, versioning, step definitions, expected materials and equipment per step.

**Ports:**
- `ProtocolRepository` — templates, versions, steps

**Key domain rules:**
- Editing a protocol always creates a new version (append-only versioning)
- Each step can reference expected materials (Part + quantity) and equipment
- Protocols have a category (molecular biology, cell culture, assay, etc.)
- Diff view between versions is supported

### 6.5 Operations Module
**Responsibility:** Lab chores (TC hood cleaning, autoclave, biohazard), equipment maintenance, recurring schedules, rotation assignments.

**Ports:**
- `ChoreRepository` — chore definitions, completions, rotation
- `EquipmentRepository` — equipment registry, maintenance logs, certification tracking
- `ScheduleService` — recurring schedule evaluation (what's due today?)
- `NotificationService` — overdue alerts

**Key domain rules:**
- Chores have configurable frequency (daily, weekly, biweekly, monthly, custom)
- Rotation cycles through assigned people; skips people marked as absent
- Equipment maintenance has a "next due" date that auto-advances on completion
- Certification expiry triggers alerts starting 30 days before expiry
- Overdue chores escalate: first to the assigned person, then to the lab manager

### 6.6 People & Onboarding Module
**Responsibility:** Lab member profiles, roles, training checklists, onboarding progression.

**Ports:**
- `PeopleRepository` — lab members, roles, contact info
- `TrainingRepository` — checklist templates, individual training records

**Key domain rules:**
- Training progression: not started → observed → assisted → independent
- Onboarding checklists are role-specific (med student, postdoc, new hire)
- Completed training records include who verified competency
- Auto-generates training reports for PI review

### 6.7 Project Module
**Responsibility:** Research projects, milestones, task tracking, Gantt chart data, calendar integration.

**Ports:**
- `ProjectRepository` — projects, milestones, dependencies
- `CalendarAdapter` — Google Calendar sync (bidirectional)

**Key domain rules:**
- Milestones have dependencies (Gantt chart computation)
- Experiments link to projects for automatic progress tracking
- Calendar events can be generated from milestones and experiment schedules

### 6.8 Plasmid Module (Integration Layer)
**Responsibility:** Local plasmid registry, sync with JBEI-ICE, caching, lab-specific metadata.

**Ports:**
- `PlasmidRepository` — local plasmid metadata
- `IceClient` — JBEI-ICE REST API wrapper
- `SequenceFileStore` — GenBank file cache

**Key domain rules:**
- Plasmids have both a local name (p109) and an ICE entry ID
- Sequence data is fetched from ICE and cached locally
- Local metadata (freezer location, linked experiments, primers) is not pushed to ICE
- Primer records link to plasmids and include sequence, Tm, and purpose

---

## 7. External Integrations

### 7.1 JBEI-ICE

**What:** Open-source biological parts registry. Java application, Docker-deployable, REST API.

**Decision (2026-03-05):** ICE is wanted but is **lowest priority** compared to the rest of the system. Phases 1-4 use GenBank files + Open Vector Editor (OVE) for plasmid visualization. ICE is added in Phase 5 as an enhancement. The hexagonal architecture ensures this ordering costs nothing — the `IceClient` port is defined from the start, but the initial adapter is a local GenBank file store.

**Integration approach (when deployed):**
- Deploy ICE as a separate Docker container on the same cloud VPS
- Communicate via REST API (ICE provides comprehensive API documentation)
- The lab platform's Plasmid module is a thin wrapper that adds lab-specific metadata
- ICE handles: sequence storage, annotations, plasmid map visualization, part lineage, sharing
- Lab platform handles: freezer location, experiment links, primer associations, lab naming (p001-p999)

**Why ICE (eventually) instead of building our own:**
- Plasmid map rendering is genuinely complex (circular maps with features, enzyme sites, ORFs). ICE has years of development on this.
- ICE is maintained by LBNL and used by many academic labs — it's not abandonware
- The API is good enough for our integration needs
- Building a plasmid map viewer from scratch (even with Open Vector Editor) is a significant effort that doesn't differentiate our system
- If ICE ever becomes inadequate, the hexagonal architecture means we swap out the `IceClient` adapter and point it at something else (or our own implementation). The rest of the system doesn't change.

**Pre-ICE approach (Phases 1-4):**
- Plasmid sequences stored as GenBank files in the filesystem
- Open Vector Editor (OVE) React component provides in-browser interactive plasmid map viewing
- Biopython/pydna on the backend for sequence operations
- When ICE is deployed later, existing GenBank files are bulk-imported and the adapter swaps from `FilesystemSequenceStore` to `IceClient`

**Risk mitigation:**
- GenBank files are always cached locally — if ICE goes down, the agent can still work with sequences via Biopython
- Local metadata is authoritative (ICE is not the source of truth for lab-specific data like freezer positions)

### 7.2 Google Calendar

**What:** Bidirectional sync for lab calendar events, experiment schedules, equipment bookings.

**Integration approach:**
- Use existing `gog` CLI or Google Calendar API directly
- CalendarAdapter port abstracts the sync logic
- Lab events (experiment deadlines, harvest dates, equipment certifications) push to a shared lab calendar
- Human-created calendar events can pull into the project timeline

### 7.3 The institutional purchasing system (Import-Only)

**What:** University procurement system. No API — CSV export only.

**Integration approach:**
- Periodic CSV import (the lab admin exports from the institutional purchasing system, uploads to the platform or drops in a watched directory)
- The existing `convert_po_to_inventree.py` script logic is adapted into a `PurchasingImportAdapter`
- Import is idempotent (re-importing the same CSV doesn't create duplicates — PO reference is the dedup key)

### 7.5 Benchling (Export/Ingest)

**What:** Sequence management platform. Academic license blocks API access.

**Decision (2026-03-05):** The lab admin can manually export GenBank files from Benchling. The platform provides a file upload/ingest workflow:
- Upload GenBank files via the web UI or drop into a watched directory
- System parses, diffs against existing records, flags changes or new entries
- Not real-time sync, but reliable and doesn't depend on Benchling's locked API
- Investigate a more automated secure sync method as a future enhancement

### 7.6 cloud storage (Backup Target)

**What:** Organizational cloud storage for automated off-site backups.

**Decision (2026-03-05):** Automated backups to the a cloud storage account.

**Implementation approach:**
- `rclone` configured with cloud storage as a remote backend
- Daily backup job: `pg_dump` → compress → encrypt (GPG) → `rclone sync` to cloud storage
- GenBank files and uploaded attachments included in backup
- Backup verification: periodic restore test to a throwaway database
- Retention: 30 days of daily backups, 12 months of monthly snapshots

**Open question:** Does the lab/cloud storage have a service account, or would this go through the lab admin's institutional credentials? Service account is preferred for unattended operation.

### 7.4 AI Agent

**What:** The lab's AI assistant, running as an AI agent instance.

**Integration approach:**
- Agent uses the REST API directly (same as any other client)
- Additionally, agent-specific endpoints support compound operations:
  - `POST /agent/log-experiment` — accepts natural-language-like structured input
  - `POST /agent/inventory-query` — semantic search ("do we have something for CD22 staining?")
  - `POST /agent/daily-summary` — generates a summary of the day's activities
- Webhook endpoint for notifications (agent can subscribe to events like low stock alerts, overdue chores)

---

## 8. Tech Stack Decisions

### Backend: FastAPI (Python 3.12+)

**Why FastAPI:**
- **Auto-generated OpenAPI spec** — the API documentation is always accurate, and agents can consume the spec programmatically to understand available endpoints
- **Python ecosystem** — Biopython, pydna, primer3-py are already in our environment. Having the backend in Python means domain logic can directly use these libraries for sequence operations
- **Async support** — FastAPI is async-native, which matters for I/O-bound operations (database queries, ICE API calls)
- **Type hints** — Pydantic models provide runtime validation and clear schemas. An agent reading the code knows exactly what shape data takes.
- **Fast development** — less boilerplate than Django REST Framework, more structure than Flask

**Why not Django:**
Django's ORM and admin panel are attractive, but they pull domain logic toward the framework. Hexagonal architecture is fighting Django's grain — Django wants you to define models as Django models, views as Django views, and the ORM is pervasive. FastAPI is framework-agnostic by default: you bring your own ORM (or don't), your own models, your own architecture.

**Why not Node/TypeScript:**
The molecular biology libraries (Biopython, pydna, primer3-py) are Python-only. Having the backend in Python means the plasmid module can directly call `pydna.Dseqrecord()` without crossing a language boundary.

### Database: PostgreSQL

**Why PostgreSQL:**
- JSON column support for flexible metadata (experiment results, protocol step details) without schema explosions
- Full-text search built in (for searching across experiment notes, protocol text, part descriptions)
- Rock-solid for a system that cares about data integrity
- LISTEN/NOTIFY for real-time event propagation (chore overdue → push notification to agent)
- Runs well on a small cloud VPS — not resource-heavy for our scale (< 10 concurrent users, < 100k rows)

**Why not SQLite:**
SQLite is great for single-process applications. Our system has multiple concurrent writers (web UI, agent, import scripts), and PostgreSQL handles concurrency correctly without file locking headaches. SQLite will be used as an in-memory backend for unit tests via a SQLite adapter — this is the hexagonal payoff.

### ORM: SQLAlchemy 2.0 (Core, not ORM)

**Why SQLAlchemy Core (not the ORM layer):**
- We define our domain entities as plain Python dataclasses, not SQLAlchemy models. The hexagonal boundary must stay clean.
- SQLAlchemy Core provides a SQL expression language that maps to our adapter layer without polluting the domain.
- Async support via `asyncpg` driver.
- If we ever want to drop SQLAlchemy, the adapters change but domain logic doesn't.

**Why not raw SQL:**
SQLAlchemy Core gives us parameterized queries, connection pooling, and migration support (via Alembic) without coupling to an ORM. Raw SQL strings scattered through adapters are error-prone and harder for agents to maintain safely.

### Migrations: Alembic

Auto-generated from SQLAlchemy table definitions. Version-controlled, reversible, and well-understood by coding agents.

### Frontend: React + Tailwind CSS

**Why React:**
- JBEI-ICE's web interface and Open Vector Editor (fallback for plasmid visualization) are React components — sharing the framework reduces integration friction
- Large ecosystem of chart libraries (Recharts for dashboards), Gantt libraries (frappe-gantt or gantt-task-react), and barcode scanning (html5-qrcode)
- Claude Code and similar coding agents have deep familiarity with React patterns — this improves maintenance quality
- TypeScript for type safety on the frontend

**Why not HTMX / server-rendered:**
HTMX would be simpler for basic CRUD pages, but our UI requirements include interactive freezer maps, Gantt charts, real-time dashboard updates, and barcode scanning. These are JavaScript-heavy features where React's component model and ecosystem are genuine advantages. A server-rendered approach would end up with islands of React anyway.

**Why not Vue/Svelte:**
Either would work technically. React is chosen for ecosystem breadth (especially the science/lab visualization libraries) and because it's the most well-represented framework in LLM training data, meaning AI agents maintain it most effectively. This is a real consideration for an AI-maintained codebase.

### Containerization: Docker Compose

The full deployment is a `docker-compose.yml`:
```yaml
services:
  lab-api:        # FastAPI backend
  lab-frontend:   # React frontend (nginx static serving)
  postgres:       # PostgreSQL database
  ice:            # JBEI-ICE (plasmid registry)
  ice-db:         # ICE's PostgreSQL instance (separate from lab platform)
```

All on a small cloud VPS, accessible via a reverse proxy or tunnel (private) and a reverse proxy or tunnel (external access for collaborators). Custom domain planned for later.

---

## 9. API Design

### Design Principles

1. **Resource-oriented REST** for CRUD operations
2. **Action endpoints** for compound operations that span multiple resources
3. **Consistent response envelope** for all endpoints
4. **Cursor-based pagination** (not offset-based — offset pagination breaks when items are added/removed between pages)
5. **Structured error responses** with machine-readable error codes

### Response Envelope

```json
{
  "data": { ... },          // or [...] for collections
  "meta": {
    "total": 142,
    "cursor": "eyJpZCI6...",
    "has_more": true
  },
  "errors": []              // non-empty only on error responses
}
```

### Endpoint Overview (Phase 1)

```
# Inventory
GET    /api/v1/parts                    # List/search parts
GET    /api/v1/parts/{id}               # Get part detail
POST   /api/v1/parts                    # Create part
PATCH  /api/v1/parts/{id}               # Update part
GET    /api/v1/parts/{id}/stock         # Get stock items for a part
POST   /api/v1/parts/{id}/stock         # Add stock (receive)
POST   /api/v1/parts/{id}/stock/deduct  # Deduct stock (consumption)

GET    /api/v1/stock/{id}               # Get stock item detail
PATCH  /api/v1/stock/{id}               # Update stock item (location, etc.)
POST   /api/v1/stock/{id}/move          # Move stock to new location
POST   /api/v1/stock/scan               # Resolve barcode → stock item

# Locations
GET    /api/v1/locations                # List location tree
GET    /api/v1/locations/{id}           # Get location detail + contents
POST   /api/v1/locations                # Create location
GET    /api/v1/locations/{id}/grid      # Get freezer grid map (visual)

# Suppliers & Purchasing
GET    /api/v1/suppliers                # List suppliers
GET    /api/v1/purchase-orders          # List POs
POST   /api/v1/purchase-orders/import   # Import purchasing-system CSV
GET    /api/v1/parts/{id}/price-history # Price over time for a part

# Plasmids (local registry + ICE proxy)
GET    /api/v1/plasmids                 # List plasmid registry
GET    /api/v1/plasmids/{name}          # Get plasmid (p109, etc.)
GET    /api/v1/plasmids/{name}/sequence # Get GenBank (from ICE cache)
GET    /api/v1/plasmids/{name}/map      # Get plasmid map SVG/data
POST   /api/v1/plasmids                 # Register new plasmid
POST   /api/v1/plasmids/sync            # Sync with ICE

# Primers
GET    /api/v1/primers                  # List/search primers
GET    /api/v1/primers/{id}             # Get primer detail
POST   /api/v1/primers                  # Register primer
```

### Endpoint Overview (Phase 2+)

```
# Experiments
POST   /api/v1/experiments              # Log an experiment
GET    /api/v1/experiments              # List/search experiments
GET    /api/v1/experiments/{id}         # Get experiment detail + materials
POST   /api/v1/experiments/{id}/results # Attach results/files

# Protocols
GET    /api/v1/protocols                # List protocol templates
GET    /api/v1/protocols/{id}           # Get latest version
GET    /api/v1/protocols/{id}/versions  # List all versions
POST   /api/v1/protocols                # Create new protocol
PUT    /api/v1/protocols/{id}           # Update (creates new version)

# Operations
GET    /api/v1/chores                   # List chores + status
POST   /api/v1/chores/{id}/complete     # Mark chore complete
GET    /api/v1/chores/dashboard         # What's due/overdue today
GET    /api/v1/equipment                # List equipment
GET    /api/v1/equipment/{id}/maintenance # Maintenance log
POST   /api/v1/equipment/{id}/maintenance # Log maintenance

# Projects
GET    /api/v1/projects                 # List projects
GET    /api/v1/projects/{id}            # Get project + milestones
GET    /api/v1/projects/{id}/gantt      # Gantt chart data

# People & Training
GET    /api/v1/people                   # List lab members
GET    /api/v1/people/{id}/training     # Training progress
POST   /api/v1/people/{id}/training     # Record training completion

# Agent-specific
POST   /api/v1/agent/log-experiment     # Structured experiment intake
GET    /api/v1/agent/daily-summary      # Today's activity summary
GET    /api/v1/agent/inventory-query    # Semantic inventory search
POST   /api/v1/agent/webhooks           # Subscribe to events
```

---

## 10. Frontend Architecture

### Pages / Views

| Page | Description | Phase |
|------|-------------|-------|
| **Dashboard** | Today's overview: due chores, low stock alerts, recent experiments, upcoming calendar | 1 |
| **Inventory Browser** | Search/filter parts, view stock levels, categories tree | 1 |
| **Part Detail** | Stock items, price history, purchase history, linked experiments | 1 |
| **Freezer Map** | Visual grid for each freezer/box. Click position → see contents | 2 |
| **Experiment Log** | Timeline of experiments. Filter by project, person, protocol, date | 2 |
| **Experiment Detail** | Protocol followed, materials used, results, notes | 2 |
| **Protocol Library** | Browse protocols, view versions, see which experiments used them | 2 |
| **Chore Board** | Kanban or list view of chores. Who's assigned, what's overdue | 2 |
| **Equipment Registry** | Equipment list, maintenance schedules, certification status | 2 |
| **Project View** | Project detail with Gantt chart, linked experiments, milestones | 3 |
| **Lab Calendar** | Shared calendar with experiment schedules, equipment bookings, deadlines | 3 |
| **Spending Dashboard** | Charts: spend by category/supplier/month, burn rates, budget tracking | 3 |
| **Barcode Scanner** | Phone opens this page → camera activates → scan resolves to item | 3 |
| **Onboarding Tracker** | Per-person training checklist with progression status | 4 |
| **Plasmid Registry** | Plasmid list with embedded map viewer (ICE integration) | 2 |

### Barcode / QR Strategy

- **Internal items** (aliquots, freezer boxes, equipment): Print QR codes containing the item's system ID. QR is better than 1D barcodes for this — more data, works at any angle, generated trivially.
- **Commercial products**: Scan the existing UPC/1D barcode → look up by SKU in the parts database. Falls back to manual entry if not found.
- **Implementation**: `html5-qrcode` library — works in any modern mobile browser, no app install. User opens `lab.yourdomain.com/scan`, points camera, done.
- **Label printing**: Generate printable QR label sheets as PDF. Compatible with any label printer (Brother P-touch, Dymo, or plain paper + scissors).

---

## 11. Agent Integration

### How the Lab Agent Works

The lab agent is an AI agent instance (separate from the build agent) deployed to interact with lab members. Its primary interface is messaging (Slack, Teams, or direct chat). Here's how the interaction model works:

**Experiment Logging (primary use case):**
```
Lab member: "Ran PEI transfection today with p109 and p154, 6-well plates,
             used the 3:1 PEI ratio protocol"

Agent thinks:
  1. Parse: protocol = PEI transfection, plasmids = [p109, p154],
     format = 6-well, variant = 3:1 ratio
  2. Look up protocol → finds "PEI Transfection" v3, step 2 says:
     1µg DNA + 3µL PEI per well, 6 wells per plate = 6µg DNA + 18µL PEI × 2 plates
  3. API calls:
     POST /experiments { protocol: "pei-transfection", version: 3,
                         date: today, user: "grace",
                         materials: [...], notes: "6-well, 3:1 ratio" }
     (this auto-deducts PEI, OptiMEM, and culture media from inventory)
  4. Checks calendar → schedules 48h and 72h harvest reminders

Agent responds: "Logged. PEI transfection with p109 + p154, 6-well plates.
                 Deducted reagents. Harvest reminders set for Mar 7 (48h)
                 and Mar 8 (72h). FBS is getting low — 2 bottles left."
```

**Inventory Queries:**
```
Lab member: "Do we have anti-CD22 PE?"
Agent: GET /agent/inventory-query?q=anti-CD22 PE
→ "Yes — BioLegend anti-CD22 PE (clone HIB22), cat# 302506.
   1 vial in flow antibody box, fridge 2. ~50 tests remaining.
   Last ordered Oct 2025 for $187."
```

**Chore Management:**
```
Agent (proactive, 9 AM): "Morning lab check:
  🔴 Biohazard bins overdue (was due yesterday, assigned: Rosalind)
  🟡 TC hood UV cycle tonight (assigned: Katherine)
  🟢 Autoclave run completed yesterday by Grace
  📊 3 experiments logged this week, 0 pending results"
```

### Agent Skill Architecture

The lab agent's skill for this platform is a standard agent skill with:
- **API client** — typed Python functions wrapping each endpoint
- **Context builder** — formats API responses into natural-language summaries
- **Protocol knowledge** — knows which protocols exist and what materials they consume
- **Notification handler** — receives webhooks for low stock, overdue chores, certifications expiring

---

## 12. Testing Strategy

### Testing Pyramid

```
        ╱ E2E Tests ╲           Few, slow, high-confidence
       ╱──────────────╲         Full API request/response cycles
      ╱  Integration    ╲       Adapter tests with real DB/ICE
     ╱────────────────────╲     Each adapter verified against its port
    ╱    Unit Tests         ╲   Many, fast, domain-logic-focused
   ╱──────────────────────────╲ In-memory fakes, no infrastructure
  ╱────────────────────────────╲
```

### Unit Tests (Domain Logic)

**Scope:** All domain services, entities, and value objects.
**Approach:** Each port has an in-memory fake implementation used in tests.
**Speed:** Entire unit test suite runs in < 10 seconds.
**Coverage target:** 90%+ of domain logic lines.

**What they verify:**
- Stock deduction fails correctly when insufficient
- Low stock alert fires at the right threshold
- Protocol versioning creates a new version on every edit
- Chore rotation advances correctly (including skip logic)
- Experiment material deduction matches protocol expectations
- Barcode resolution returns the correct item

**Example test structure:**
```
tests/
├── unit/
│   ├── inventory/
│   │   ├── test_inventory_service.py
│   │   ├── test_stock_transactions.py
│   │   ├── test_reorder_alerts.py
│   │   └── fakes.py (InMemoryInventoryRepo, etc.)
│   ├── experiments/
│   │   ├── test_experiment_logging.py
│   │   ├── test_material_deduction.py
│   │   └── fakes.py
│   ├── protocols/
│   │   ├── test_versioning.py
│   │   └── fakes.py
│   ├── operations/
│   │   ├── test_chore_rotation.py
│   │   ├── test_maintenance_scheduling.py
│   │   └── fakes.py
│   └── ...
├── integration/
│   ├── test_postgres_inventory_adapter.py
│   ├── test_postgres_experiment_adapter.py
│   ├── test_ice_client.py
│   ├── test_calendar_adapter.py
│   └── conftest.py (test database fixtures, ICE test instance)
└── e2e/
    ├── test_experiment_flow.py
    ├── test_import_flow.py
    └── conftest.py (test server, test client)
```

### Integration Tests (Adapters)

**Scope:** Each adapter is tested against the port interface it implements.
**Approach:** Spin up a test PostgreSQL database (Docker), run the same operations as unit tests but through real adapters.
**Speed:** 30-60 seconds for the full integration suite.

**What they verify:**
- PostgreSQL adapter correctly implements every method in the port interface
- SQL queries return the right data
- Migrations apply cleanly
- ICE client correctly parses API responses
- Calendar adapter creates/reads events correctly

**Key principle:** Integration tests use the SAME test cases as unit tests where possible. If `test_deduct_insufficient_stock` passes in unit tests with the in-memory fake, the same scenario should pass in integration tests with the PostgreSQL adapter. This catches impedance mismatches between the fake and the real adapter.

### End-to-End Tests

**Scope:** Full HTTP request → API → domain → adapter → database → response cycles.
**Approach:** A test client makes real HTTP requests to a test server instance.
**Speed:** 1-2 minutes.

**What they verify:**
- API endpoints return correct status codes and response shapes
- Authentication and authorization work
- Error handling produces structured error responses
- Multi-step workflows work (import PO → parts created → stock updated → searchable)

### Contract Tests for ICE Integration

Since ICE is an external system we don't control, contract tests verify our assumptions about its API:
- Expected endpoints exist and return expected shapes
- Authentication works as expected
- Pagination behavior matches our adapter logic

These run against a real ICE instance in the test environment and catch breaking changes on ICE upgrades.

### Continuous Testing During Development

**Phase gate rule:** No phase is considered complete until:
1. All unit tests pass with > 90% domain logic coverage
2. All integration tests pass
3. All E2E tests for that phase's endpoints pass
4. Manual smoke test of the web UI for that phase's features

**Test-first workflow for AI agents:**
When a coding agent implements a new feature:
1. Write the port interface (or extend an existing one)
2. Write the in-memory fake for that port
3. Write unit tests for the domain logic
4. Implement the domain logic until tests pass
5. Write the real adapter
6. Write integration tests
7. Wire up the API endpoint
8. Write E2E test

This workflow is documented here so that any coding agent working on this project follows it. It's not a suggestion — it's the development protocol.

---

## 13. Deployment Architecture

### Infrastructure

```
┌─────────────────────────────────────────────────┐
│              A small cloud VPS                   │
│              (upgraded lab server)                │
│                                                  │
│  ┌────────────────────────────────────────────┐  │
│  │            Docker Compose                   │  │
│  │                                             │  │
│  │  ┌─────────────┐  ┌──────────────────────┐ │  │
│  │  │  lab-api     │  │  lab-frontend         │ │  │
│  │  │  (FastAPI)   │  │  (React + nginx)      │ │  │
│  │  │  :8000       │  │  :80/:443             │ │  │
│  │  └──────┬───────┘  └──────────────────────┘ │  │
│  │         │                                    │  │
│  │  ┌──────▼───────┐  ┌──────────────────────┐ │  │
│  │  │  postgres    │  │  ice                  │ │  │
│  │  │  :5432       │  │  (JBEI-ICE)           │ │  │
│  │  │              │  │  :8443                 │ │  │
│  │  └──────────────┘  └──────┬───────────────┘ │  │
│  │                           │                  │  │
│  │                    ┌──────▼───────────────┐  │  │
│  │                    │  ice-db (postgres)    │  │  │
│  │                    │  :5433               │  │  │
│  │                    └──────────────────────┘  │  │
│  └────────────────────────────────────────────┘  │
│                                                  │
│  A reverse proxy or tunnel (private access)      │
│  A reverse proxy or tunnel (public lab access)   │
│  Custom domain (planned, replaces tunnel later)  │
└─────────────────────────────────────────────────┘
```

### VPS Resource Considerations

**Decision (2026-03-05):** The lab admin will upgrade the cloud VPS from a 2GB RAM tier to a 4GB RAM tier (~€3/mo more). This provides comfortable headroom for all services including JBEI-ICE.

Estimated memory usage on the 4GB tier:
- PostgreSQL (lab platform): ~200MB RAM
- FastAPI: ~100MB RAM
- React frontend (nginx): ~50MB RAM
- JBEI-ICE (Java, deferred to final phase): ~500MB-1GB RAM
- ICE's PostgreSQL: ~200MB
- Headroom: ~1.5-2GB

**Total: ~1.5-2.5GB of 4GB.** Comfortable with room for growth.

### Development vs Production Workflow

**Decision (2026-03-05):** Development and testing happen in a development container environment. Deployment to VPS via git push + Docker Compose rebuild. The VPS runs only production containers — no build tools, test databases, or dev dependencies on production.

Workflow:
1. Claude Code develops in the development environment (local Docker Compose: FastAPI + PostgreSQL + React)
2. Tests run locally against local containers
3. Code pushed to git repository
4. Deploy to VPS: `git pull` + `docker compose up --build -d`
5. Database migrations run via Alembic on deploy

### Backup Strategy

**Decision (2026-03-05):** Automated backups to cloud storage.

**Decision (2026-03-05):** Dual backup strategy — automated daily to home server + manual monthly to cloud storage.

**Primary: Daily rsync to home server (automated)**
1. `pg_dump` → compressed SQL dump
2. GenBank files + uploaded attachments → tar archive
3. Both encrypted with GPG (symmetric key stored securely)
4. `rsync` over a reverse proxy or tunnel to a home server (encrypted in transit)
5. Backup verification log (size, checksum, transfer confirmation)

**Secondary: Monthly cloud storage archive (semi-automated)**
1. Monthly snapshot (first of each month) packaged and encrypted
2. `rclone sync` to a cloud storage account
3. Token refresh required ~every 90 days (manual browser auth)
4. The lab agent alerts the lab admin when refresh is needed
5. If cloud storage friction is too high, Backblaze B2 (~$5/TB/mo) as alternative

**Retention:**
- Home server: 30 daily backups + 12 monthly snapshots
- cloud storage: 12 monthly snapshots
- VPS local: last 7 days

**Restore testing:**
- Monthly automated restore test: download latest backup → decrypt → restore to throwaway database → verify row counts against production → report pass/fail

**ICE database (Phase 5):** Separate daily backup on same schedule, same destinations.

**Provider snapshots:** VPS-level snapshots as additional safety net (the cloud provider provides this natively).

---

## 14. Development Phases

### Phase 1: Foundation + Inventory (Weeks 1-2)

**Deliverables:**
- Project scaffolding (FastAPI + React + Docker Compose + PostgreSQL)
- Hexagonal architecture skeleton (ports, adapters, domain structure)
- Inventory module: Parts, StockItems, Locations, StockTransactions, Categories
- Purchasing-system CSV import (migrate existing 746 parts + 411 POs)
- Supplier and purchasing data (from existing InvenTree export)
- Basic web UI: inventory browser, part detail, category tree
- Dashboard shell (placeholder for future modules)
- Primer registry (simple: name, sequence, Tm, plasmid link, status)
- Authentication (token-based for agent, simple login for humans)
- Full test suite for inventory domain logic
- Deployment to a cloud VPS

**Exit criteria:**
- [ ] All 746 parts imported with correct categories
- [ ] Stock deduction works via API and UI
- [ ] Location hierarchy renders correctly
- [ ] Unit test coverage > 90% on domain logic
- [ ] Integration tests pass against real PostgreSQL
- [ ] E2E tests pass for all Phase 1 endpoints
- [ ] Agent can query inventory via API

### Phase 2: Experiments + Protocols + Plasmids (Weeks 3-4)

**Deliverables:**
- Experiment module: logging, material tracking, results attachments
- Protocol module: templates, versioning, step-by-step definitions
- Plasmid registry: local metadata + GenBank file storage + Open Vector Editor for in-browser maps
- Benchling GenBank import workflow (upload/ingest with diff detection)
- Freezer map: visual grid view for each freezer/storage unit
- Lab chores module: definitions, recurring schedules, rotation, completion tracking
- Equipment registry + maintenance logging
- Agent experiment intake endpoint
- Web UI: experiment log, protocol library, plasmid maps, freezer map, chore board

**Exit criteria:**
- [ ] Experiment logging deducts correct reagents from inventory
- [ ] Protocol versioning works (edit → new version, old experiments still reference old version)
- [ ] Plasmid registry displays interactive maps via OVE from GenBank files
- [ ] Benchling GenBank export → upload → ingest workflow works end-to-end
- [ ] Freezer map displays and allows click-to-view
- [ ] Chore rotation advances correctly on completion
- [ ] Full test suite for all Phase 2 modules
- [ ] Agent can log experiments via natural language → API

### Phase 3: Dashboards + Projects + Scanning (Weeks 5-6)

**Deliverables:**
- Barcode/QR scanning: browser-based, resolves to items
- QR code generation for internal items
- Spending dashboards: by category, supplier, month, burn rate analysis
- Budget allocation tracking (funding sources linked to spending)
- Project module: milestones, dependencies, Gantt chart
- Lab calendar: Google Calendar bidirectional sync
- Reorder suggestions based on consumption history
- Low stock alert notifications (to agent)

**Exit criteria:**
- [ ] Barcode scanning works from phone browser
- [ ] Dashboard charts render accurately from real data
- [ ] Budget tracking shows spend vs allocation per funding source
- [ ] Gantt chart correctly computes milestone dependencies
- [ ] Calendar sync creates/reads events without duplicates
- [ ] Reorder suggestions match manual analysis
- [ ] Full test suite for Phase 3 modules

### Phase 4: Onboarding + Agent + Backup (Weeks 7-8)

**Deliverables:**
- Onboarding module: role-based checklists, training progression tracking
- Ordering workflow: low stock → draft PO → approval → tracking
- **Lab agent deployment:** Separate AI agent instance with dedicated lab-assistant persona and BenchBuddy API skill
- **Automated backup system:** Daily PostgreSQL dumps + file backups → encrypted → synced to cloud storage via rclone
- Agent skill package (agent skill with full API client)
- Documentation: user guide, admin guide, agent skill README
- Data migration from InvenTree (decommission InvenTree)

**Exit criteria:**
- [ ] Onboarding checklists track progression correctly
- [ ] Lab agent operates as a separate AI agent instance with BenchBuddy skill
- [ ] Automated backups run daily and sync to cloud storage successfully
- [ ] Backup restore tested and verified
- [ ] Agent skill works as a drop-in agent skill
- [ ] InvenTree fully replaced (all data migrated, InvenTree container removed)
- [ ] User guide covers common workflows
- [ ] Full regression test suite passes

### Phase 5: JBEI-ICE Integration (Weeks 9-10)

**Deliverables:**
- JBEI-ICE deployment as Docker container
- ICE adapter implementation (replacing filesystem adapter for sequences)
- Bulk import of existing GenBank files into ICE
- ICE plasmid map viewer integration in web UI (replacing or supplementing OVE)
- Bidirectional sync: local plasmid metadata ↔ ICE entries
- Contract tests for ICE API

**Exit criteria:**
- [ ] ICE running and accessible from lab-api container
- [ ] All existing plasmids imported into ICE with correct annotations
- [ ] Plasmid maps render from ICE data
- [ ] Local metadata (freezer location, experiments, primers) still authoritative
- [ ] Contract tests pass against ICE API
- [ ] Fallback to local GenBank files works if ICE is down

### Ongoing: Iteration Based on Usage

After Phase 5, development shifts to feature requests and friction fixes based on actual lab usage. The modular architecture means new features are bounded additions, not architectural changes.

**Future enhancements (not phased yet):**
- Custom domain with proper TLS (replacing the reverse proxy or tunnel)
- Benchling auto-sync (if a method is found that doesn't violate their ToS)
- Mobile PWA optimizations
- Lab notebook compliance features (e-signatures, 21 CFR Part 11 if ever needed)
- Integration with flow cytometry analysis software
- Automated reagent ordering (direct supplier API integration)

---

## 15. Security Considerations

### Authentication & Authorization

**Model:** Token-based authentication with role-based access.

**Roles:**
- **Admin** (the lab admin): full access, user management, system configuration
- **Lab Member** (lab members): experiment logging, inventory queries, chore completion, protocol viewing. Can modify their own experiments but not others'.
- **Agent**: API access token with specific allowed endpoints. Rate-limited. Cannot modify user accounts or system configuration.
- **Read-Only** (optional): for collaborators who need to see data but not modify it

**Implementation:**
- JWT tokens for session management
- API keys for the agent (long-lived, rotatable)
- Passwords hashed with bcrypt
- HTTPS enforced (a reverse proxy or tunnel provides TLS, or Let's Encrypt if exposed directly)

### Network Security

**Decision (2026-03-05):** The web UI will be externally accessible. Initial deployment via a reverse proxy or tunnel; later migration to a custom domain with proper TLS.

- A reverse proxy or tunnel for initial external access (HTTPS with managed TLS)
- Custom domain planned for later (Let's Encrypt TLS, reverse proxy via nginx/Caddy)
- ICE accessible only from the lab-api container (not directly exposed)
- PostgreSQL accessible only from lab-api and ICE containers (not exposed)
- Rate limiting on public-facing endpoints
- CORS configured for the specific frontend domain

### Data Security

- No PHI or patient data in this system (it's a lab management tool, not a clinical system)
- Backup encryption at rest
- Audit log tamper-resistance (append-only table, no UPDATE/DELETE permissions for application role)

---

## 16. Open Questions

### Resolved (2026-03-05)

1. ✅ **VPS sizing.** The lab admin will upgrade the 2GB RAM tier → 4GB RAM tier.
2. ✅ **Lab agent deployment.** Separate AI agent instance (dedicated lab persona, own permissions).
3. ✅ **ICE timing.** Wanted, but lowest priority — Phase 5. Phases 1-4 use GenBank files + OVE.
4. ✅ **External access.** Yes — a reverse proxy or tunnel initially, custom domain later.
5. ✅ **Name.** Working name: **BenchBuddy**. May change later.
6. ✅ **Protocol transcription.** Yes — will transcribe existing protocols + ones the lab admin exports from Benchling.
7. ✅ **Benchling migration.** The lab admin can manually export GenBank files (this is how the current registry was built). Investigate secure sync method as future enhancement.
8. ✅ **Budget tracking.** Yes — track spending, build in budget allocation capability. Data model supports it from Phase 1; full UI in Phase 3.

### Remaining Open Questions

*(All major decisions resolved 2026-03-05. Minor items below.)*

1. **Protocol transcription scope.** The lab admin to provide/export protocols from Benchling as available. No priority order — transcribe as they come.

2. **Equipment details.** Some info on cloud storage. The lab admin to export/share when ready. System built from scratch.

### Resolved (2026-03-05, second round)

1. ✅ **Backup strategy:** Dual — rsync to home server (daily, automated via a reverse proxy or tunnel) + cloud storage monthly offsite archive (manual token refresh ~90 days, institutional OAuth2/MFA). Backblaze B2 as possible future alternative if cloud storage friction is too high.
2. ✅ **Lab agent persona:** Professional tone. Given a professional persona name.
3. ✅ **User accounts:** Ada Lovelace (admin), Grace Hopper, Alan Turing, Katherine Johnson, Rosalind Franklin + ability to create temporary accounts for rotating students.
4. ✅ **Protocol order:** No particular priority — transcribe as available.
5. ✅ **Freezer inventory:** Starting from scratch — full overhaul needed. System will be populated fresh.
6. ✅ **Equipment list:** Build from scratch. Some existing info on cloud storage to pull in.

---

## Appendix A: Repository Structure

```
lab-platform/
├── docker-compose.yml
├── docker-compose.dev.yml        # Dev overrides (hot reload, debug ports)
├── README.md
├── .env.example
│
├── backend/
│   ├── pyproject.toml
│   ├── alembic/                  # Database migrations
│   │   ├── alembic.ini
│   │   └── versions/
│   │
│   ├── src/
│   │   ├── main.py               # FastAPI app factory
│   │   ├── config.py             # Settings from environment
│   │   ├── dependencies.py       # Dependency injection wiring
│   │   │
│   │   ├── domain/               # ─── DOMAIN CORE (no framework deps) ───
│   │   │   ├── common/           # Shared: base entities, value objects, events
│   │   │   │   ├── entities.py   # BaseEntity (id, created, updated, audit)
│   │   │   │   ├── events.py     # EventBus port + domain event types
│   │   │   │   └── types.py      # Shared value objects (Money, Quantity, etc.)
│   │   │   │
│   │   │   ├── inventory/
│   │   │   │   ├── entities.py   # Part, StockItem, StockTransaction, Location
│   │   │   │   ├── services.py   # InventoryService (domain logic)
│   │   │   │   ├── ports.py      # InventoryRepository, LocationRepository
│   │   │   │   └── errors.py     # InsufficientStockError, etc.
│   │   │   │
│   │   │   ├── experiments/
│   │   │   │   ├── entities.py   # Experiment, ExperimentMaterial, Result
│   │   │   │   ├── services.py   # ExperimentService
│   │   │   │   ├── ports.py      # ExperimentRepository
│   │   │   │   └── errors.py
│   │   │   │
│   │   │   ├── protocols/
│   │   │   │   ├── entities.py   # Protocol, ProtocolVersion, ProtocolStep
│   │   │   │   ├── services.py   # ProtocolService
│   │   │   │   ├── ports.py      # ProtocolRepository
│   │   │   │   └── errors.py
│   │   │   │
│   │   │   ├── operations/
│   │   │   │   ├── entities.py   # Chore, ChoreCompletion, Equipment, MaintenanceLog
│   │   │   │   ├── services.py   # OperationsService
│   │   │   │   ├── ports.py      # ChoreRepository, EquipmentRepository
│   │   │   │   └── errors.py
│   │   │   │
│   │   │   ├── purchasing/
│   │   │   │   ├── entities.py   # PurchaseOrder, POLine, Supplier, SupplierPart
│   │   │   │   ├── services.py   # PurchasingService
│   │   │   │   ├── ports.py      # PurchaseRepository
│   │   │   │   └── errors.py
│   │   │   │
│   │   │   ├── projects/
│   │   │   │   ├── entities.py   # Project, Milestone
│   │   │   │   ├── services.py   # ProjectService
│   │   │   │   ├── ports.py      # ProjectRepository, CalendarAdapter
│   │   │   │   └── errors.py
│   │   │   │
│   │   │   ├── plasmids/
│   │   │   │   ├── entities.py   # Plasmid, Primer
│   │   │   │   ├── services.py   # PlasmidService
│   │   │   │   ├── ports.py      # PlasmidRepository, IceClient, SequenceFileStore
│   │   │   │   └── errors.py
│   │   │   │
│   │   │   └── people/
│   │   │       ├── entities.py   # Person, TrainingRecord, OnboardingChecklist
│   │   │       ├── services.py   # PeopleService
│   │   │       ├── ports.py      # PeopleRepository, TrainingRepository
│   │   │       └── errors.py
│   │   │
│   │   ├── adapters/             # ─── ADAPTERS (infrastructure) ───
│   │   │   ├── postgres/
│   │   │   │   ├── inventory.py  # PostgresInventoryRepository
│   │   │   │   ├── experiments.py
│   │   │   │   ├── protocols.py
│   │   │   │   ├── operations.py
│   │   │   │   ├── purchasing.py
│   │   │   │   ├── projects.py
│   │   │   │   ├── plasmids.py
│   │   │   │   ├── people.py
│   │   │   │   └── tables.py     # SQLAlchemy table definitions
│   │   │   │
│   │   │   ├── ice/
│   │   │   │   └── client.py     # JBEI-ICE REST API client
│   │   │   │
│   │   │   ├── google/
│   │   │   │   └── calendar.py   # Google Calendar adapter
│   │   │   │
│   │   │   ├── barcode/
│   │   │   │   └── generator.py  # QR/barcode generation
│   │   │   │
│   │   │   └── filesystem/
│   │   │       └── sequences.py  # GenBank file cache
│   │   │
│   │   └── api/                  # ─── API LAYER (FastAPI routers) ───
│   │       ├── v1/
│   │       │   ├── inventory.py
│   │       │   ├── experiments.py
│   │       │   ├── protocols.py
│   │       │   ├── operations.py
│   │       │   ├── purchasing.py
│   │       │   ├── projects.py
│   │       │   ├── plasmids.py
│   │       │   ├── people.py
│   │       │   └── agent.py      # Agent-specific endpoints
│   │       ├── schemas.py        # Pydantic request/response models
│   │       ├── auth.py           # Authentication middleware
│   │       └── errors.py         # Error handling middleware
│   │
│   └── tests/
│       ├── unit/                 # Domain tests with in-memory fakes
│       ├── integration/          # Adapter tests with real infrastructure
│       ├── e2e/                  # Full API request/response tests
│       ├── conftest.py           # Shared fixtures
│       └── fakes/                # In-memory port implementations for testing
│           ├── inventory.py
│           ├── experiments.py
│           └── ...
│
├── frontend/
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── src/
│   │   ├── App.tsx
│   │   ├── api/                  # API client (auto-generated from OpenAPI spec)
│   │   ├── components/
│   │   │   ├── common/           # Shared UI components
│   │   │   ├── inventory/
│   │   │   ├── experiments/
│   │   │   ├── freezer-map/
│   │   │   ├── protocols/
│   │   │   ├── operations/
│   │   │   ├── projects/
│   │   │   ├── dashboard/
│   │   │   └── scanner/
│   │   ├── pages/
│   │   └── hooks/
│   └── tests/
│
├── scripts/
│   ├── import_purchasing.py      # Purchasing-system CSV import script
│   ├── seed_dev_data.py          # Development seed data
│   └── generate_api_client.sh    # Regenerate frontend API client from OpenAPI spec
│
└── docs/
    ├── ARCHITECTURE.md           # This document
    ├── API.md                    # API documentation (supplemental to auto-generated)
    ├── USER-GUIDE.md             # End-user guide
    └── ADMIN-GUIDE.md            # Deployment and administration
```

---

## Appendix B: Data Migration Plan

### From InvenTree / the institutional purchasing system Export

Existing data in `/workspace/projects/lab-inventory/inventree-import/`:
- **746 parts** with IPN, name, description, category → `Part` entities
- **46 suppliers** with contact info → `Supplier` entities
- **746 supplier parts** with SKU, manufacturer, MPN, price → `SupplierPart` entities
- **411 purchase orders** with dates, status → `PurchaseOrder` entities
- **994 PO line items** with quantities, prices → `POLine` entities
- **31 categories** with hierarchy → `Category` entities

Migration script reads the existing CSVs and inserts into the new PostgreSQL schema. Idempotent — safe to re-run.

### From Plasmid Registry

Existing data in `/knowledge/work/lab/lab-wiki/plasmid-registry.md` and `/knowledge/work/lab/lab-wiki/plasmid-sequences/`:
- Plasmid names, descriptions, backbones, resistance markers → `Plasmid` entities
- GenBank files → cached in filesystem adapter, uploaded to ICE

### From Primer Registry

Existing primers (PRM_0001–PRM_0128) from the lab wiki → `Primer` entities with sequence, Tm, and plasmid associations.

---

*This document is living. Update it as design decisions evolve during implementation.*
