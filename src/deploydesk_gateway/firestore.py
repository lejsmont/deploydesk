"""Keep gateway records in the project's default Firestore database."""

from dataclasses import asdict, replace
from datetime import datetime
from typing import Any

from google.cloud.firestore_v1 import (
    AsyncClient,
    AsyncDocumentReference,
    AsyncTransaction,
    FieldFilter,
    async_transactional,
)

from deploydesk_gateway.failures import StoreUnavailable
from deploydesk_gateway.store import Block, Code, Reservation, check_code, reserve_total


class FirestoreStore:
    """Use a Firestore async client, with one transaction per reservation or settlement."""

    def __init__(self, client: AsyncClient) -> None:
        """Keep the caller's client, which selects the project and its default database."""

        self._client = client

    async def list_codes(self) -> list[Code]:
        """Read all code records with their document ids."""

        return [
            _code(snapshot.id, snapshot.to_dict() or {})
            async for snapshot in self._client.collection("gateway_codes").stream()
        ]

    async def add_code(self, code: Code) -> None:
        """Write the hash and code details, raising if the id already exists."""

        data = asdict(code)
        data.pop("id")
        await self._client.document("gateway_codes", code.id).create(data)

    async def revoke_code(self, code_id: str) -> None:
        """Mark an existing code revoked without changing its spending."""

        await self._client.document("gateway_codes", code_id).update({"revoked": True})

    async def read_month(self, month: str) -> int:
        """Read spending for the named UTC month, treating a missing record as zero."""

        return await _spent(self._client.document("gateway_months", month))

    async def read_switch(self) -> bool:
        """Return the stored switch, treating a missing document as off."""

        data = await _read(self._client.document("gateway_settings", "switch"))
        if data is None:
            return False
        on = data.get("on")
        if not isinstance(on, bool):
            raise StoreUnavailable
        return on

    async def set_switch(self, on: bool) -> None:
        """Create or replace the live-mode switch document."""

        await self._client.document("gateway_settings", "switch").set({"on": on})

    async def list_blocks(self, now: datetime) -> list[Block]:
        """Read blocks whose stored end time is later than now (UTC)."""

        # why: Filtering in Firestore avoids paying for reads of expired blocks.
        query = self._client.collection("gateway_blocks").where(filter=FieldFilter("end", ">", now))
        return [
            Block(id=snapshot.id, **(snapshot.to_dict() or {}))
            async for snapshot in query.stream()
        ]

    async def save_block(self, block: Block) -> None:
        """Write a block's times and count under the keyed address hash."""

        data = asdict(block)
        data.pop("id")
        await self._client.document("gateway_blocks", block.id).set(data)

    async def delete_block(self, block_id: str) -> None:
        """Remove a block if it is present."""

        await self._client.document("gateway_blocks", block_id).delete()

    async def read_counts_cleared(self) -> datetime | None:
        """Read `gateway_settings/counts_cleared`, or return None if it doesn't exist.

        Raise StoreUnavailable if its `at` field isn't a time.
        """

        data = await _read(self._client.document("gateway_settings", "counts_cleared"))
        if data is None:
            return None
        at = data.get("at")
        if not isinstance(at, datetime):
            raise StoreUnavailable
        return at

    async def clear_counts(self, at: datetime) -> None:
        """Write the time to `gateway_settings/counts_cleared`.

        A running gateway drops its failed-attempt counts when it reads a time it hasn't seen.
        """

        await self._client.document("gateway_settings", "counts_cleared").set({"at": at})

    async def reserve(self, code_id: str, month: str, amount: int, ceiling: int) -> Reservation:
        """Recheck revocation and both spending limits before writing either charge."""

        code_ref = self._client.document("gateway_codes", code_id)
        month_ref = self._client.document("gateway_months", month)

        @async_transactional
        async def charge(transaction: AsyncTransaction) -> Reservation:
            data = await _read(code_ref, transaction)
            code = check_code(_code(code_id, data) if data is not None else None, amount)
            total = reserve_total(await _spent(month_ref, transaction), amount, ceiling)
            transaction.update(code_ref, {"spent": code.spent + amount})
            transaction.set(month_ref, {"spent": total})
            return Reservation(code_id, month, amount, code.allowance_left - amount)

        return await charge(self._client.transaction())

    async def settle(self, reservation: Reservation, cost: int) -> Code:
        """Apply the same cost correction to the code and to the reservation's UTC month."""

        code_ref = self._client.document("gateway_codes", reservation.code_id)
        month_ref = self._client.document("gateway_months", reservation.month)

        @async_transactional
        async def adjust(transaction: AsyncTransaction) -> Code:
            data = await _read(code_ref, transaction)
            if data is None:
                raise StoreUnavailable
            code = _code(reservation.code_id, data)
            spent = await _spent(month_ref, transaction)
            change = cost - reservation.amount
            transaction.update(code_ref, {"spent": code.spent + change})
            transaction.set(month_ref, {"spent": spent + change})
            return replace(code, spent=code.spent + change)

        return await adjust(self._client.transaction())


async def _read(
    ref: AsyncDocumentReference, transaction: AsyncTransaction | None = None,
) -> dict[str, Any] | None:
    try:
        snapshot = await ref.get(transaction=transaction)
        return snapshot.to_dict()
    except Exception as exc:
        raise StoreUnavailable from exc


def _code(code_id: str, data: dict[str, Any]) -> Code:
    try:
        code = Code(id=code_id, **data)
    except TypeError as exc:
        raise StoreUnavailable from exc
    # why: A mistyped allowance or a negative amount spent can make a code look cheaper to use.
    if (
        not isinstance(code.hash, str) or type(code.revoked) is not bool
        or type(code.allowance) is not int or code.allowance <= 0
        or type(code.spent) is not int or code.spent < 0
    ):
        raise StoreUnavailable
    return code


async def _spent(ref: AsyncDocumentReference, transaction: AsyncTransaction | None = None) -> int:
    data = await _read(ref, transaction)
    if data is None:
        return 0
    spent = data.get("spent")
    if type(spent) is not int or spent < 0:
        raise StoreUnavailable
    return spent
