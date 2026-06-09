from __future__ import annotations

from uuid import uuid4

import pytest

from src.domain.people.errors import CredentialNotFoundError
from src.domain.people.services import AgentCredentialService
from tests.fakes.agent_credentials import InMemoryAgentCredentialRepository

pytestmark = pytest.mark.asyncio


def _fake_hash(s: str) -> str:
    return f"hashed::{s}"


def _fake_verify(plain: str, hashed: str) -> bool:
    return hashed == f"hashed::{plain}"


def _service() -> AgentCredentialService:
    return AgentCredentialService(
        InMemoryAgentCredentialRepository(),
        hash_fn=_fake_hash,
        verify_fn=_fake_verify,
    )


async def test_mint_returns_plaintext_once_and_stores_hash():
    svc = _service()
    minted = await svc.mint("Claude prod", created_by="admin-1")
    assert minted.plaintext_key.startswith("bb_agent_")
    assert minted.record.hashed_key == _fake_hash(minted.plaintext_key)
    assert minted.record.revoked_at is None
    assert minted.record.name == "Claude prod"


async def test_minted_key_has_prefix_embedded():
    svc = _service()
    minted = await svc.mint("x", created_by="a")
    assert minted.record.prefix in minted.plaintext_key
    assert AgentCredentialService.parse_prefix(minted.plaintext_key) == minted.record.prefix


async def test_generated_prefix_is_delimiter_free_and_round_trips():
    # Regression (F-02-03): the key delimiter is '_'. If the random prefix or
    # secret can themselves contain '_', parse_prefix truncates the prefix and
    # the DB lookup misses (401 / flaky). Generation must keep the prefix
    # delimiter-free so parse_prefix round-trips for EVERY minted key.
    for _ in range(200):
        full, prefix = AgentCredentialService._generate_key()
        assert "_" not in prefix and "-" not in prefix, f"prefix has a delimiter: {prefix!r}"
        assert AgentCredentialService.parse_prefix(full) == prefix, f"round-trip failed for {full!r}"


async def test_parse_prefix_robust_to_underscores_in_secret():
    # The secret segment is opaque to prefix extraction: take everything
    # between the bb_agent_ namespace and the FIRST delimiter as the prefix.
    assert AgentCredentialService.parse_prefix("bb_agent_ABCD1234_aa_bb_cc") == "ABCD1234"
    assert AgentCredentialService.parse_prefix("not_a_key") is None
    assert AgentCredentialService.parse_prefix("bb_agent_") is None
    assert AgentCredentialService.parse_prefix("bb_agent_ONLYPREFIX") is None


async def test_verify_accepts_correct_key():
    svc = _service()
    minted = await svc.mint("x", created_by="a")
    found = await svc.verify(minted.plaintext_key)
    assert found is not None and found.id == minted.record.id


async def test_verify_rejects_wrong_secret_same_prefix():
    svc = _service()
    minted = await svc.mint("x", created_by="a")
    tampered = minted.plaintext_key[:-3] + "zzz"
    assert await svc.verify(tampered) is None


async def test_verify_rejects_unknown_prefix():
    svc = _service()
    assert await svc.verify("bb_agent_NOPE1234_deadbeef") is None


async def test_verify_rejects_malformed_key():
    svc = _service()
    assert await svc.verify("not-a-bb-key") is None
    assert await svc.verify("") is None


async def test_verify_rejects_revoked_key():
    svc = _service()
    minted = await svc.mint("x", created_by="a")
    await svc.revoke(minted.record.id, revoked_by="admin")
    assert await svc.verify(minted.plaintext_key) is None


async def test_verify_touches_last_used():
    svc = _service()
    minted = await svc.mint("x", created_by="a")
    assert minted.record.last_used_at is None
    await svc.verify(minted.plaintext_key)
    refreshed = await svc.list_credentials()
    assert refreshed[0].last_used_at is not None


async def test_list_excludes_revoked_when_requested():
    svc = _service()
    a = await svc.mint("a", created_by="x")
    b = await svc.mint("b", created_by="x")
    await svc.revoke(a.record.id, revoked_by="admin")
    active = await svc.list_credentials(include_revoked=False)
    assert {c.id for c in active} == {b.record.id}
    allrows = await svc.list_credentials(include_revoked=True)
    assert len(allrows) == 2


async def test_revoke_is_idempotent():
    svc = _service()
    minted = await svc.mint("x", created_by="a")
    first = await svc.revoke(minted.record.id, revoked_by="admin")
    second = await svc.revoke(minted.record.id, revoked_by="admin2")
    assert first.revoked_at is not None
    assert second.revoked_at == first.revoked_at  # first revoker/time wins


async def test_revoke_unknown_raises():
    svc = _service()
    with pytest.raises(CredentialNotFoundError):
        await svc.revoke(uuid4(), revoked_by="admin")


async def test_prefixes_are_unique_across_mints():
    svc = _service()
    prefixes = set()
    for _ in range(50):
        m = await svc.mint("x", created_by="a")
        prefixes.add(m.record.prefix)
    assert len(prefixes) == 50
