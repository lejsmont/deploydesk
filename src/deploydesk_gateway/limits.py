"""Keep the gateway's short-lived copies and count requests within sliding windows."""

import asyncio
import hmac
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from ipaddress import IPv6Address, IPv6Network, ip_address

from deploydesk_gateway.clock import Clock
from deploydesk_gateway.failures import StoreUnavailable
from deploydesk_gateway.logs import write
from deploydesk_gateway.settings import Settings
from deploydesk_gateway.store import Block, Code, Store

# why: Recheck how the site's rate limit groups IPv6 visitors before changing the shared prefix.
_IPV6_PREFIX = 64


def address_hash(address: str, secret: bytes) -> str:
    """Group the IP by IPv4 address or IPv6 /64 and return its keyed hash. Raise ValueError for non-IP text."""

    ip = ip_address(address)
    if isinstance(ip, IPv6Address):
        if ip.scope_id is not None:
            raise ValueError("An address scope is not a visitor address")
        mapped = ip.ipv4_mapped
        ip = mapped if mapped is not None else IPv6Network((ip, _IPV6_PREFIX), strict=False).network_address
    return hmac.digest(secret, ip.packed, "sha256").hex()


class _Copy[T]:
    def __init__(self) -> None:
        self.value: tuple[float, T] | None = None
        self.lock = asyncio.Lock()

    async def get(self, clock: Clock, seconds: float, read: Callable[[], Awaitable[T]]) -> T:
        cached = self.value
        if cached is not None and clock.elapsed() - cached[0] < seconds:
            return cached[1]
        async with self.lock:
            cached = self.value
            if cached is None or clock.elapsed() - cached[0] >= seconds:
                # why: A failed refresh must never let a request fall back to stale records.
                try:
                    result = await read()
                    cached = (clock.elapsed(), result)
                except Exception as exc:
                    write("WARNING", "gateway_store_read_failed", error_type=type(exc).__name__)
                    raise StoreUnavailable from exc
                self.value = cached
            return cached[1]


class _Windows:
    def __init__(self, seconds: float) -> None:
        self._seconds = seconds
        self._entries: dict[str, deque[float]] = {}
        self._next_cleanup = 0.0

    def entries(self, key: str, now: float) -> deque[float]:
        cutoff = now - self._seconds
        if now >= self._next_cleanup:
            # why: Remove inactive addresses too, so one failed attempt cannot keep a key forever.
            self._entries = {key: times for key, times in self._entries.items() if times[-1] > cutoff}
            self._next_cleanup = now + self._seconds
        times = self._entries.setdefault(key, deque())
        while times and times[0] <= cutoff:
            times.popleft()
        return times

    def clear(self, key: str) -> None:
        self._entries.pop(key, None)

    def clear_all(self) -> None:
        self._entries.clear()


class Limits:
    """Check one gateway process's copies, block attempts and count runs for each code."""

    def __init__(self, settings: Settings, store: Store, clock: Clock) -> None:
        """Start with no cached reads or local counts, using this clock for all expiration times."""

        self._settings = settings
        self._store = store
        self._clock = clock
        self._switch = _Copy[bool]()
        self._codes = _Copy[dict[str, Code]]()
        self._blocks = _Copy[dict[str, Block]]()
        self._fails = _Windows(settings.failed_attempt_window_seconds)
        self._counts_cleared: datetime | None = None
        self._runs = _Windows(settings.run_window_seconds)
        self._all_fails = _Windows(settings.warning_window_seconds)
        self._warn_again_at = clock.elapsed()

    async def live(self) -> bool:
        """Return the switch and raise StoreUnavailable if a needed read fails."""

        return await self._switch.get(self._clock, self._settings.refresh_seconds, self._store.read_switch)

    async def find_code(self, digest: str) -> Code | None:
        """Find a code by hash, refreshing the copies together when they are old."""

        async def read() -> dict[str, Code]:
            return {code.hash: code for code in await self._store.list_codes()}

        codes = await self._codes.get(self._clock, self._settings.refresh_seconds, read)
        return codes.get(digest)

    def update_spent(self, code: Code, spent: int) -> None:
        """Put a settled run's spending into this process's copy of the code.

        The copy keeps it until the next refresh reads the code from the store.
        """

        cached = self._codes.value
        if cached is not None:
            current = cached[1].get(code.hash)
            if current is not None and current.id == code.id:
                cached[1][code.hash] = replace(current, spent=spent)

    async def blocked(self, address: str) -> bool:
        """Return whether the address hash has an active block, including one read after a restart.

        The refresh that reads the blocks also reads when the counts were last cleared. If that
        time changed since the last refresh, this process drops every address's count of failed
        attempts. The count across all addresses, which raises the warning, stays.
        """

        async def read() -> dict[str, Block]:
            cleared = await self._store.read_counts_cleared()
            saved = await self._store.list_blocks(self._clock.now())
            blocks = {block.id: block for block in saved}
            # why: Clear the counts only after both reads succeed, so a failed refresh tries again
            # instead of losing the change.
            if cleared != self._counts_cleared:
                self._fails.clear_all()
                self._counts_cleared = cleared
            return blocks

        blocks = await self._blocks.get(self._clock, self._settings.refresh_seconds, read)
        block = blocks.get(address)
        return block is not None and block.end > self._clock.now()

    async def failed_attempt(self, address: str) -> None:
        """Count a failure for the keyed address and save its block when the count reaches the limit."""

        now = self._clock.elapsed()
        all_fails = self._all_fails.entries("all", now)
        all_fails.append(now)
        if len(all_fails) > self._settings.warning_failed_attempts:
            # why: Only the latest attempts up to the warning count can affect when it fires.
            all_fails.popleft()
        if len(all_fails) >= self._settings.warning_failed_attempts and now >= self._warn_again_at:
            write("WARNING", "gateway_failed_attempts_warning", count=len(all_fails))
            self._warn_again_at = now + self._settings.warning_window_seconds

        async with self._blocks.lock:
            cached = self._blocks.value
            assert cached is not None  # why: Every request reads the blocks before a failure can count.
            blocks = cached[1]
            start = self._clock.now()
            if (active := blocks.get(address)) is not None and active.end > start:
                return
            times = self._fails.entries(address, self._clock.elapsed())
            times.append(self._clock.elapsed())
            if len(times) >= self._settings.failed_attempts_per_address:
                # why: A block that would end after Python's latest date ends on that date, so a long
                # GATEWAY_BLOCK_SECONDS can't overflow.
                latest = datetime.max.replace(tzinfo=UTC)
                seconds_left = (latest - start).total_seconds()
                end = latest if self._settings.block_seconds >= seconds_left else start + timedelta(seconds=self._settings.block_seconds)
                block = Block(address, start, end, len(times))
                blocks[address] = block
                try:
                    await self._store.save_block(block)
                except Exception as exc:
                    write("ERROR", "gateway_block_write_failed", address_hash=address, error_type=type(exc).__name__)
                    raise StoreUnavailable from exc
                # why: Keep the failed attempts until the block is saved, so a failed write can be retried.
                self._fails.clear(address)
                write("INFO", "gateway_block_started", address_hash=address, count=block.count)

    def take_run(self, code_id: str) -> bool:
        """Count a run at this check, returning false if the code has already used its window."""

        now = self._clock.elapsed()
        times = self._runs.entries(code_id, now)
        if len(times) >= self._settings.runs_per_code:
            return False
        times.append(now)
        return True
