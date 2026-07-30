"""API-key authentication and in-process request limiting for protected HTTP routes.

This module keeps authentication and throttling separate from product answering so
every current and future side-effecting route can declare the same FastAPI dependency.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import math
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException

from deploydesk.config import (
    configured_api_key,
    configured_rate_limit_requests,
    configured_rate_limit_window_seconds,
    load_local_env,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RateLimitDecision:
    """Describe whether a protected request may proceed.

    Attributes:
        allowed: Whether the request is inside its key's configured budget.
        retry_after_seconds: Whole seconds a rejected caller must wait before retrying.
    """

    allowed: bool
    retry_after_seconds: int = 0


class PerKeyRateLimiter:
    """Track protected requests by a one-way API-key fingerprint in a sliding window.

    Args:
        clock: Monotonic clock returning seconds; injectable so tests can control time.

    Assumes:
        One process owns the service's request budget. A multi-instance deployment
        must replace this limiter with shared state before increasing its instance count.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        """Create an empty, thread-safe limiter with the supplied monotonic clock.

        Args:
            clock: Monotonic clock returning seconds.
        """

        self._clock = clock
        self._lock = threading.Lock()
        # why: In-memory state is correct only while Cloud Run remains at --max-instances 1;
        # horizontal scaling requires a shared limiter so callers cannot bypass this budget.
        self._requests_by_key: dict[bytes, deque[float]] = {}

    def acquire(
        self,
        api_key: str,
        *,
        limit: int,
        window_seconds: int,
    ) -> RateLimitDecision:
        """Reserve one request from an API key's sliding-window budget.

        Args:
            api_key: Already-authenticated caller key; only its SHA-256 fingerprint is retained.
            limit: Maximum accepted requests in the sliding window.
            window_seconds: Width of the sliding window in seconds.

        Returns:
            Permission to proceed, or a whole-second retry deadline when exhausted.
        """

        key_fingerprint = hashlib.sha256(api_key.encode("utf-8")).digest()
        with self._lock:
            now = self._clock()
            timestamps = self._requests_by_key.setdefault(key_fingerprint, deque())
            while timestamps and now - timestamps[0] >= window_seconds:
                timestamps.popleft()

            if len(timestamps) >= limit:
                retry_after = window_seconds - (now - timestamps[0])
                return RateLimitDecision(
                    allowed=False,
                    retry_after_seconds=max(1, math.ceil(retry_after)),
                )

            timestamps.append(now)
        return RateLimitDecision(allowed=True)


_rate_limiter = PerKeyRateLimiter()


def get_rate_limiter() -> PerKeyRateLimiter:
    """Return the process-local limiter shared by protected HTTP routes.

    Returns:
        Limiter instance for FastAPI dependency injection.
    """

    return _rate_limiter


def require_api_key(
    limiter: Annotated[PerKeyRateLimiter, Depends(get_rate_limiter)],
    presented_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> None:
    """Authenticate and rate-limit a protected HTTP request.

    Args:
        limiter: Process-local request budget dependency.
        presented_key: Caller key supplied in the ``X-API-Key`` header.

    Raises:
        HTTPException: If service auth configuration is invalid, the key is missing or
            invalid, or the caller exceeds its request budget.
    """

    load_local_env()
    try:
        expected_key = configured_api_key()
    except ValueError as exc:
        logger.error("http_auth_unavailable", extra={"reason": "invalid_api_key_config"})
        raise HTTPException(status_code=503, detail="Authentication configuration unavailable") from exc

    # why: Starlette decodes header bytes as latin-1, but compare_digest only accepts ASCII strs.
    if presented_key is None or not hmac.compare_digest(
        presented_key.encode("utf-8"),
        expected_key.encode("utf-8"),
    ):
        reason = "missing_api_key" if presented_key is None else "invalid_api_key"
        logger.info("http_auth_rejected", extra={"reason": reason})
        raise HTTPException(status_code=401, detail="Invalid API key")

    try:
        request_limit = configured_rate_limit_requests()
        window_seconds = configured_rate_limit_window_seconds()
    except ValueError as exc:
        logger.error("http_rate_limit_unavailable", extra={"reason": "invalid_rate_limit_config"})
        raise HTTPException(status_code=503, detail="Rate limiting configuration unavailable") from exc

    decision = limiter.acquire(
        presented_key,
        limit=request_limit,
        window_seconds=window_seconds,
    )
    if not decision.allowed:
        logger.info(
            "http_rate_limited",
            extra={"retry_after_seconds": decision.retry_after_seconds},
        )
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
