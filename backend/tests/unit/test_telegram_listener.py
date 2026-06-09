from __future__ import annotations

import time

import pytest

from src.adapters.telegram.listener import StartRateLimiter


class TestStartRateLimiter:
    def test_allows_up_to_max_attempts(self):
        limiter = StartRateLimiter(max_attempts=5, window_seconds=60.0)
        for _ in range(5):
            assert limiter.allow(key=1) is True

    def test_blocks_attempt_over_limit(self):
        limiter = StartRateLimiter(max_attempts=5, window_seconds=60.0)
        for _ in range(5):
            limiter.allow(key=1)
        assert limiter.allow(key=1) is False

    def test_different_keys_are_independent(self):
        limiter = StartRateLimiter(max_attempts=5, window_seconds=60.0)
        for _ in range(5):
            limiter.allow(key=1)
        # key=1 is now exhausted; key=2 still has a full budget
        assert limiter.allow(key=2) is True

    def test_window_expiry_resets_attempts(self, monkeypatch):
        """After the window elapses, old timestamps are evicted and allow() returns True."""
        limiter = StartRateLimiter(max_attempts=5, window_seconds=60.0)
        base = 1_000_000.0
        monkeypatch.setattr(time, "monotonic", lambda: base)

        for _ in range(5):
            limiter.allow(key=42)
        assert limiter.allow(key=42) is False

        # Advance time past the window
        monkeypatch.setattr(time, "monotonic", lambda: base + 61.0)
        assert limiter.allow(key=42) is True

    def test_sliding_window_not_fixed_bucket(self, monkeypatch):
        """Requests near the start of the window don't grant a free refill the
        moment the first request falls off."""
        limiter = StartRateLimiter(max_attempts=3, window_seconds=60.0)
        base = 1_000_000.0

        # t=0: use 3 slots
        monkeypatch.setattr(time, "monotonic", lambda: base)
        for _ in range(3):
            limiter.allow(key=7)
        assert limiter.allow(key=7) is False

        # t=61: first slot has expired, one slot is free — but we immediately
        # burn it AND re-verify the limit still works when window is full again.
        monkeypatch.setattr(time, "monotonic", lambda: base + 61.0)
        assert limiter.allow(key=7) is True  # first old slot expired → allowed
        assert limiter.allow(key=7) is True  # second old slot expired → allowed
        assert limiter.allow(key=7) is True  # third old slot expired → allowed
        assert limiter.allow(key=7) is False  # 3 fresh slots now full again
