from __future__ import annotations

import secrets
import string
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable
from uuid import UUID, uuid4

from src.domain.people.errors import CredentialNotFoundError
from src.domain.people.ports import (
    AgentCredentialRecord,
    AgentCredentialRepository,
    UserRecord,
    UserRepository,
)


async def bootstrap_first_admin(
    user_repo: UserRepository,
    hash_fn: Callable[[str], str],
    email: str,
    name: str,
    password: str,
) -> UserRecord | None:
    """Create the first admin iff the user table is empty. Idempotent.

    Returns the created UserRecord, or None if any user already exists. The
    password hasher is injected so the domain never imports bcrypt.
    """
    if await user_repo.count_users() > 0:
        return None
    return await user_repo.create_user(
        email=email,
        name=name or email,
        hashed_password=hash_fn(password),
        role="admin",
        created_by="bootstrap",
    )

_KEY_NAMESPACE = "bb_agent"
_KEY_SEP = "_"
# base62 — deliberately excludes the '_' and '-' that secrets.token_urlsafe
# would emit, so the '_' delimiter never collides with the random payload.
_ALPHABET = string.ascii_letters + string.digits
_PREFIX_LEN = 8       # indexed for O(1) candidate lookup
_SECRET_LEN = 43      # ~256 bits of entropy at log2(62) bits/char


@dataclass
class MintedCredential:
    record: AgentCredentialRecord
    plaintext_key: str   # shown to the admin ONCE; never persisted


class AgentCredentialService:
    """Owns key generation + revocation rules. bcrypt is injected so the
    domain layer never imports an infra hashing library."""

    def __init__(
        self,
        repo: AgentCredentialRepository,
        *,
        hash_fn: Callable[[str], str],
        verify_fn: Callable[[str, str], bool],
    ):
        self._repo = repo
        self._hash = hash_fn
        self._verify = verify_fn

    @staticmethod
    def _generate_key() -> tuple[str, str]:
        """Return (full_key, prefix). full_key = bb_agent_<prefix>_<secret>.

        The prefix and secret are base62 (no '_'/'-'), so the '_' delimiter
        never collides with the random payload and parse_prefix round-trips.
        """
        prefix = "".join(secrets.choice(_ALPHABET) for _ in range(_PREFIX_LEN))
        secret = "".join(secrets.choice(_ALPHABET) for _ in range(_SECRET_LEN))
        full = f"{_KEY_NAMESPACE}{_KEY_SEP}{prefix}{_KEY_SEP}{secret}"
        return full, prefix

    @staticmethod
    def parse_prefix(presented_key: str) -> str | None:
        """Extract the prefix from a presented key. Returns None if the key
        does not match the bb_agent_<prefix>_<secret> shape.

        Strips the literal namespace then takes everything up to the FIRST
        delimiter as the prefix — the secret is opaque, so a '_' inside it
        (defensively) does not affect prefix extraction."""
        namespace = f"{_KEY_NAMESPACE}{_KEY_SEP}"
        if not presented_key.startswith(namespace):
            return None
        rest = presented_key[len(namespace):]
        prefix, sep, secret = rest.partition(_KEY_SEP)
        if not sep or not prefix or not secret:
            return None
        return prefix

    async def mint(self, name: str, created_by: str) -> MintedCredential:
        full_key, prefix = self._generate_key()
        record = AgentCredentialRecord(
            id=uuid4(),
            name=name,
            prefix=prefix,
            hashed_key=self._hash(full_key),
            created_by=created_by,
            created_at=datetime.now(timezone.utc),
            last_used_at=None,
            revoked_at=None,
            revoked_by=None,
        )
        await self._repo.insert(record)
        return MintedCredential(record=record, plaintext_key=full_key)

    async def verify(self, presented_key: str) -> AgentCredentialRecord | None:
        """Return the matching ACTIVE credential, or None.

        Resolves the prefix, fetches the single candidate, rejects revoked
        rows, then bcrypt-compares. On success, touches last_used_at."""
        prefix = self.parse_prefix(presented_key)
        if prefix is None:
            return None
        candidate = await self._repo.get_by_prefix(prefix)
        if candidate is None or candidate.revoked_at is not None:
            return None
        if not self._verify(presented_key, candidate.hashed_key):
            return None
        await self._repo.touch_last_used(candidate.id)
        return candidate

    async def list_credentials(self, include_revoked: bool = True) -> list[AgentCredentialRecord]:
        return await self._repo.list_all(include_revoked=include_revoked)

    async def revoke(self, credential_id: UUID, revoked_by: str) -> AgentCredentialRecord:
        ok = await self._repo.revoke(credential_id, revoked_by)
        if not ok:
            # Either unknown or already revoked — surface a not-found-ish error.
            existing = await self._repo.get_by_id(credential_id)
            if existing is None:
                raise CredentialNotFoundError(str(credential_id))
            return existing  # already revoked — idempotent success
        refreshed = await self._repo.get_by_id(credential_id)
        assert refreshed is not None
        return refreshed
