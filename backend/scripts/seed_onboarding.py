#!/usr/bin/env python3
"""Seed default onboarding checklists for the Example Lab.

This is one-time setup data — safe to re-run (idempotent on checklist name).

Usage:
    cd backend
    python scripts/seed_onboarding.py

Requires DATABASE_URL and AGENT_API_KEY environment variables.
"""

from __future__ import annotations

import asyncio
import os
import sys

# Ensure the backend package is importable when run from the backend/ dir.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine
from uuid import uuid4
from datetime import datetime, timezone

from src.adapters.postgres.tables import onboarding_checklists, checklist_items


# ---------------------------------------------------------------------------
# Checklist definitions
# ---------------------------------------------------------------------------

CHECKLISTS: list[dict] = [
    {
        "name": "New Lab Member - General",
        "role": "research_associate",
        "description": "Standard onboarding checklist for new Example Lab members",
        "items": [
            # Safety
            {"title": "Complete lab safety training", "category": "safety", "required": True, "estimated_minutes": 120, "order_index": 0},
            {"title": "Review chemical hygiene plan", "category": "safety", "required": True, "estimated_minutes": 30, "order_index": 1},
            {"title": "Learn emergency procedures and exits", "category": "safety", "required": True, "estimated_minutes": 15, "order_index": 2},
            {"title": "Locate fire extinguishers and safety shower", "category": "safety", "required": True, "estimated_minutes": 10, "order_index": 3},
            # Access
            {"title": "Get building keycard", "category": "access", "required": True, "estimated_minutes": 30, "order_index": 4},
            {"title": "Complete BSC certification", "category": "access", "required": True, "estimated_minutes": 60, "order_index": 5},
            {"title": "Complete IRB training (if human subjects)", "category": "access", "required": False, "estimated_minutes": 120, "order_index": 6},
            {"title": "Request IT account and VPN access", "category": "access", "required": True, "estimated_minutes": 15, "order_index": 7},
            # Equipment
            {"title": "Tour of lab equipment", "category": "equipment", "required": True, "estimated_minutes": 60, "order_index": 8},
            {"title": "Demonstrate BSC use", "category": "equipment", "required": True, "estimated_minutes": 30, "order_index": 9},
            {"title": "Demonstrate centrifuge operation", "category": "equipment", "required": True, "estimated_minutes": 15, "order_index": 10},
            {"title": "Demonstrate flow cytometer protocol", "category": "equipment", "required": False, "estimated_minutes": 45, "order_index": 11},
            # Protocols
            {"title": "Read CAR-T culture protocol", "category": "protocols", "required": True, "estimated_minutes": 30, "order_index": 12},
            {"title": "Read lentiviral production SOP", "category": "protocols", "required": True, "estimated_minutes": 30, "order_index": 13},
            {"title": "Review freezer map and storage locations", "category": "protocols", "required": True, "estimated_minutes": 15, "order_index": 14},
            # Admin
            {"title": "Add to lab Slack/Teams", "category": "admin", "required": True, "estimated_minutes": 5, "order_index": 15},
            {"title": "Add to lab calendar", "category": "admin", "required": True, "estimated_minutes": 5, "order_index": 16},
            {"title": "Set up BenchBuddy account", "category": "admin", "required": True, "estimated_minutes": 10, "order_index": 17},
        ],
    },
    {
        "name": "Med Student Rotation",
        "role": "med_student",
        "description": "Abbreviated checklist for medical student rotations",
        "items": [
            # Safety
            {"title": "Complete lab safety training", "category": "safety", "required": True, "estimated_minutes": 120, "order_index": 0},
            {"title": "Learn emergency procedures", "category": "safety", "required": True, "estimated_minutes": 15, "order_index": 1},
            # Equipment
            {"title": "BSC orientation", "category": "equipment", "required": True, "estimated_minutes": 30, "order_index": 2},
            {"title": "Pipetting basics", "category": "equipment", "required": True, "estimated_minutes": 30, "order_index": 3},
            # Protocols
            {"title": "Read assigned project protocol", "category": "protocols", "required": True, "estimated_minutes": 30, "order_index": 4},
            # Admin
            {"title": "Add to lab calendar", "category": "admin", "required": True, "estimated_minutes": 5, "order_index": 5},
        ],
    },
]


async def seed() -> None:
    database_url = os.environ.get("DATABASE_URL", "")
    if not database_url:
        print("ERROR: DATABASE_URL not set")
        sys.exit(1)

    engine = create_async_engine(database_url, echo=False)

    try:
        async with engine.begin() as conn:
            for checklist_def in CHECKLISTS:
                # Check if already exists (idempotent)
                row = (
                    await conn.execute(
                        sa.select(onboarding_checklists.c.id).where(
                            onboarding_checklists.c.name == checklist_def["name"]
                        )
                    )
                ).first()

                if row:
                    print(f"SKIP: '{checklist_def['name']}' already exists")
                    continue

                checklist_id = uuid4()
                now = datetime.now(timezone.utc)
                await conn.execute(
                    sa.insert(onboarding_checklists).values(
                        id=checklist_id,
                        name=checklist_def["name"],
                        role=checklist_def["role"],
                        description=checklist_def["description"],
                        created_by="system",
                        created_at=now,
                        updated_at=now,
                    )
                )

                for item in checklist_def["items"]:
                    await conn.execute(
                        sa.insert(checklist_items).values(
                            id=uuid4(),
                            checklist_id=checklist_id,
                            title=item["title"],
                            description="",
                            category=item["category"],
                            order_index=item["order_index"],
                            estimated_minutes=item["estimated_minutes"],
                            required=item["required"],
                            created_at=now,
                        )
                    )

                print(
                    f"CREATED: '{checklist_def['name']}' with {len(checklist_def['items'])} items"
                )

        print("\nSeed complete.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
