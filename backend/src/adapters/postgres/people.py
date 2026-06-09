from __future__ import annotations

from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.postgres.tables import users
from src.domain.people.ports import UserRecord, UserRepository


class PostgresUserRepository(UserRepository):
    def __init__(self, engine: AsyncEngine):
        self._engine = engine

    async def get_by_email(self, email: str) -> UserRecord | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(sa.select(users).where(users.c.email == email))
            row = result.mappings().first()
        if row is None:
            return None
        return self._to_record(row)

    async def get_by_id(self, user_id: UUID) -> UserRecord | None:
        async with self._engine.connect() as conn:
            result = await conn.execute(sa.select(users).where(users.c.id == user_id))
            row = result.mappings().first()
        if row is None:
            return None
        return self._to_record(row)

    async def list_users(self) -> list[UserRecord]:
        async with self._engine.connect() as conn:
            result = await conn.execute(sa.select(users).order_by(users.c.name))
            rows = result.mappings().all()
        return [self._to_record(row) for row in rows]

    async def count_users(self) -> int:
        async with self._engine.connect() as conn:
            return int(await conn.scalar(sa.select(sa.func.count()).select_from(users)) or 0)

    async def create_user(self, email: str, name: str, hashed_password: str, role: str, created_by: str) -> UserRecord:
        async with self._engine.begin() as conn:
            result = await conn.execute(
                users.insert().values(
                    email=email, name=name, hashed_password=hashed_password,
                    role=role, is_active=True, created_by=created_by, updated_by=created_by,
                ).returning(users)
            )
            row = result.mappings().first()
        return self._to_record(row)

    async def update_user(self, user_id: UUID, **kwargs) -> UserRecord | None:
        async with self._engine.begin() as conn:
            await conn.execute(users.update().where(users.c.id == user_id).values(**kwargs))
            result = await conn.execute(sa.select(users).where(users.c.id == user_id))
            row = result.mappings().first()
        if row is None:
            return None
        return self._to_record(row)

    @staticmethod
    def _to_record(row) -> UserRecord:
        return UserRecord(
            id=row["id"], email=row["email"], name=row["name"],
            hashed_password=row["hashed_password"], role=row["role"], is_active=row["is_active"],
        )
