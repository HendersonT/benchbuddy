from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.domain.telegram.errors import (
    TelegramBindingAlreadyUsedError,
    TelegramBindingExpiredError,
    TelegramBindingNotFoundError,
)
from src.domain.telegram.service import TelegramService
from tests.fakes.telegram import (
    CapturingTelegramTransport,
    InMemoryTelegramBindingRepository,
)


@pytest.fixture
def repo():
    return InMemoryTelegramBindingRepository()


@pytest.fixture
def transport():
    return CapturingTelegramTransport()


@pytest.fixture
def service(repo, transport):
    return TelegramService(repo, transport)


async def test_create_bind_code_returns_unique_code(service):
    user_id = uuid4()
    a = await service.create_bind_code(user_id)
    b = await service.create_bind_code(user_id)

    assert a.user_id == user_id
    assert b.user_id == user_id
    assert a.code != b.code
    assert len(a.code) >= 16  # sane lower bound for unguessability
    assert a.expires_at is not None
    assert a.expires_at > datetime.now(timezone.utc)


async def test_complete_binding_sets_chat_id(service, repo):
    user_id = uuid4()
    binding = await service.create_bind_code(user_id)

    bound_user = await service.complete_binding(binding.code, "12345678")
    assert bound_user == user_id
    assert await repo.get_user_chat_id(user_id) == "12345678"


async def test_complete_binding_unknown_code_raises(service):
    with pytest.raises(TelegramBindingNotFoundError):
        await service.complete_binding("nonsense", "1")


async def test_complete_binding_already_used_raises(service):
    user_id = uuid4()
    binding = await service.create_bind_code(user_id)
    await service.complete_binding(binding.code, "12345678")

    with pytest.raises(TelegramBindingAlreadyUsedError):
        await service.complete_binding(binding.code, "99999999")


async def test_complete_binding_expired_raises(service, repo):
    user_id = uuid4()
    binding = await service.create_bind_code(user_id)
    # Backdate the expiry
    binding.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    repo._pending[binding.code] = binding

    with pytest.raises(TelegramBindingExpiredError):
        await service.complete_binding(binding.code, "12345678")


async def test_is_bound_and_unbind(service):
    user_id = uuid4()
    assert await service.is_bound(user_id) is False

    binding = await service.create_bind_code(user_id)
    await service.complete_binding(binding.code, "12345678")
    assert await service.is_bound(user_id) is True

    await service.unbind(user_id)
    assert await service.is_bound(user_id) is False


async def test_send_to_user_routes_to_chat_id(service, transport):
    user_id = uuid4()
    binding = await service.create_bind_code(user_id)
    await service.complete_binding(binding.code, "55667788")

    ok = await service.send_to_user(user_id, "hello")
    assert ok is True
    assert transport.sent == [("55667788", "hello")]


async def test_send_to_user_no_chat_id_returns_false(service, transport):
    user_id = uuid4()
    ok = await service.send_to_user(user_id, "hello")
    assert ok is False
    assert transport.sent == []


async def test_send_swallows_transport_exceptions(service, repo):
    class ExplodingTransport:
        async def send(self, chat_id, text):
            raise RuntimeError("network down")

    bad_service = TelegramService(repo, ExplodingTransport())
    user_id = uuid4()
    binding = await bad_service.create_bind_code(user_id)
    await bad_service.complete_binding(binding.code, "12345678")

    # Best-effort: never raises
    ok = await bad_service.send_to_user(user_id, "hello")
    assert ok is False


async def test_complete_binding_race_only_one_wins(service, transport):
    """Two concurrent complete_binding calls on the same code → exactly one
    succeeds and the other raises TelegramBindingAlreadyUsedError."""
    user_id = uuid4()
    binding = await service.create_bind_code(user_id)

    results: list[Exception | None] = [None, None]

    async def attempt(index: int, chat_id: str) -> None:
        try:
            await service.complete_binding(binding.code, chat_id)
        except TelegramBindingAlreadyUsedError as exc:
            results[index] = exc

    # Run both concurrently
    await asyncio.gather(
        attempt(0, "11111111"),
        attempt(1, "22222222"),
    )

    # Exactly one should have raised, the other should have None (success)
    errors = [r for r in results if r is not None]
    successes = [r for r in results if r is None]
    assert len(errors) == 1, f"expected 1 error, got {errors}"
    assert len(successes) == 1, f"expected 1 success, got {successes}"
