"""Single-use WebSocket authentication tickets.

Clients POST /api/v1/auth/ws-ticket (with a valid JWT) to receive a short-
lived opaque ticket.  The ticket is passed as ?ticket=<...> when opening the
WebSocket connection.  It is consumed on first use and expires after TTL_SECONDS
even if unused.

Design notes:
- In-memory dict: fine for a single-process deployment (same process owns the
  WS endpoint).  No Redis / DB dependency.
- secrets.token_urlsafe(32) → 256-bit random token, URL-safe, no padding.
- time.monotonic() for expiry: immune to wall-clock adjustments.
- Stale entry sweep: _prune() is called on every issue/consume to keep the
  dict from growing unbounded.  Worst-case O(n) on the store size, which in
  practice is tiny (one entry per active browser tab, TTL 60 s).
"""
from __future__ import annotations

import secrets
import time
from typing import Optional
from uuid import UUID


TTL_SECONDS: float = 60.0


class WSTicketStore:
    """Issue and consume single-use WS auth tickets."""

    def __init__(self, ttl_seconds: float = TTL_SECONDS) -> None:
        # ticket → (user_id, expires_at_monotonic)
        self._tickets: dict[str, tuple[UUID, float]] = {}
        self._ttl = ttl_seconds

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _prune(self) -> None:
        """Remove expired entries.  Call before every mutating operation."""
        now = time.monotonic()
        expired = [k for k, (_, exp) in self._tickets.items() if exp <= now]
        for k in expired:
            del self._tickets[k]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def issue(self, user_id: UUID) -> str:
        """Create and store a new ticket for *user_id*.  Returns the ticket string."""
        self._prune()
        ticket = secrets.token_urlsafe(32)
        self._tickets[ticket] = (user_id, time.monotonic() + self._ttl)
        return ticket

    def consume(self, ticket: str) -> Optional[UUID]:
        """Pop and return the user_id for *ticket*, or None if unknown/expired."""
        self._prune()
        entry = self._tickets.pop(ticket, None)
        if entry is None:
            return None
        user_id, expires_at = entry
        if time.monotonic() > expires_at:
            return None
        return user_id

    # ------------------------------------------------------------------
    # Introspection (tests / health checks only)
    # ------------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._tickets)


# Module-level singleton shared between auth_routes and ws_notifications
ticket_store = WSTicketStore()
