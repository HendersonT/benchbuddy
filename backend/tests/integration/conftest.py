from __future__ import annotations

from uuid import uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from src.adapters.postgres.tables import metadata, users
from src.config import settings


@pytest.fixture
async def engine():
    """Create a fresh test database schema for each test function."""
    test_engine = create_async_engine(settings.database_url, echo=False)

    # Create all tables
    async with test_engine.begin() as conn:
        await conn.run_sync(metadata.drop_all)
        await conn.run_sync(metadata.create_all)

    yield test_engine

    # Tear down
    async with test_engine.begin() as conn:
        await conn.run_sync(metadata.drop_all)
    await test_engine.dispose()


@pytest.fixture
async def sample_user(engine: AsyncEngine) -> dict:
    """Insert a minimal user row so FK constraints on users.id are satisfiable."""
    user_id = uuid4()
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=user_id,
                email=f"test-{user_id}@example.com",
                name="Test User",
                hashed_password="$2b$12$placeholder",
                role="lab_member",
            )
        )
    return {"id": user_id}
