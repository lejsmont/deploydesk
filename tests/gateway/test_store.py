"""Run the same store contract in memory and through Firestore's async transaction wrapper."""

import asyncio
import base64
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from unittest.mock import Mock

import httpx
import pytest
from google.api_core.exceptions import Aborted

from deploydesk_gateway import app as gateway_app
from deploydesk_gateway.failures import StoreUnavailable
from deploydesk_gateway.firestore import FirestoreStore
from deploydesk_gateway.store import Block, MemoryStore, ReservationRefused, code_hash, create_code
from tests.gateway.support import MONTH, TestClock, live


class FirestoreClient:
    """Stand in for the client and record which document operations the store requests."""

    def __init__(self):
        self.documents = {}
        self.reads = []
        self.lock = asyncio.Lock()
        self.conflicts = 0
        self.attempts = 0
        self.max_attempts = 3
        self.unreadable = set()

    def collection(self, name):
        """Return a collection that can stream stored documents."""

        return Collection(self, name)

    def document(self, collection, document_id):
        """Return a reference with the same two path parts as the Firestore call."""

        return Document(self, (collection, document_id))

    def transaction(self):
        """Return a transaction the SDK can begin, commit and retry."""

        return Transaction(self)


class Collection:
    """Yield the snapshots for one named collection."""

    def __init__(self, client, name):
        self.client = client
        self.name = name
        self.filter = None

    def where(self, *, filter):
        """Filter the documents before counting the reads."""
        self.filter = filter
        return self

    async def stream(self):
        self.client.reads.append((self.name,))
        for (collection, document_id), data in self.client.documents.copy().items():
            if collection == self.name:
                if self.filter is not None:
                    assert self.filter.field_path == "end" and self.filter.op_string == ">"
                    if data["end"] <= self.filter.value:
                        continue
                self.client.reads.append((collection, document_id))
                yield Snapshot(document_id, data.copy())


class Snapshot:
    """Carry a document id and its data, if that document exists."""

    def __init__(self, document_id, data):
        self.id = document_id
        self.data = data

    def to_dict(self):
        """Return a copy so a caller cannot change the stand-in's stored data by changing the reply."""

        return self.data.copy() if self.data is not None else None


class Document:
    """Read and write one of the stand-in's composite document keys."""

    def __init__(self, client, key):
        self.client = client
        self.key = key

    async def get(self, *, transaction):
        if transaction is not None:
            assert not transaction.writes, "Firestore reads must precede writes in a transaction"
        self.client.reads.append(self.key)
        if self.key in self.client.unreadable:
            raise OSError("private document read error")
        return Snapshot(self.key[1], self.client.documents.get(self.key))

    async def set(self, data):
        self.client.documents[self.key] = data.copy()

    async def create(self, data):
        if self.key in self.client.documents:
            raise ValueError("The document exists")
        await self.set(data)

    async def update(self, data):
        self.client.documents[self.key].update(data)

    async def delete(self):
        self.client.documents.pop(self.key, None)


class Transaction:
    """Model Firestore's all-or-nothing writes and allow the SDK to retry commit conflicts."""

    def __init__(self, client):
        self.client = client
        self._id = None
        self._read_only = False
        self._max_attempts = client.max_attempts
        self.writes = {}
        self._has_lock = False

    def _clean_up(self):
        self._id = None
        self.writes.clear()

    async def _begin(self, *, retry_id):
        await self.client.lock.acquire()
        self._has_lock = True
        self.client.attempts += 1
        self._id = retry_id or b"test-transaction"

    async def _commit(self):
        try:
            if self.client.conflicts:
                self.client.conflicts -= 1
                raise Aborted("Write conflicted")
            self.client.documents.update(self.writes)
        finally:
            await self._rollback()

    async def _rollback(self):
        if self._has_lock:
            self.client.lock.release()
            self._has_lock = False

    def update(self, document, data):
        self.writes[document.key] = self.client.documents[document.key] | data

    def set(self, document, data):
        self.writes[document.key] = data.copy()


@pytest.fixture(params=["memory", "firestore"])
def store(request):
    """Provide both stores for each shared contract test without connecting to Firestore."""

    return MemoryStore() if request.param == "memory" else FirestoreStore(FirestoreClient())


def test_list_blocks_reads_only_blocks_in_force(store):
    """A refresh reads one active block even when a thousand expired ones remain."""

    async def run():
        now = TestClock().now()
        for index in range(1000):
            await store.save_block(Block(str(index), now - timedelta(hours=1), now, 5))
        active = Block("active", now, now + timedelta(hours=1), 5)
        await store.save_block(active)
        assert await store.list_blocks(now) == [active]
        if isinstance(store, FirestoreStore):
            assert store._client.reads == [("gateway_blocks",), ("gateway_blocks", "active")]

    asyncio.run(run())


def test_store_admin_contract(store):
    """Create a code once, keep only its hash, and read, change or remove the saved controls."""

    async def run():
        now = TestClock().now()
        assert await store.read_switch() is False
        await store.set_switch(True)
        assert await store.read_switch() is True
        await store.set_switch(False)
        assert await store.read_switch() is False
        assert await store.read_counts_cleared() is None
        await store.clear_counts(now)
        assert await store.read_counts_cleared() == now
        with pytest.raises(ValueError, match="label"):
            await create_code(store, allowance=Decimal("1.00"), label="  ", now=now)
        with pytest.raises(ValueError, match="Money"):
            await create_code(store, allowance=Decimal("0"), label="Test", now=now)
        plaintext, code_id = await create_code(store, allowance=Decimal("1.000012"), label="Demo visitor", now=now)
        assert len(base64.urlsafe_b64decode(plaintext + "==")) >= 16
        assert code_id != plaintext
        (code,) = await store.list_codes()
        assert code.id == code_id and code.hash == code_hash(plaintext)
        assert code.label == "Demo visitor" and code.created == now
        assert code.allowance == 1_000_012 and code.spent == 0 and not code.revoked
        assert plaintext not in repr(code)
        with pytest.raises(ValueError):
            await store.add_code(code)
        await store.revoke_code(code_id)
        assert await store.list_codes() == [replace(code, revoked=True)]
        block = Block("address-hash", now, now + timedelta(hours=1), 5)
        await store.save_block(block)
        assert await store.list_blocks(now) == [block]
        await store.delete_block(block.id)
        await store.delete_block(block.id)
        assert await store.list_blocks(now) == []

    asyncio.run(run())


def test_store_budget_checks_and_settlement_contract(store):
    """Check revocation first, allowance second and month third. Settle both records in the original month."""

    async def run():
        _, code_id = await create_code(store, allowance=Decimal("0.000010"), label="Test", now=TestClock().now())
        reserved = await store.reserve(code_id, MONTH, 6, 8)
        assert reserved.allowance_left == 4
        with pytest.raises(ReservationRefused, match="allowance_used_up"):
            await store.reserve(code_id, MONTH, 6, 8)
        with pytest.raises(ReservationRefused, match="monthly_limit_reached"):
            await store.reserve(code_id, MONTH, 4, 8)
        assert await store.read_month(MONTH) == 6
        await store.revoke_code(code_id)
        with pytest.raises(ReservationRefused, match="code_revoked"):
            await store.reserve(code_id, MONTH, 15, 8)
        with pytest.raises(ReservationRefused, match="code_revoked"):
            await store.reserve("unknown-id", MONTH, 1, 8)
        updated = await store.settle(reserved, 3)
        assert updated.spent == 3 and updated.allowance_left == 7 and updated.revoked
        assert await store.list_codes() == [updated]
        assert await store.read_month(MONTH) == 3
        assert await store.read_month("2027-01") == 0

    asyncio.run(run())


def test_firestore_document_paths_and_money(gateway_env):
    """Check the documented document paths and whole-millionth values written to Firestore."""

    async def run():
        client = FirestoreClient()
        store = FirestoreStore(client)
        async with live(gateway_env, store=store) as rig:
            code_path = ("gateway_codes", rig.code_id)
            document = client.documents[code_path]
            assert set(document) == {"hash", "label", "allowance", "spent", "revoked", "created"}
            assert rig.code not in repr(client.documents)
            for field in ("allowance", "spent"):
                assert type(document[field]) is int
            assert client.documents[("gateway_settings", "switch")] == {"on": True}
            await store.clear_counts(rig.clock.now())
            assert client.documents[("gateway_settings", "counts_cleared")] == {"at": rig.clock.now()}
            assert await store.read_counts_cleared() == rig.clock.now()
            assert (await rig.request()).status_code == 200
            assert client.documents[("gateway_months", MONTH)] == {"spent": 0}
            for _ in range(rig.settings.failed_attempts_per_address):
                await rig.request("code", json={"code": "wrong"})
            (block,) = await store.list_blocks(rig.clock.now())
            assert set(client.documents[("gateway_blocks", block.id)]) == {"start", "end", "count"}

    asyncio.run(run())


def test_firestore_sdk_retries_then_never_starts_a_run_when_retries_run_out(gateway_env):
    """Use the real SDK's retry wrapper with local commit conflicts and check that writes cannot split."""

    async def run():
        client = FirestoreClient()
        store = FirestoreStore(client)
        async with live(gateway_env, store=store) as rig:
            client.conflicts = client.max_attempts
            reply = await rig.request()
            assert (reply.status_code, reply.json()) == (503, {"reason": "reservation_failed"})
            assert not rig.upstream.requests
            assert client.attempts == client.max_attempts
            (saved,) = await store.list_codes()
            assert saved.spent == 0 and await store.read_month(MONTH) == 0
            client.conflicts = 1
            reply = await rig.request()
            assert reply.status_code == 200 and len(rig.upstream.requests) == 1
            assert client.attempts == client.max_attempts + 3

    asyncio.run(run())


def test_firestore_rechecks_code_before_month_and_read_failures_are_distinct(gateway_env):
    """An unreadable code or month stops the transaction, before any possible upstream call."""

    async def run():
        client = FirestoreClient()
        store = FirestoreStore(client)
        async with live(gateway_env, store=store) as rig:
            assert (await rig.request("code")).status_code == 200
            client.reads.clear()
            code = ("gateway_codes", rig.code_id)
            month = ("gateway_months", MONTH)
            for unreachable, reads in ((code, [code]), (month, [code, month])):
                client.unreadable = {unreachable}
                reply = await rig.request()
                assert (reply.status_code, reply.json()) == (503, {"reason": "store_unavailable"})
                assert client.reads == reads
                client.reads.clear()
            assert not rig.upstream.requests

    asyncio.run(run())


def test_firestore_malformed_values_do_not_enable_spending():
    """Reject an invalid switch or total, and leave the month's charges if a code record vanishes."""

    async def run():
        client = FirestoreClient()
        store = FirestoreStore(client)
        client.documents[("gateway_settings", "switch")] = {"on": "off"}
        with pytest.raises(StoreUnavailable):
            await store.read_switch()
        client.documents[("gateway_settings", "counts_cleared")] = {"at": "2026-12-31"}
        with pytest.raises(StoreUnavailable):
            await store.read_counts_cleared()
        client.documents[("gateway_months", MONTH)] = {"spent": "0"}
        with pytest.raises(StoreUnavailable):
            await store.read_month(MONTH)
        client.documents[("gateway_months", MONTH)] = {"spent": 0}
        _, code_id = await create_code(store, allowance=Decimal("1.00"), label="Test", now=TestClock().now())
        client.documents[("gateway_months", MONTH)] = {"spent": -1}
        with pytest.raises(StoreUnavailable):
            await store.read_month(MONTH)
        with pytest.raises(StoreUnavailable):
            await store.reserve(code_id, MONTH, 1, 100)
        client.documents[("gateway_months", MONTH)] = {"spent": 0}
        reserved = await store.reserve(code_id, MONTH, 1, 100)
        del client.documents[("gateway_codes", code_id)]
        with pytest.raises(StoreUnavailable):
            await store.settle(reserved, 0)
        assert await store.read_month(MONTH) == 1

    asyncio.run(run())


@pytest.mark.parametrize("missing_label", [True, False], ids=["missing-field", "unknown-field"])
def test_firestore_code_with_a_missing_or_unknown_field_is_unavailable(missing_label):
    """A malformed code record stops both reads and reservations without changing the month's charges."""

    async def run():
        client = FirestoreClient()
        store = FirestoreStore(client)
        _, code_id = await create_code(store, allowance=Decimal("1.00"), label="Test", now=TestClock().now())
        record = client.documents[("gateway_codes", code_id)]
        if missing_label:
            del record["label"]
        else:
            record["unknown"] = "extra"
        before = await store.read_month(MONTH)
        with pytest.raises(StoreUnavailable):
            await store.list_codes()
        with pytest.raises(StoreUnavailable):
            await store.reserve(code_id, MONTH, 1, 100)
        assert await store.read_month(MONTH) == before

    asyncio.run(run())


@pytest.mark.parametrize("mode", [None, "memory"])
def test_store_setting_selects_firestore_or_memory(gateway_env, mode, monkeypatch):
    """The sample setting constructs the default Firestore client, and memory avoids it entirely."""

    async def run():
        client = FirestoreClient()
        client.documents[("gateway_settings", "switch")] = {"on": True}
        factory = Mock(return_value=client)
        monkeypatch.setattr(gateway_app, "AsyncClient", factory)
        env = gateway_env if mode is None else gateway_env | {"GATEWAY_STORE": mode}
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        app = gateway_app.create_app()
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            base_url="http://gateway.test", transport=httpx.ASGITransport(app=app),
        ) as transport:
            response = await transport.get("/live/status", headers={"X-Gateway-Secret": env["GATEWAY_WORKER_SECRET"]})
            assert response.json() == {"live": mode is None}
        if mode is None:
            factory.assert_called_once_with()
        else:
            factory.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("bad_value", [{"spent": -1}, {"allowance": "1.00"}, {"revoked": 0}, {"hash": False}])
def test_malformed_firestore_code_stops_before_a_paid_call(gateway_env, bad_value):
    """Treat unreadable stored amounts, revocation and hashes as a store read failure."""

    async def run():
        client = FirestoreClient()
        store = FirestoreStore(client)
        async with live(gateway_env, store=store) as rig:
            client.documents[("gateway_codes", rig.code_id)].update(bad_value)
            result = await rig.request()
            assert (result.status_code, result.json()) == (503, {"reason": "store_unavailable"})
            assert not rig.upstream.requests

    asyncio.run(run())
