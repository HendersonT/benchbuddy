"""Unit tests for RateLimiter client-IP resolution.

Security regression tests: a client must not be able to evade the limiter by
rotating a spoofed left-most X-Forwarded-For value. Behind the shipped nginx,
X-Real-IP is set (and overwritten) by the proxy on every request, so it is the
trustworthy key. The right-most X-Forwarded-For hop (appended by the trusted
proxy) is the fallback; the socket peer is the last resort.
"""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from src.api.rate_limit import RateLimiter


class _FakeClient:
    def __init__(self, host: str):
        self.host = host


class _FakeRequest:
    def __init__(self, headers: dict[str, str] | None = None, peer: str = "10.0.0.1"):
        self.headers = headers or {}
        self.client = _FakeClient(peer)


def test_uses_x_real_ip_when_present():
    limiter = RateLimiter(max_attempts=5, window_seconds=60)
    req = _FakeRequest(headers={"x-real-ip": "203.0.113.7", "x-forwarded-for": "1.2.3.4"})
    assert limiter._client_ip(req) == "203.0.113.7"


def test_spoofed_leftmost_xff_does_not_rotate_buckets():
    """6 attempts with rotating left-most XFF but a fixed proxy-appended hop
    must all land in the same bucket → 429 on the 6th."""
    limiter = RateLimiter(max_attempts=5, window_seconds=60)
    for i in range(5):
        req = _FakeRequest(
            headers={"x-forwarded-for": f"198.51.100.{i}, 203.0.113.7"}
        )
        limiter.check(req)
    sixth = _FakeRequest(headers={"x-forwarded-for": "198.51.100.99, 203.0.113.7"})
    with pytest.raises(HTTPException) as exc:
        limiter.check(sixth)
    assert exc.value.status_code == 429


def test_falls_back_to_socket_peer_without_headers():
    limiter = RateLimiter(max_attempts=5, window_seconds=60)
    req = _FakeRequest(peer="192.0.2.50")
    assert limiter._client_ip(req) == "192.0.2.50"


def test_private_x_real_ip_is_skipped_in_favor_of_xff_client():
    """Tunnel→nginx chain: nginx sets X-Real-IP to the local tunnel daemon
    (private), while the tunnel put the real client into XFF. The limiter
    must key on the real client, not collapse all users into one bucket."""
    limiter = RateLimiter(max_attempts=5, window_seconds=60)
    req = _FakeRequest(
        headers={
            "x-real-ip": "172.18.0.1",
            "x-forwarded-for": "203.0.113.7, 172.18.0.1",
        },
        peer="172.18.0.5",
    )
    assert limiter._client_ip(req) == "203.0.113.7"


def test_spoofed_garbage_in_xff_never_reached():
    """Client-prepended garbage sits left of the proxy-appended client IP and
    must never become the bucket key."""
    limiter = RateLimiter(max_attempts=5, window_seconds=60)
    for i in range(5):
        req = _FakeRequest(
            headers={"x-forwarded-for": f"junk-{i}, 203.0.113.7, 172.18.0.1"},
            peer="172.18.0.5",
        )
        limiter.check(req)
    sixth = _FakeRequest(
        headers={"x-forwarded-for": "junk-99, 203.0.113.7, 172.18.0.1"},
        peer="172.18.0.5",
    )
    with pytest.raises(HTTPException) as exc:
        limiter.check(sixth)
    assert exc.value.status_code == 429


def test_all_trusted_chain_keys_on_nearest_hop():
    """Local dev: no headers, loopback peer — still gets a stable key."""
    limiter = RateLimiter(max_attempts=5, window_seconds=60)
    req = _FakeRequest(peer="127.0.0.1")
    assert limiter._client_ip(req) == "127.0.0.1"
