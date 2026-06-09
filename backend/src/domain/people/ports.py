from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID


@dataclass
class UserRecord:
    id: UUID
    email: str
    name: str
    hashed_password: str
    role: str
    is_active: bool


class UserRepository(ABC):
    @abstractmethod
    async def get_by_email(self, email: str) -> UserRecord | None: ...

    @abstractmethod
    async def get_by_id(self, user_id: UUID) -> UserRecord | None: ...

    @abstractmethod
    async def list_users(self) -> list[UserRecord]: ...

    @abstractmethod
    async def count_users(self) -> int: ...

    @abstractmethod
    async def create_user(
        self, email: str, name: str, hashed_password: str, role: str, created_by: str
    ) -> UserRecord: ...

    @abstractmethod
    async def update_user(self, user_id: UUID, **kwargs) -> UserRecord | None: ...


# ---------------------------------------------------------------------------
# F-02-06b — refresh-token rotation + reuse detection
# ---------------------------------------------------------------------------


@dataclass
class RefreshTokenRecord:
    jti: UUID
    family_id: UUID
    user_id: UUID
    parent_jti: UUID | None
    issued_at: datetime
    expires_at: datetime
    rotated_at: datetime | None
    revoked_at: datetime | None
    revoked_reason: str | None


class RefreshTokenRepository(ABC):
    """Repository for server-side refresh-token records.

    A token is *live* when both ``rotated_at`` and ``revoked_at`` are
    ``None``. Rotation and revocation methods operate only on live
    tokens; revocation calls on already-revoked tokens are no-ops, and
    rotation calls on already-rotated or revoked tokens return False.
    """

    @abstractmethod
    async def insert(self, record: RefreshTokenRecord) -> None: ...

    @abstractmethod
    async def get_by_jti(self, jti: UUID) -> RefreshTokenRecord | None: ...

    @abstractmethod
    async def mark_rotated(self, jti: UUID) -> bool:
        """Atomically mark *jti* as rotated, but only if the token is
        currently live.

        Returns True if this call performed the rotation, False if the
        token was already rotated or revoked (i.e., concurrent or
        replayed use was detected). The caller should treat False as a
        token-reuse signal and revoke the entire family.
        """

    @abstractmethod
    async def revoke_one(self, jti: UUID, reason: str) -> None:
        """Revoke a single live token. No-op if the jti is unknown or
        the token is already revoked."""

    @abstractmethod
    async def revoke_family(self, family_id: UUID, reason: str) -> None:
        """Revoke every live token in this family."""

    @abstractmethod
    async def revoke_all_for_user(self, user_id: UUID, reason: str) -> None:
        """Revoke every live token for this user across all families."""

    @abstractmethod
    async def delete_expired_for_user(
        self, user_id: UUID, older_than: timedelta
    ) -> int:
        """Delete rows where user_id matches AND ``expires_at`` is more
        than *older_than* in the past. Returns the number of rows
        deleted.

        Example: ``delete_expired_for_user(uid, timedelta(days=30))``
        deletes tokens that expired at least 30 days ago.
        """


# ---------------------------------------------------------------------------
# F-02-03b — per-agent API keys
# ---------------------------------------------------------------------------


@dataclass
class AgentCredentialRecord:
    id: UUID
    name: str
    prefix: str               # plaintext lookup prefix, e.g. "Kp3xQ9aZ"
    hashed_key: str           # bcrypt hash of the FULL key string
    created_by: str
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None
    revoked_by: str | None


class AgentCredentialRepository(ABC):
    """Repository for per-agent API-key credentials.

    A credential is *active* when ``revoked_at`` is ``None``. Verification
    looks a candidate up by its plaintext ``prefix`` (indexed, unique), then
    the API layer bcrypt-compares the presented key against ``hashed_key``.
    The domain never imports bcrypt; hashing happens in the API layer.
    """

    @abstractmethod
    async def insert(self, record: AgentCredentialRecord) -> None: ...

    @abstractmethod
    async def get_by_prefix(self, prefix: str) -> AgentCredentialRecord | None:
        """Return the credential whose plaintext prefix matches, active OR
        revoked (caller decides). Returns None if no row matches."""

    @abstractmethod
    async def get_by_id(self, credential_id: UUID) -> AgentCredentialRecord | None: ...

    @abstractmethod
    async def list_all(self, include_revoked: bool = True) -> list[AgentCredentialRecord]:
        """Newest first. Excludes revoked rows when include_revoked is False."""

    @abstractmethod
    async def revoke(self, credential_id: UUID, revoked_by: str) -> bool:
        """Set revoked_at = now() and revoked_by iff currently active.
        Returns True if this call revoked the row, False if unknown or
        already revoked."""

    @abstractmethod
    async def touch_last_used(self, credential_id: UUID) -> None:
        """Best-effort: set last_used_at = now() but only if it is NULL or
        older than 60 seconds (throttled write). Never raises on a no-op."""
