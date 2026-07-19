"""Tests for API-key rate limiting primitives."""

from __future__ import annotations

from deploydesk.auth import PerKeyRateLimiter


def test_per_key_rate_limiter_keeps_keys_independent_and_reports_retry_after() -> None:
    """Assert each key has an independent sliding window and clear retry deadline."""

    now = 100.0
    limiter = PerKeyRateLimiter(clock=lambda: now)

    assert limiter.acquire("first-key", limit=2, window_seconds=60).allowed is True
    assert limiter.acquire("first-key", limit=2, window_seconds=60).allowed is True

    blocked = limiter.acquire("first-key", limit=2, window_seconds=60)

    assert blocked.allowed is False
    assert blocked.retry_after_seconds == 60
    assert limiter.acquire("second-key", limit=2, window_seconds=60).allowed is True


def test_per_key_rate_limiter_allows_request_after_window_expires() -> None:
    """Assert expired requests no longer consume the current rate-limit window."""

    now = 100.0
    limiter = PerKeyRateLimiter(clock=lambda: now)
    assert limiter.acquire("first-key", limit=1, window_seconds=60).allowed is True

    now = 160.0

    assert limiter.acquire("first-key", limit=1, window_seconds=60).allowed is True
