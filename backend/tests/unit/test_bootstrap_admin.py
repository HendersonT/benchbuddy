from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from src.domain.people.ports import UserRecord, UserRepository
from src.domain.people.services import bootstrap_first_admin


class FakeUserRepo(UserRepository):
    """Minimal in-memory UserRepository for bootstrap tests."""

    def __init__(self, users: list[UserRecord] | None = None) -> None:
        self._users: list[UserRecord] = list(users or [])

    async def count_users(self) -> int:
        return len(self._users)

    async def create_user(
        self, email: str, name: str, hashed_password: str, role: str, created_by: str
    ) -> UserRecord:
        rec = UserRecord(
            id=uuid4(), email=email, name=name,
            hashed_password=hashed_password, role=role, is_active=True,
        )
        self._users.append(rec)
        return rec

    async def get_by_email(self, email: str) -> UserRecord | None:
        return next((u for u in self._users if u.email == email), None)

    async def get_by_id(self, user_id: UUID) -> UserRecord | None:
        return next((u for u in self._users if u.id == user_id), None)

    async def list_users(self) -> list[UserRecord]:
        return list(self._users)

    async def update_user(self, user_id: UUID, **kwargs) -> UserRecord | None:
        return None


def _fake_hash(pw: str) -> str:
    return f"hashed::{pw}"


@pytest.mark.asyncio
async def test_count_users_reflects_repo_size():
    repo = FakeUserRepo()
    assert await repo.count_users() == 0
    await repo.create_user(
        email="a@example.com", name="A", hashed_password="h", role="admin", created_by="t"
    )
    assert await repo.count_users() == 1


@pytest.mark.asyncio
async def test_bootstrap_creates_admin_when_db_empty():
    repo = FakeUserRepo()
    created = await bootstrap_first_admin(
        repo, _fake_hash, "boss@example.com", "Ada Lovelace", "s3cret-pw"
    )
    assert created is not None
    assert created.role == "admin"
    assert created.email == "boss@example.com"
    assert created.name == "Ada Lovelace"
    assert created.hashed_password == "hashed::s3cret-pw"
    assert await repo.count_users() == 1


@pytest.mark.asyncio
async def test_bootstrap_uses_email_as_name_when_name_blank():
    repo = FakeUserRepo()
    created = await bootstrap_first_admin(
        repo, _fake_hash, "boss@example.com", "", "pw"
    )
    assert created is not None
    assert created.name == "boss@example.com"


@pytest.mark.asyncio
async def test_bootstrap_noop_when_users_exist():
    seed = UserRecord(
        id=uuid4(), email="x@example.com", name="X",
        hashed_password="h", role="lab_member", is_active=True,
    )
    repo = FakeUserRepo([seed])
    created = await bootstrap_first_admin(
        repo, _fake_hash, "boss@example.com", "Ada", "pw"
    )
    assert created is None
    assert await repo.count_users() == 1
