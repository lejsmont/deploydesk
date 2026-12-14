"""Provide one source of time for request windows, UTC months and run deadlines."""

import asyncio
import time
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime


class Clock:
    """Use UTC for stored dates and a clock that only moves forward for elapsed time."""

    def now(self) -> datetime:
        """Return the current UTC datetime for records shared across processes."""

        return datetime.now(UTC)

    def month(self) -> str:
        """Return the month that spending counts toward: the UTC calendar month, as YYYY-MM."""

        now = self.now().astimezone(UTC)
        return f"{now.year:04d}-{now.month:02d}"

    def elapsed(self) -> float:
        """Return monotonic seconds, with a starting point local to the process."""

        return time.monotonic()

    def timeout(self, seconds: float) -> AbstractAsyncContextManager[object]:
        """Return a context that raises TimeoutError when the given seconds pass."""

        return asyncio.timeout(seconds)
