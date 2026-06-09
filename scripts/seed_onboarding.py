"""Seed default onboarding checklists.

Idempotent: re-running won't create duplicates. Looks up existing checklists by
name; only creates ones that don't exist yet. Items are seeded only at initial
creation — editing items belongs in the UI, not this script.

Run from the backend directory with the host venv:

    cd <install-dir>/backend
    DATABASE_URL=postgresql+asyncpg://benchbuddy:<pwd>@<host>:5432/benchbuddy \\
        AGENT_API_KEY=<key> SECRET_KEY=<secret> \\
        .venv/bin/python ../scripts/seed_onboarding.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

# Allow running from <install-dir>/scripts/ by adding backend to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres.onboarding import PostgresOnboardingRepository
from src.config import settings
from src.domain.onboarding.services import OnboardingService


CHECKLISTS: list[dict] = [
    {
        "name": "New Lab Member — General",
        "role": "lab_member",
        "description": (
            "Standard onboarding for new full-time lab members "
            "(research associates, postdocs, grad students)."
        ),
        "items": [
            # Safety
            {"title": "Lab safety training", "category": "safety", "estimated_minutes": 90, "required": True},
            {"title": "Chemical hygiene plan review", "category": "safety", "estimated_minutes": 30, "required": True},
            {"title": "Emergency procedures walkthrough", "category": "safety", "estimated_minutes": 30, "required": True},
            {"title": "Fire extinguisher locations", "category": "safety", "estimated_minutes": 15, "required": True},
            # Access
            {"title": "Building keycard / access request", "category": "access", "estimated_minutes": 15, "required": True},
            {"title": "BSC certification", "category": "access", "estimated_minutes": 60, "required": True},
            {"title": "IRB training (if working with human subjects)", "category": "access", "estimated_minutes": 60, "required": False},
            {"title": "Request IT account", "category": "access", "estimated_minutes": 15, "required": True},
            # Equipment
            {"title": "Tour of equipment", "category": "equipment", "estimated_minutes": 60, "required": True},
            {"title": "Demonstrate BSC use", "category": "equipment", "estimated_minutes": 30, "required": True},
            {"title": "Demonstrate centrifuge", "category": "equipment", "estimated_minutes": 20, "required": True},
            {"title": "Demonstrate flow cytometer protocol", "category": "equipment", "estimated_minutes": 60, "required": False},
            # Protocols
            {"title": "Read CAR-T culture protocol", "category": "protocols", "estimated_minutes": 45, "required": True},
            {"title": "Read lentiviral production SOP", "category": "protocols", "estimated_minutes": 45, "required": True},
            {"title": "Review freezer map", "category": "protocols", "estimated_minutes": 15, "required": True},
            # Admin
            {"title": "Add to lab Slack/Teams", "category": "admin", "estimated_minutes": 10, "required": True},
            {"title": "Add to lab calendar", "category": "admin", "estimated_minutes": 10, "required": True},
            {"title": "Set up BenchBuddy account", "category": "admin", "estimated_minutes": 15, "required": True},
        ],
    },
    {
        "name": "Med Student Rotation",
        "role": "rotating_student",
        "description": (
            "Short onboarding for medical students rotating through the lab "
            "for limited-duration projects."
        ),
        "items": [
            {"title": "Lab safety training", "category": "safety", "estimated_minutes": 90, "required": True},
            {"title": "Emergency procedures walkthrough", "category": "safety", "estimated_minutes": 30, "required": True},
            {"title": "BSC orientation", "category": "equipment", "estimated_minutes": 30, "required": True},
            {"title": "Pipetting basics", "category": "equipment", "estimated_minutes": 30, "required": True},
            {"title": "Read assigned project protocol", "category": "protocols", "estimated_minutes": 60, "required": True},
            {"title": "Add to lab calendar", "category": "admin", "estimated_minutes": 10, "required": True},
        ],
    },
]


async def main() -> int:
    engine = create_async_engine(settings.database_url, echo=False)
    try:
        repo = PostgresOnboardingRepository(engine)
        service = OnboardingService(repo)

        existing = await service.list_checklists()
        existing_names = {c.name for c in existing}

        created = 0
        skipped = 0
        for template in CHECKLISTS:
            if template["name"] in existing_names:
                print(f"  skip   {template['name']} (already exists)")
                skipped += 1
                continue
            await service.create_checklist(
                name=template["name"],
                role=template["role"],
                description=template["description"],
                items=template["items"],
                created_by="system",
                updated_by="system",
            )
            print(f"  create {template['name']} ({len(template['items'])} items)")
            created += 1

        print(f"\nDone. Created {created}, skipped {skipped}.")
        return 0
    finally:
        await engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
