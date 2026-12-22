"""Share code records and spending rules between the two gateway stores."""

import asyncio
import hashlib
import secrets
from abc import abstractmethod
from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from typing import Literal, Protocol
from unicodedata import category

from deploydesk_gateway.settings import money

# why: Recalculate the odds of guessing a live code before reducing its random bytes.
_CODE_BYTES = 16
# why: Review how many codes the store will keep before shortening the displayed random id.
_CODE_ID_BYTES = 8
# why: make live-spend prints each label on one line. Measure label lengths in the terminal before raising this.
MAX_LABEL_CHARS = 60


@dataclass(frozen=True)
class Code:
    """Record a code by its hash, with allowance and spent in millionths of a dollar."""

    id: str
    hash: str
    label: str
    allowance: int
    spent: int
    revoked: bool
    created: datetime

    @property
    def allowance_left(self) -> int:
        """Return usable millionths, which can reach zero after a run costs extra."""

        return max(0, self.allowance - self.spent)


@dataclass(frozen=True)
class Block:
    """Record a block by the address's keyed hash, with its UTC times and failure count."""

    id: str
    start: datetime
    end: datetime
    count: int


@dataclass(frozen=True)
class Reservation:
    """Remember where to settle a run, even if UTC rolls into the next month in the meantime."""

    code_id: str
    month: str
    amount: int
    allowance_left: int


class ReservationRefused(Exception):
    """Report which of the three reservation checks kept a run from starting."""

    def __init__(self, reason: Literal["code_revoked", "allowance_used_up", "monthly_limit_reached"]) -> None:
        """Carry a fixed reason for the gateway to translate into a visitor reply."""

        super().__init__(reason)
        self.reason = reason


class Store(Protocol):
    """Store live-mode records, using millionths of a dollar for every stored amount."""

    @abstractmethod
    async def list_codes(self) -> list[Code]:
        """Return the codes, including revoked ones and their hashes."""

    @abstractmethod
    async def add_code(self, code: Code) -> None:
        """Write a new record, raising if its id already exists."""

    @abstractmethod
    async def revoke_code(self, code_id: str) -> None:
        """Revoke the code, raising if its id does not exist."""

    @abstractmethod
    async def read_month(self, month: str) -> int:
        """Return spending for the UTC month YYYY-MM, or zero when it has no record."""

    @abstractmethod
    async def read_switch(self) -> bool:
        """Return whether the switch is on. A missing switch is off."""

    @abstractmethod
    async def set_switch(self, on: bool) -> None:
        """Save the live-mode switch."""

    @abstractmethod
    async def list_blocks(self, now: datetime) -> list[Block]:
        """Return persisted blocks whose end is later than now (UTC)."""

    @abstractmethod
    async def save_block(self, block: Block) -> None:
        """Save the current block for this address's keyed hash."""

    @abstractmethod
    async def delete_block(self, block_id: str) -> None:
        """Remove a block by its keyed hash, even if it is already gone."""

    @abstractmethod
    async def read_counts_cleared(self) -> datetime | None:
        """Return when `make live-unblock ALL=1` last cleared the failed-attempt counts, or None."""

    @abstractmethod
    async def clear_counts(self, at: datetime) -> None:
        """Save the time, so a running gateway drops its failed-attempt counts at its next refresh."""

    @abstractmethod
    async def reserve(self, code_id: str, month: str, amount: int, ceiling: int) -> Reservation:
        """Charge both totals at once, or raise ReservationRefused without changing either."""

    @abstractmethod
    async def settle(self, reservation: Reservation, cost: int) -> Code:
        """Replace the charge in both totals at once and return the updated code record."""


def code_hash(code: str) -> str:
    """Return the SHA-256 hex digest of the code's UTF-8 bytes."""

    return hashlib.sha256(code.encode()).hexdigest()


def validate_label(label: str) -> None:
    """Raise ValueError for a blank label, one longer than MAX_LABEL_CHARS, or one with a control character."""

    if not label.strip() or len(label) > MAX_LABEL_CHARS or any(category(char).startswith("C") for char in label):
        raise ValueError("A code label must be short and contain no control characters")


async def create_code(store: Store, *, allowance: Decimal, label: str, now: datetime) -> tuple[str, str]:
    """Save a new code's hash and return (code, id). Raise ValueError for an invalid allowance or label."""

    amount = money(allowance)
    validate_label(label)
    code = secrets.token_urlsafe(_CODE_BYTES)
    code_id = secrets.token_hex(_CODE_ID_BYTES)
    await store.add_code(Code(code_id, code_hash(code), label, amount, 0, False, now))
    return code, code_id


def check_code(code: Code | None, amount: int) -> Code:
    """Return a usable code or raise ReservationRefused before the store reads the month."""

    if code is None or code.revoked:
        raise ReservationRefused("code_revoked")
    if amount > code.allowance_left:
        raise ReservationRefused("allowance_used_up")
    return code


def reserve_total(spent: int, amount: int, ceiling: int) -> int:
    """Return the new month total, or raise ReservationRefused if it exceeds the ceiling."""

    total = spent + amount
    if total > ceiling:
        raise ReservationRefused("monthly_limit_reached")
    return total


class MemoryStore:
    """Keep the records in one process and count reads for tests of the gateway's caches."""

    def __init__(self) -> None:
        """Start with no records and give both spending operations the same lock."""

        self.read_counts: Counter[str] = Counter()
        self._codes: dict[str, Code] = {}
        self._months: dict[str, int] = {}
        self._blocks: dict[str, Block] = {}
        self._counts_cleared: datetime | None = None
        self._on = False
        self._spending = asyncio.Lock()

    async def list_codes(self) -> list[Code]:
        """Return a snapshot of all code records."""

        self.read_counts["codes"] += 1
        return list(self._codes.values())

    async def add_code(self, code: Code) -> None:
        """Save a new code or raise ValueError if its id is in use."""

        if code.id in self._codes:
            raise ValueError("Code id already exists")
        self._codes[code.id] = code

    async def revoke_code(self, code_id: str) -> None:
        """Mark the code revoked or raise KeyError if its id is unknown."""

        self._codes[code_id] = replace(self._codes[code_id], revoked=True)

    async def read_month(self, month: str) -> int:
        """Read spending for one UTC month, including any outstanding reservations."""

        self.read_counts["month"] += 1
        return self._months.get(month, 0)

    async def read_switch(self) -> bool:
        """Read the switch without creating a record for it."""

        self.read_counts["switch"] += 1
        return self._on

    async def set_switch(self, on: bool) -> None:
        """Set the switch until another write or the store goes away."""

        self._on = on

    async def list_blocks(self, now: datetime) -> list[Block]:
        """Return a snapshot of the blocks whose end is later than now (UTC)."""

        self.read_counts["blocks"] += 1
        return [block for block in self._blocks.values() if block.end > now]

    async def save_block(self, block: Block) -> None:
        """Write a new block or replace the same address's previous block."""

        self._blocks[block.id] = block

    async def delete_block(self, block_id: str) -> None:
        """Remove the block, making a repeated removal safe."""

        self._blocks.pop(block_id, None)

    async def read_counts_cleared(self) -> datetime | None:
        """Count the read, and return when the counts were last cleared, or None."""

        self.read_counts["counts_cleared"] += 1
        return self._counts_cleared

    async def clear_counts(self, at: datetime) -> None:
        """Keep the time the counts were cleared, until the store goes away."""

        self._counts_cleared = at

    async def reserve(self, code_id: str, month: str, amount: int, ceiling: int) -> Reservation:
        """Hold the charge in both totals or raise ReservationRefused before either write."""

        async with self._spending:
            self.read_counts["code"] += 1
            code = check_code(self._codes.get(code_id), amount)
            self._months[month] = reserve_total(await self.read_month(month), amount, ceiling)
            self._codes[code_id] = replace(code, spent=code.spent + amount)
            return Reservation(code_id, month, amount, code.allowance_left - amount)

    async def settle(self, reservation: Reservation, cost: int) -> Code:
        """Replace the reservation with the final cost, in the code and in the reservation's month."""

        async with self._spending:
            self.read_counts["code"] += 1
            code = self._codes[reservation.code_id]
            spent = await self.read_month(reservation.month)
            change = cost - reservation.amount
            saved = replace(code, spent=code.spent + change)
            self._codes[code.id] = saved
            self._months[reservation.month] = spent + change
            return saved
