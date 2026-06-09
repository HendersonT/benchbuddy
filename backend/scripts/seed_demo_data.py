#!/usr/bin/env python3
"""Seed the DEMO database with 100% synthetic data.

This script is intended ONLY for the isolated demo deployment. It populates
every BenchBuddy entity with fictional content for a make-believe "Demo Lab"
(PI "Dr. Ada Marie"). It must NEVER reference any real lab, institution, or
member name.

Usage:
    python scripts/seed_demo_data.py            # idempotent seed (skip existing)
    python scripts/seed_demo_data.py --reset    # TRUNCATE all + reseed
"""
from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

# Ensure the backend src package is importable (mirror seed_dev_data.py)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters.postgres.tables import (  # noqa: E402
    board_columns,
    boards,
    budget_allocations,
    categories,
    equipment,
    experiment_materials,
    experiment_results,
    experiments,
    funding_sources,
    locations,
    maintenance_logs,
    metadata,
    milestones,
    notifications,
    parts,
    plasmids,
    po_lines,
    primers,
    projects,
    protocol_steps,
    protocol_versions,
    protocols,
    purchase_orders,
    stock_items,
    stock_transactions,
    supplier_parts,
    suppliers,
    task_assignees,
    tasks,
    users,
)

# ---------------------------------------------------------------------------
# Reset helper (write this exactly — it is the tricky part)
# ---------------------------------------------------------------------------

async def _truncate_all(conn) -> None:
    # Only truncate tables that BOTH the metadata knows about AND actually
    # exist in this database. A fresh `alembic upgrade head` does not
    # necessarily create every table in metadata.sorted_tables (known schema
    # drift: some prod tables were created out-of-band). Intersecting against
    # information_schema avoids "relation does not exist" on a clean demo DB.
    result = await conn.execute(
        sa.text(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public'"
        )
    )
    existing = {row[0] for row in result.fetchall()}
    tables = [
        t.name
        for t in metadata.sorted_tables
        if t.name != "alembic_version" and t.name in existing
    ]
    if not tables:
        return
    quoted = ", ".join(f'"{name}"' for name in tables)
    await conn.execute(sa.text(f"TRUNCATE {quoted} RESTART IDENTITY CASCADE"))


# ---------------------------------------------------------------------------
# Time helpers — anchor everything to "now" so demos always look current.
# ---------------------------------------------------------------------------

NOW = datetime.now(UTC)


def days(n: int) -> datetime:
    return NOW + timedelta(days=n)


# ---------------------------------------------------------------------------
# Pre-generated UUIDs so cross-table FKs resolve without round-trips.
# ---------------------------------------------------------------------------

# --- Users ---
U_ADMIN = uuid4()
U_DEMO = uuid4()
U_ROSA = uuid4()
U_KENJI = uuid4()

USERS = [
    {"id": U_ADMIN, "email": "admin@demo.lab", "name": "Demo Admin",
     "role": "admin", "password": "demo"},
    {"id": U_DEMO, "email": "demo@demo.lab", "name": "Demo User",
     "role": "lab_member", "password": "demo"},
    {"id": U_ROSA, "email": "rosa@demo.lab", "name": "Rosa Vega",
     "role": "lab_member", "password": "demo"},
    {"id": U_KENJI, "email": "kenji@demo.lab", "name": "Kenji Sato",
     "role": "lab_member", "password": "demo"},
]

# --- Locations ---
L_BUILDING = uuid4()
L_ROOM = uuid4()
L_FREEZER = uuid4()
L_SHELF = uuid4()
L_BOX = uuid4()

# --- Categories ---
C_REAGENTS = uuid4()
C_CONSUMABLES = uuid4()
C_ANTIBODIES = uuid4()
C_ENZYMES = uuid4()

# --- Suppliers ---
S_ACME = uuid4()
S_NOVA = uuid4()
S_BRIGHT = uuid4()
S_CEDAR = uuid4()

# --- Funding ---
F_STARTUP = uuid4()

# --- Protocols / versions ---
P_PEI = uuid4()
P_PEI_V1 = uuid4()
P_PEI_V2 = uuid4()
P_MINIPREP = uuid4()
P_MINIPREP_V1 = uuid4()
P_WESTERN = uuid4()
P_WESTERN_V1 = uuid4()

# --- Projects ---
PROJ_CD22 = uuid4()
PROJ_VECTOR = uuid4()

# --- Equipment ---
E_CENTRIFUGE = uuid4()
E_BSC = uuid4()
E_THERMOCYCLER = uuid4()

# --- Plasmids ---
PL_1 = uuid4()
PL_2 = uuid4()
PL_3 = uuid4()

# --- Board ---
BOARD = uuid4()

CANONICAL_STATUSES = [
    ("Backlog", "backlog"),
    ("To Do", "todo"),
    ("In Progress", "in_progress"),
    ("Blocked", "blocked"),
    ("Done", "done"),
    ("Cancelled", "cancelled"),
]


# ---------------------------------------------------------------------------
# Part catalog. 24 parts across the four categories with DEMO-#### IPNs.
# A few have a reorder_threshold above stock to drive low-stock alerts.
# ---------------------------------------------------------------------------

PART_DEFS = [
    # (name, category, units, cas, reorder_threshold)
    ("Fetal Bovine Serum (FBS)", C_REAGENTS, "mL", None, 100),
    ("DPBS, 1X", C_REAGENTS, "mL", None, 0),
    ("DMEM, High Glucose", C_REAGENTS, "mL", None, 500),
    ("OptiMEM Reduced Serum", C_REAGENTS, "mL", None, 0),
    ("Trypsin-EDTA 0.25%", C_REAGENTS, "mL", None, 0),
    ("Penicillin-Streptomycin", C_REAGENTS, "mL", None, 0),
    ("Sodium Chloride", C_REAGENTS, "g", "7647-14-5", 0),
    ("Tris Base", C_REAGENTS, "g", "77-86-1", 0),
    ("Glycerol", C_REAGENTS, "mL", "56-81-5", 0),
    ("PEI MAX Transfection Reagent", C_REAGENTS, "mg", None, 50),
    ("Serological Pipettes, 10 mL", C_CONSUMABLES, "each", None, 200),
    ("Serological Pipettes, 25 mL", C_CONSUMABLES, "each", None, 0),
    ("Microcentrifuge Tubes, 1.5 mL", C_CONSUMABLES, "each", None, 1000),
    ("PCR Tubes, 0.2 mL", C_CONSUMABLES, "each", None, 0),
    ("Filter Pipette Tips, 200 uL", C_CONSUMABLES, "each", None, 0),
    ("Cell Culture Dishes, 100 mm", C_CONSUMABLES, "each", None, 0),
    ("6-Well Plates", C_CONSUMABLES, "each", None, 0),
    ("Anti-FLAG Antibody", C_ANTIBODIES, "uL", None, 0),
    ("Anti-GFP Antibody", C_ANTIBODIES, "uL", None, 0),
    ("Goat Anti-Mouse HRP", C_ANTIBODIES, "uL", None, 0),
    ("Taq Polymerase", C_ENZYMES, "uL", None, 100),
    ("Q5 High-Fidelity Polymerase", C_ENZYMES, "uL", None, 0),
    ("T4 DNA Ligase", C_ENZYMES, "uL", None, 0),
    ("DpnI Restriction Enzyme", C_ENZYMES, "uL", None, 0),
]


def _ipn(i: int) -> str:
    return f"DEMO-{i + 1:04d}"


async def _exists(conn, table, **filters) -> bool:
    """Return True if a row matching all filters already exists."""
    clauses = [getattr(table.c, k) == v for k, v in filters.items()]
    result = await conn.execute(sa.select(table.c.id).where(*clauses))
    return result.first() is not None


# ---------------------------------------------------------------------------
# Main seed
# ---------------------------------------------------------------------------

async def seed(reset: bool = False) -> None:
    # Import settings + auth lazily so importing this module (e.g. in unit
    # tests that only check the public surface) does not require the full
    # runtime env (both pull in src.config which has required env vars).
    from src.api.auth import hash_password  # noqa: PLC0415
    from src.config import settings  # noqa: PLC0415

    engine = create_async_engine(settings.database_url, echo=False)

    # Stable per-run part id map (deterministic within a run so FKs resolve).
    part_ids: dict[int, UUID] = {i: uuid4() for i in range(len(PART_DEFS))}

    async with engine.begin() as conn:
        if reset:
            await _truncate_all(conn)

        # --- Users ---
        for u in USERS:
            if not reset and await _exists(conn, users, email=u["email"]):
                continue
            await conn.execute(
                sa.insert(users).values(
                    id=u["id"],
                    email=u["email"],
                    name=u["name"],
                    hashed_password=hash_password(u["password"]),
                    role=u["role"],
                    is_active=True,
                )
            )

        # --- Locations (Building -> Room -> Freezer -> Shelf -> Box grid) ---
        location_rows = [
            {"id": L_BUILDING, "name": "Demo Research Building", "location_type": "room",
             "parent_id": None, "row": None, "col": None, "temperature": "RT",
             "description": "Main demo building"},
            {"id": L_ROOM, "name": "Lab Room 100", "location_type": "room",
             "parent_id": L_BUILDING, "row": None, "col": None, "temperature": "RT",
             "description": "Primary lab space"},
            {"id": L_FREEZER, "name": "Freezer A (-80C)", "location_type": "freezer",
             "parent_id": L_ROOM, "row": None, "col": None, "temperature": "-80C",
             "description": "Ultra-low freezer"},
            {"id": L_SHELF, "name": "Shelf 2", "location_type": "shelf",
             "parent_id": L_FREEZER, "row": None, "col": None, "temperature": "-80C",
             "description": "Second shelf"},
            {"id": L_BOX, "name": "Box A1 (9x9)", "location_type": "box",
             "parent_id": L_SHELF, "row": 9, "col": 9, "temperature": "-80C",
             "description": "9x9 storage box for the freezer map"},
        ]
        for loc in location_rows:
            if not reset and await _exists(conn, locations, name=loc["name"]):
                continue
            await conn.execute(sa.insert(locations).values(**loc))

        # --- Categories ---
        category_rows = [
            {"id": C_REAGENTS, "name": "Reagents", "description": "Buffers, media, chemicals"},
            {"id": C_CONSUMABLES, "name": "Consumables", "description": "Tips, tubes, plates"},
            {"id": C_ANTIBODIES, "name": "Antibodies",
             "description": "Primary + secondary antibodies"},
            {"id": C_ENZYMES, "name": "Enzymes", "description": "Polymerases, ligases, nucleases"},
        ]
        for cat in category_rows:
            if not reset and await _exists(conn, categories, name=cat["name"]):
                continue
            await conn.execute(sa.insert(categories).values(**cat))

        # --- Suppliers ---
        supplier_rows = [
            {"id": S_ACME, "name": "Acme BioReagents", "description": "General reagent supplier",
             "website": "https://acme-bio.demo", "phone": "555-0100", "address": "1 Demo Way"},
            {"id": S_NOVA, "name": "NovaLab Supply", "description": "Plasticware + consumables",
             "website": "https://novalab.demo", "phone": "555-0200", "address": "2 Demo Way"},
            {"id": S_BRIGHT, "name": "Brightline Antibodies", "description": "Antibody specialist",
             "website": "https://brightline.demo", "phone": "555-0300", "address": "3 Demo Way"},
            {"id": S_CEDAR, "name": "Cedar Enzymatics", "description": "Molecular biology enzymes",
             "website": "https://cedar-enz.demo", "phone": "555-0400", "address": "4 Demo Way"},
        ]
        for sup in supplier_rows:
            if not reset and await _exists(conn, suppliers, name=sup["name"]):
                continue
            await conn.execute(sa.insert(suppliers).values(**sup))

        # --- Parts ---
        # Map category -> default supplier for supplier_parts.
        cat_supplier = {
            C_REAGENTS: S_ACME,
            C_CONSUMABLES: S_NOVA,
            C_ANTIBODIES: S_BRIGHT,
            C_ENZYMES: S_CEDAR,
        }
        for i, (name, cat, units, cas, threshold) in enumerate(PART_DEFS):
            ipn = _ipn(i)
            if not reset:
                row = await conn.execute(sa.select(parts.c.id).where(parts.c.ipn == ipn))
                existing = row.first()
                if existing:
                    part_ids[i] = existing[0]
                    continue
            await conn.execute(
                sa.insert(parts).values(
                    id=part_ids[i],
                    ipn=ipn,
                    name=name,
                    description=f"{name} (synthetic demo catalog entry)",
                    category_id=cat,
                    units=units,
                    cas_number=cas,
                    reorder_threshold=threshold,
                    notes="",
                    is_archived=False,
                )
            )
            # One supplier_part per part.
            await conn.execute(
                sa.insert(supplier_parts).values(
                    id=uuid4(),
                    part_id=part_ids[i],
                    supplier_id=cat_supplier[cat],
                    sku=f"SKU-{i + 1:04d}",
                    manufacturer="DemoMfg",
                    mpn=f"MPN-{i + 1:04d}",
                    price=round(10 + i * 3.5, 2),
                    pack_size="1 unit",
                    note="",
                )
            )

        # --- Stock items + transactions ---
        # 1-2 stock items per part; a couple expiring soon; received ledger entry.
        if reset or not await _exists(conn, stock_items, lot_number="DEMO-LOT-0001"):
            for i, (name, cat, units, cas, threshold) in enumerate(PART_DEFS):
                # Base quantity intentionally low for threshold parts to trip alerts.
                qty = 25 if threshold > 0 else 250
                expiry = days(14) if i in (0, 9, 20) else days(365)
                si_id = uuid4()
                await conn.execute(
                    sa.insert(stock_items).values(
                        id=si_id,
                        part_id=part_ids[i],
                        quantity=qty,
                        lot_number=f"DEMO-LOT-{i + 1:04d}",
                        expiry_date=expiry,
                        location_id=L_BOX,
                        status="in_stock",
                        notes="",
                    )
                )
                await conn.execute(
                    sa.insert(stock_transactions).values(
                        id=uuid4(),
                        stock_item_id=si_id,
                        transaction_type="received",
                        quantity=qty,
                        reason="Initial demo stock received",
                        experiment_id=None,
                        performed_by="Demo Admin",
                    )
                )
                # A second stock item for a handful of parts.
                if i < 4:
                    si2 = uuid4()
                    await conn.execute(
                        sa.insert(stock_items).values(
                            id=si2,
                            part_id=part_ids[i],
                            quantity=qty * 2,
                            lot_number=f"DEMO-LOT-{i + 1:04d}-B",
                            expiry_date=days(400),
                            location_id=L_BOX,
                            status="in_stock",
                            notes="Backup lot",
                        )
                    )
                    await conn.execute(
                        sa.insert(stock_transactions).values(
                            id=uuid4(),
                            stock_item_id=si2,
                            transaction_type="received",
                            quantity=qty * 2,
                            reason="Backup lot received",
                            experiment_id=None,
                            performed_by="Demo Admin",
                        )
                    )

        # --- Purchase orders + lines ---
        po_defs = [
            ("DEMO-PO-0001", S_ACME, days(-90), [(0, 5, 89.50), (2, 3, 42.00)]),
            ("DEMO-PO-0002", S_NOVA, days(-45), [(10, 10, 15.25), (12, 20, 6.10)]),
            ("DEMO-PO-0003", S_CEDAR, days(-15), [(20, 4, 120.00), (21, 2, 240.00)]),
        ]
        for ref, supplier_id, order_date, lines in po_defs:
            if not reset and await _exists(conn, purchase_orders, reference=ref):
                continue
            po_id = uuid4()
            await conn.execute(
                sa.insert(purchase_orders).values(
                    id=po_id,
                    supplier_id=supplier_id,
                    reference=ref,
                    order_date=order_date,
                    status="received",
                    notes="Synthetic demo PO",
                    is_archived=False,
                )
            )
            for part_idx, quantity, price in lines:
                await conn.execute(
                    sa.insert(po_lines).values(
                        id=uuid4(),
                        purchase_order_id=po_id,
                        part_id=part_ids[part_idx],
                        quantity=quantity,
                        price=price,
                        received=quantity,
                        notes="",
                    )
                )

        # --- Funding source + allocations ---
        if reset or not await _exists(conn, funding_sources, name="Demo Startup Fund"):
            await conn.execute(
                sa.insert(funding_sources).values(
                    id=F_STARTUP,
                    name="Demo Startup Fund",
                    total_amount=50000,
                    start_date=days(-180),
                    end_date=days(540),
                    status="active",
                    notes="Synthetic demo funding source",
                )
            )
            await conn.execute(
                sa.insert(budget_allocations).values(
                    id=uuid4(),
                    funding_source_id=F_STARTUP,
                    category="reagents",
                    amount=30000,
                    period="FY2026",
                )
            )
            await conn.execute(
                sa.insert(budget_allocations).values(
                    id=uuid4(),
                    funding_source_id=F_STARTUP,
                    category="consumables",
                    amount=20000,
                    period="FY2026",
                )
            )

        # --- Protocols + versions + steps ---
        # PEI Transfection (Demo) — 2 versions to show immutable versioning.
        if reset or not await _exists(conn, protocols, name="PEI Transfection (Demo)"):
            await conn.execute(
                sa.insert(protocols).values(
                    id=P_PEI,
                    name="PEI Transfection (Demo)",
                    description="Polyethylenimine-based transient transfection.",
                    category="molecular_biology",
                    author="Dr. Ada Marie",
                    is_archived=False,
                    current_version=2,
                )
            )
            await conn.execute(
                sa.insert(protocol_versions).values(
                    id=P_PEI_V1,
                    protocol_id=P_PEI,
                    version=1,
                    changelog="Initial version.",
                    created_by="Dr. Ada Marie",
                )
            )
            await conn.execute(
                sa.insert(protocol_steps).values(
                    id=uuid4(),
                    protocol_version_id=P_PEI_V1,
                    step_order=1,
                    title="Prepare DNA:PEI mix",
                    description="Combine plasmid DNA with PEI in OptiMEM.",
                    duration_minutes=15,
                    warnings="Work in the biosafety cabinet.",
                    expected_materials=[
                        {"part_id": str(part_ids[3]), "quantity": 600, "unit": "uL"},
                        {"part_id": str(part_ids[9]), "quantity": 18, "unit": "uL"},
                    ],
                    expected_equipment=["Biosafety Cabinet"],
                )
            )
            await conn.execute(
                sa.insert(protocol_steps).values(
                    id=uuid4(),
                    protocol_version_id=P_PEI_V1,
                    step_order=2,
                    title="Add to cells",
                    description="Add the mix dropwise to 6-well plates.",
                    duration_minutes=10,
                    warnings="",
                    expected_materials=[
                        {"part_id": str(part_ids[16]), "quantity": 1, "unit": "each"},
                    ],
                    expected_equipment=[],
                )
            )
            # Version 2 — refined ratio.
            await conn.execute(
                sa.insert(protocol_versions).values(
                    id=P_PEI_V2,
                    protocol_id=P_PEI,
                    version=2,
                    changelog="Adjusted PEI:DNA ratio to 3:1; added incubation note.",
                    created_by="Dr. Ada Marie",
                )
            )
            await conn.execute(
                sa.insert(protocol_steps).values(
                    id=uuid4(),
                    protocol_version_id=P_PEI_V2,
                    step_order=1,
                    title="Prepare DNA:PEI mix (3:1)",
                    description="Combine plasmid DNA with PEI at a 3:1 ratio in OptiMEM.",
                    duration_minutes=15,
                    warnings="Work in the biosafety cabinet.",
                    expected_materials=[
                        {"part_id": str(part_ids[3]), "quantity": 600, "unit": "uL"},
                        {"part_id": str(part_ids[9]), "quantity": 24, "unit": "uL"},
                    ],
                    expected_equipment=["Biosafety Cabinet"],
                )
            )
            await conn.execute(
                sa.insert(protocol_steps).values(
                    id=uuid4(),
                    protocol_version_id=P_PEI_V2,
                    step_order=2,
                    title="Incubate and add to cells",
                    description="Incubate 15 min, then add dropwise to 6-well plates.",
                    duration_minutes=25,
                    warnings="",
                    expected_materials=[
                        {"part_id": str(part_ids[16]), "quantity": 1, "unit": "each"},
                    ],
                    expected_equipment=[],
                )
            )

        # Plasmid Miniprep (Demo) — single version.
        if reset or not await _exists(conn, protocols, name="Plasmid Miniprep (Demo)"):
            await conn.execute(
                sa.insert(protocols).values(
                    id=P_MINIPREP,
                    name="Plasmid Miniprep (Demo)",
                    description="Small-scale plasmid DNA isolation.",
                    category="molecular_biology",
                    author="Rosa Vega",
                    is_archived=False,
                    current_version=1,
                )
            )
            await conn.execute(
                sa.insert(protocol_versions).values(
                    id=P_MINIPREP_V1,
                    protocol_id=P_MINIPREP,
                    version=1,
                    changelog="Initial version.",
                    created_by="Rosa Vega",
                )
            )
            await conn.execute(
                sa.insert(protocol_steps).values(
                    id=uuid4(),
                    protocol_version_id=P_MINIPREP_V1,
                    step_order=1,
                    title="Resuspend and lyse",
                    description="Resuspend the pellet, then add lysis buffer.",
                    duration_minutes=10,
                    warnings="Do not vortex after lysis.",
                    expected_materials=[],
                    expected_equipment=["Microcentrifuge"],
                )
            )

        # Western Blot (Demo) — single version.
        if reset or not await _exists(conn, protocols, name="Western Blot (Demo)"):
            await conn.execute(
                sa.insert(protocols).values(
                    id=P_WESTERN,
                    name="Western Blot (Demo)",
                    description="Protein detection by immunoblotting.",
                    category="assay",
                    author="Kenji Sato",
                    is_archived=False,
                    current_version=1,
                )
            )
            await conn.execute(
                sa.insert(protocol_versions).values(
                    id=P_WESTERN_V1,
                    protocol_id=P_WESTERN,
                    version=1,
                    changelog="Initial version.",
                    created_by="Kenji Sato",
                )
            )
            await conn.execute(
                sa.insert(protocol_steps).values(
                    id=uuid4(),
                    protocol_version_id=P_WESTERN_V1,
                    step_order=1,
                    title="Probe with primary antibody",
                    description="Incubate membrane with anti-FLAG antibody overnight.",
                    duration_minutes=720,
                    warnings="",
                    expected_materials=[
                        {"part_id": str(part_ids[17]), "quantity": 5, "unit": "uL"},
                    ],
                    expected_equipment=[],
                )
            )

        # --- Projects + milestones ---
        if reset or not await _exists(conn, projects, name="CD22 Constructs (Demo)"):
            await conn.execute(
                sa.insert(projects).values(
                    id=PROJ_CD22,
                    name="CD22 Constructs (Demo)",
                    description="Build and validate synthetic CD22 constructs.",
                    status="active",
                    pi="Dr. Ada Marie",
                    start_date=days(-60),
                    target_end_date=days(120),
                    actual_end_date=None,
                    notes="Synthetic demo project",
                    is_archived=False,
                )
            )
            # 4 milestones with a dependency chain.
            m1 = uuid4()
            m2 = uuid4()
            m3 = uuid4()
            m4 = uuid4()
            milestone_rows = [
                {"id": m1, "title": "Design constructs", "status": "completed",
                 "due_date": days(-40), "completed_date": days(-42), "sort_order": 1,
                 "dependencies": [], "assigned_to": "Rosa Vega"},
                {"id": m2, "title": "Clone constructs", "status": "in_progress",
                 "due_date": days(10), "completed_date": None, "sort_order": 2,
                 "dependencies": [str(m1)], "assigned_to": "Kenji Sato"},
                {"id": m3, "title": "Validate expression", "status": "pending",
                 "due_date": days(45), "completed_date": None, "sort_order": 3,
                 "dependencies": [str(m2)], "assigned_to": "Demo User"},
                {"id": m4, "title": "Functional assay", "status": "blocked",
                 "due_date": days(90), "completed_date": None, "sort_order": 4,
                 "dependencies": [str(m3)], "assigned_to": "Demo User"},
            ]
            for m in milestone_rows:
                await conn.execute(
                    sa.insert(milestones).values(
                        id=m["id"],
                        project_id=PROJ_CD22,
                        title=m["title"],
                        description=f"{m['title']} — synthetic milestone.",
                        status=m["status"],
                        due_date=m["due_date"],
                        completed_date=m["completed_date"],
                        sort_order=m["sort_order"],
                        dependencies=m["dependencies"],
                        assigned_to=m["assigned_to"],
                        notes="",
                    )
                )

        if reset or not await _exists(conn, projects, name="Vector Optimization (Demo)"):
            await conn.execute(
                sa.insert(projects).values(
                    id=PROJ_VECTOR,
                    name="Vector Optimization (Demo)",
                    description="Optimize transfection vectors for higher yield.",
                    status="active",
                    pi="Dr. Ada Marie",
                    start_date=days(-30),
                    target_end_date=days(150),
                    actual_end_date=None,
                    notes="Synthetic demo project",
                    is_archived=False,
                )
            )
            await conn.execute(
                sa.insert(milestones).values(
                    id=uuid4(),
                    project_id=PROJ_VECTOR,
                    title="Baseline transfection efficiency",
                    description="Establish baseline efficiency.",
                    status="in_progress",
                    due_date=days(20),
                    completed_date=None,
                    sort_order=1,
                    dependencies=[],
                    assigned_to="Rosa Vega",
                    notes="",
                )
            )

        # --- Experiments + materials + results ---
        if reset or not await _exists(conn, experiments, title="PEI transfection of pDEMO-1"):
            exp_defs = [
                {
                    "id": uuid4(),
                    "title": "PEI transfection of pDEMO-1",
                    "date": days(-7),
                    "experimenter": "Demo User",
                    "protocol_version_id": P_PEI_V2,
                    "project_id": PROJ_CD22,
                    "status": "completed",
                    "notes": "6-well plates, 3:1 PEI ratio.",
                    "materials": [
                        (3, 600, 590, "uL"),
                        (9, 24, 24, "mg"),
                    ],
                    "results": [
                        ("text_note", "Observation", "Good GFP signal at 48h."),
                    ],
                },
                {
                    "id": uuid4(),
                    "title": "Miniprep of pDEMO-2",
                    "date": days(-5),
                    "experimenter": "Rosa Vega",
                    "protocol_version_id": P_MINIPREP_V1,
                    "project_id": PROJ_CD22,
                    "status": "completed",
                    "notes": "Yield 280 ng/uL.",
                    "materials": [],
                    "results": [
                        ("measurement", "Concentration", "Nanodrop reading."),
                    ],
                },
                {
                    "id": uuid4(),
                    "title": "Western blot for FLAG tag",
                    "date": days(-3),
                    "experimenter": "Kenji Sato",
                    "protocol_version_id": P_WESTERN_V1,
                    "project_id": PROJ_VECTOR,
                    "status": "in_progress",
                    "notes": "Primary antibody incubating overnight.",
                    "materials": [
                        (17, 5, 5, "uL"),
                    ],
                    "results": [],
                },
                {
                    "id": uuid4(),
                    "title": "Trial transfection (failed)",
                    "date": days(-12),
                    "experimenter": "Demo User",
                    "protocol_version_id": P_PEI_V1,
                    "project_id": None,
                    "status": "failed",
                    "notes": "Low cell viability; repeat needed.",
                    "materials": [
                        (3, 600, 600, "uL"),
                    ],
                    "results": [
                        ("text_note", "Failure note", "Cells detached; likely over-confluent."),
                    ],
                },
                {
                    "id": uuid4(),
                    "title": "Cell expansion run",
                    "date": days(-1),
                    "experimenter": "Rosa Vega",
                    "protocol_version_id": None,
                    "project_id": PROJ_VECTOR,
                    "status": "in_progress",
                    "notes": "Routine expansion.",
                    "materials": [
                        (2, 500, 480, "mL"),
                        (0, 50, 50, "mL"),
                    ],
                    "results": [],
                },
            ]
            for exp in exp_defs:
                await conn.execute(
                    sa.insert(experiments).values(
                        id=exp["id"],
                        title=exp["title"],
                        date=exp["date"],
                        experimenter=exp["experimenter"],
                        protocol_version_id=exp["protocol_version_id"],
                        project_id=exp["project_id"],
                        status=exp["status"],
                        notes=exp["notes"],
                        tags=["demo"],
                    )
                )
                for part_idx, planned, actual, unit in exp["materials"]:
                    await conn.execute(
                        sa.insert(experiment_materials).values(
                            id=uuid4(),
                            experiment_id=exp["id"],
                            part_id=part_ids[part_idx],
                            stock_item_id=None,
                            planned_quantity=planned,
                            actual_quantity=actual,
                            unit=unit,
                            lot_number=None,
                            notes="",
                        )
                    )
                for rtype, rtitle, rdesc in exp["results"]:
                    await conn.execute(
                        sa.insert(experiment_results).values(
                            id=uuid4(),
                            experiment_id=exp["id"],
                            result_type=rtype,
                            title=rtitle,
                            description=rdesc,
                            file_path=None,
                            data=None,
                        )
                    )

        # --- Equipment + maintenance logs ---
        if reset or not await _exists(conn, equipment, name="Tabletop Centrifuge (Demo)"):
            equip_defs = [
                {
                    "id": E_CENTRIFUGE,
                    "name": "Tabletop Centrifuge (Demo)",
                    "model": "Spin-5000",
                    "serial_number": "DEMO-CF-001",
                    "manufacturer": "DemoMfg",
                    "status": "operational",
                    "certification_expiry": days(200),
                    "maint": ("preventive", "Rotor inspection and balance check."),
                },
                {
                    "id": E_BSC,
                    "name": "Biosafety Cabinet (Demo)",
                    "model": "CleanFlow-II",
                    "serial_number": "DEMO-BSC-001",
                    "manufacturer": "DemoMfg",
                    "status": "operational",
                    # Near-expiry cert to drive alerts (~20 days out).
                    "certification_expiry": days(20),
                    "maint": ("certification", "Annual airflow certification."),
                },
                {
                    "id": E_THERMOCYCLER,
                    "name": "Thermocycler (Demo)",
                    "model": "PCR-Pro",
                    "serial_number": "DEMO-TC-001",
                    "manufacturer": "DemoMfg",
                    "status": "needs_maintenance",
                    "certification_expiry": days(300),
                    "maint": ("corrective", "Replace worn heating block lid."),
                },
            ]
            for eq in equip_defs:
                await conn.execute(
                    sa.insert(equipment).values(
                        id=eq["id"],
                        name=eq["name"],
                        model=eq["model"],
                        serial_number=eq["serial_number"],
                        manufacturer=eq["manufacturer"],
                        location_id=L_ROOM,
                        status=eq["status"],
                        purchase_date=days(-400),
                        warranty_expiry=days(330),
                        certification_expiry=eq["certification_expiry"],
                        notes="Synthetic demo equipment",
                        is_archived=False,
                    )
                )
                mtype, mdesc = eq["maint"]
                await conn.execute(
                    sa.insert(maintenance_logs).values(
                        id=uuid4(),
                        equipment_id=eq["id"],
                        maintenance_type=mtype,
                        description=mdesc,
                        performed_by="Demo Admin",
                        performed_at=days(-30),
                        next_due=days(150),
                        cost=120.0,
                        notes="",
                    )
                )

        # --- Plasmids + primers ---
        if reset or not await _exists(conn, plasmids, name="pDEMO-1"):
            plasmid_defs = [
                {"id": PL_1, "name": "pDEMO-1", "backbone": "pUC19",
                 "resistance": "Ampicillin", "size_bp": 5400,
                 "insert": "GFP reporter", "creator": "Rosa Vega"},
                {"id": PL_2, "name": "pDEMO-2", "backbone": "pcDNA3.1",
                 "resistance": "Kanamycin", "size_bp": 6100,
                 "insert": "CD22 ectodomain", "creator": "Kenji Sato"},
                {"id": PL_3, "name": "pDEMO-3", "backbone": "lentiCRISPR",
                 "resistance": "Puromycin", "size_bp": 13200,
                 "insert": "sgRNA cassette", "creator": "Demo User"},
            ]
            for pl in plasmid_defs:
                await conn.execute(
                    sa.insert(plasmids).values(
                        id=pl["id"],
                        name=pl["name"],
                        description=f"{pl['name']} — synthetic demo plasmid.",
                        backbone=pl["backbone"],
                        resistance=pl["resistance"],
                        insert_description=pl["insert"],
                        creator=pl["creator"],
                        size_bp=pl["size_bp"],
                        genbank_filename=None,
                        location_id=L_BOX,
                        is_archived=False,
                        tags=["demo"],
                        lab_id=None,
                        status="confirmed",
                    )
                )
            primer_defs = [
                ("DEMO_0001_F", "ACGTACGTACGTACGTACGT", PL_1, "forward", "sequencing", 58.2),
                ("DEMO_0001_R", "TGCATGCATGCATGCATGCA", PL_1, "reverse", "sequencing", 57.8),
                ("DEMO_0002_F", "GGGCCCAAATTTGGGCCCAA", PL_2, "forward", "cloning", 62.1),
                ("DEMO_0003_F", "CCGGAATTCCGGAATTCCGG", PL_3, "forward", "diagnostic", 60.5),
            ]
            for name, seq, plasmid_id, direction, purpose, tm in primer_defs:
                await conn.execute(
                    sa.insert(primers).values(
                        id=uuid4(),
                        name=name,
                        sequence=seq,
                        description=f"{name} — synthetic demo primer.",
                        melting_temp=tm,
                        plasmid_id=plasmid_id,
                        direction=direction,
                        purpose=purpose,
                    )
                )

        # --- Board + columns + tasks + assignees ---
        if reset or not await _exists(conn, boards, name="Demo Board"):
            await conn.execute(
                sa.insert(boards).values(
                    id=BOARD,
                    name="Demo Board",
                    slug="demo-board",
                    description="Synthetic demo task board.",
                    owner_id=U_ADMIN,
                    filter_json={},
                    is_archived=False,
                )
            )
            for order, (col_name, semantic) in enumerate(CANONICAL_STATUSES):
                await conn.execute(
                    sa.insert(board_columns).values(
                        id=uuid4(),
                        board_id=BOARD,
                        name=col_name,
                        semantic_status=semantic,
                        sort_order=order,
                        wip_limit=None,
                    )
                )
            task_defs = [
                ("Order more FBS", "todo", 2, days(7), [U_DEMO]),
                ("Prep transfection plates", "in_progress", 3, days(2), [U_DEMO, U_ROSA]),
                ("Sequence pDEMO-2", "in_progress", 2, days(5), [U_KENJI]),
                ("Calibrate centrifuge", "blocked", 4, days(-1), [U_ROSA]),
                ("Restock pipette tips", "done", 3, days(-3), [U_DEMO]),
                ("Update lab safety binder", "todo", 5, days(14), [U_ADMIN]),
            ]
            for order, (title, status, priority, due, assignees) in enumerate(task_defs):
                t_id = uuid4()
                await conn.execute(
                    sa.insert(tasks).values(
                        id=t_id,
                        title=title,
                        description=f"{title} — synthetic demo task.",
                        status=status,
                        priority=priority,
                        due_date=due,
                        start_date=None,
                        completed_at=days(-2) if status == "done" else None,
                        parent_task_id=None,
                        sort_order=order,
                        recurrence_kind="none",
                        recurrence_interval_days=None,
                        recurrence_until=None,
                        rotation_user_ids=[],
                        current_rotation_index=0,
                        last_completed_at=None,
                        last_completed_by=None,
                        spawned_from_task_id=None,
                        tags=["demo"],
                        is_archived=False,
                        due_soon_emitted_at=None,
                        overdue_emitted_at=None,
                    )
                )
                for uid in assignees:
                    await conn.execute(
                        sa.insert(task_assignees).values(
                            task_id=t_id,
                            user_id=uid,
                            assigned_by=U_ADMIN,
                        )
                    )

        # --- Notifications for demo@demo.lab ---
        if reset or not await _exists(conn, notifications, user_id=U_DEMO):
            notif_defs = [
                ("low_stock", "Low stock: FBS",
                 "FBS has dropped below its reorder threshold.", "part"),
                ("task_assigned", "Task assigned",
                 "You were assigned 'Prep transfection plates'.", "task"),
                ("experiment_milestone", "Experiment complete",
                 "PEI transfection of pDEMO-1 was marked complete.", "experiment"),
            ]
            for ntype, title, message, entity_type in notif_defs:
                await conn.execute(
                    sa.insert(notifications).values(
                        id=uuid4(),
                        user_id=U_DEMO,
                        type=ntype,
                        title=title,
                        message=message,
                        channel="in_app",
                        related_entity_type=entity_type,
                        related_entity_id=None,
                        read_at=None,
                    )
                )

    await engine.dispose()
    print("Demo seed complete!" + (" (reset)" if reset else ""))


if __name__ == "__main__":
    reset_flag = "--reset" in sys.argv
    asyncio.run(seed(reset=reset_flag))
