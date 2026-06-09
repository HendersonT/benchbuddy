"""Simple in-memory rate limiter for auth endpoints.

No external dependencies. Tracks attempts per IP with a sliding window.
For a single-instance deployment this is perfectly adequate.
"""
from __future__ import annotations

import ipaddress
import time
from collections import defaultdict
from dataclasses import dataclass, field
from threading import Lock

from fastapi import HTTPException, Request, status


# Address ranges our own proxy chain can appear from: loopback, RFC1918
# (Docker bridge, LAN), link-local, and CGNAT 100.64/10 (mesh-VPN daemons).
# Explicit list rather than ip.is_private — Python 3.12+ widened is_private
# to the whole IANA special-purpose registry, which is not what we mean.
_TRUSTED_NETS = tuple(
    ipaddress.ip_network(net)
    for net in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "169.254.0.0/16",
        "100.64.0.0/10",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
    )
)


def _is_trusted_hop(value: str) -> bool:
    """True if *value* is an address belonging to our own proxy chain.

    Anything else — including unparseable garbage — is treated as the client.
    """
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    return any(net.version == ip.version and ip in net for net in _TRUSTED_NETS)


@dataclass
class _Bucket:
    attempts: list[float] = field(default_factory=list)


# TODO(F-02-03 follow-up): _buckets grows unbounded — fine for the login path,
# but now hit by every authenticated route. Add periodic eviction for entries
# whose attempts have all expired.
class RateLimiter:
    """Token-bucket-style rate limiter keyed by client IP."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 60):
        self._max = max_attempts
        self._window = window_seconds
        self._buckets: dict[str, _Bucket] = defaultdict(_Bucket)
        self._lock = Lock()

    def _client_ip(self, request: Request) -> str:
        # Key on the right-most UNTRUSTED hop of the forwarding chain. Our own
        # proxies (nginx container, host tunnel daemon) appear as private /
        # loopback addresses and each appends the address it accepted from, so
        # walking from the right and skipping trusted hops yields the address
        # our edge actually saw. Values the client prepends itself sit further
        # left and are never reached — rotating a spoofed left-most
        # X-Forwarded-For no longer evades the limiter.
        #
        # X-Real-IP is consulted first only when it is a public address (our
        # nginx overwrites it with $remote_addr; it is public when the client
        # hit nginx directly, private when another local hop sits in front).
        real_ip = (request.headers.get("x-real-ip") or "").strip()
        if real_ip and not _is_trusted_hop(real_ip):
            return real_ip

        chain: list[str] = []
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            chain = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
        if request.client:
            chain.append(request.client.host)
        for hop in reversed(chain):
            if not _is_trusted_hop(hop):
                return hop
        # Entire chain is our own infrastructure (e.g. local dev) — key on the
        # nearest hop rather than collapsing everything into one bucket.
        return chain[0] if chain else "unknown"

    def check(self, request: Request) -> None:
        """Raise 429 if rate limit exceeded."""
        ip = self._client_ip(request)
        now = time.monotonic()

        with self._lock:
            bucket = self._buckets[ip]
            # Prune expired entries
            bucket.attempts = [t for t in bucket.attempts if now - t < self._window]

            if len(bucket.attempts) >= self._max:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Too many auth attempts. Try again in {self._window} seconds.",
                    headers={"Retry-After": str(self._window)},
                )

            bucket.attempts.append(now)

    def record_failure(self, request: Request) -> None:
        """Already recorded via check(), but can be used for future lockout logic."""
        pass

    def clear(self, request: Request) -> None:
        """Clear attempts for an IP after successful login."""
        ip = self._client_ip(request)
        with self._lock:
            self._buckets.pop(ip, None)


# Singleton — 5 attempts per 60 seconds on login
login_limiter = RateLimiter(max_attempts=5, window_seconds=60)

# F-02-03: rate-limit the API-key auth path. Same threshold as login —
# the API key is supposed to be machine-issued so humans shouldn't be typing it.
api_key_limiter = RateLimiter(max_attempts=5, window_seconds=60)
