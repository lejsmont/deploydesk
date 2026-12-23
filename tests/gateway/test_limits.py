"""Check the gateway's windows, single reads, and blocks shared across restarts."""

import asyncio
import hmac
import json
from ipaddress import ip_address
from unittest.mock import AsyncMock

import pytest

from deploydesk_gateway.store import MemoryStore
from tests.gateway.support import ADDRESS, OTHER_ADDRESS, TestClock, live


@pytest.mark.parametrize("override", [{}, {"GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS": "2"}])
def test_block_starts_once_and_refuses_without_reading(gateway_env, override, monkeypatch, capsys):
    """The last failed attempt starts one saved block, and a valid code from elsewhere still runs."""

    async def run():
        store = MemoryStore()
        save = AsyncMock(wraps=store.save_block)
        monkeypatch.setattr(store, "save_block", save)
        env = gateway_env | override
        async with live(env, store=store) as rig:
            count = int(env["GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS"])
            for index in range(count):
                route = "code" if index % 2 else "run"
                reply = await rig.request(route, json={"code": "wrong"})
                assert reply.status_code == 403
                assert save.await_count == int(index + 1 == count)
            before = store.read_counts.copy()
            blocked = await rig.request("run?code=wrong", headers={"x-visitor-address": ADDRESS})
            assert (blocked.status_code, blocked.json()) == (429, {"reason": "too_many_attempts"})
            assert (await rig.request()).json() == {"reason": "too_many_attempts"}
            assert store.read_counts == before
            assert not rig.upstream.requests
            other = await rig.request(headers={"x-visitor-address": OTHER_ADDRESS})
            assert other.status_code == 200 and len(rig.upstream.requests) == 1
            (saved,) = await store.list_blocks(rig.clock.now())
            assert saved.id == hmac.digest(rig.settings.address_hash_secret, ip_address(ADDRESS).packed, "sha256").hex()
            assert saved.count == count
            assert (saved.end - saved.start).total_seconds() == int(env["GATEWAY_BLOCK_SECONDS"])

    asyncio.run(run())
    events = [json.loads(row) for row in capsys.readouterr().err.splitlines()]
    assert len([row for row in events if row["event"] == "gateway_block_started"]) == 1


def test_changing_address_hash_secret_changes_the_saved_block_id(gateway_env):
    """Check the saved hash for the same visitor address under each configured secret."""

    async def run():
        packed_address = ip_address(ADDRESS).packed
        block_ids = []
        for secret in (gateway_env["GATEWAY_ADDRESS_HASH_SECRET"], "another-test-address-secret" * 2):
            env = gateway_env | {"GATEWAY_ADDRESS_HASH_SECRET": secret, "GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS": "1"}
            async with live(env) as rig:
                denied = await rig.request("code", headers={"x-visitor-address": ADDRESS}, json={"code": "wrong"})
                assert denied.status_code == 403
                (saved,) = await rig.store.list_blocks(rig.clock.now())
                assert saved.id == hmac.digest(secret.encode(), packed_address, "sha256").hex()
                block_ids.append(saved.id)
        assert block_ids[0] != block_ids[1]

    asyncio.run(run())


def test_wrong_code_costs_no_store_read_with_fresh_copies(gateway_env):
    """With fresh copies in memory, a wrong code costs no read of the store."""

    async def run():
        store = MemoryStore()
        async with live(gateway_env, store=store) as rig:
            assert (await rig.request("code")).status_code == 200
            before = store.read_counts.copy()
            assert (await rig.request("code", json={"code": "missing"})).status_code == 403
            assert store.read_counts == before
            assert not rig.upstream.requests

    asyncio.run(run())


@pytest.mark.parametrize(("first", "second", "other"), [
    ("2001:db8:0:1:a::1", "2001:db8:0:1:b::2", "2001:db8:0:2:a::1"),
    (ADDRESS, "::ffff:192.0.2.10", OTHER_ADDRESS),
])
def test_ip_groups_share_a_count(gateway_env, first, second, other):
    """One IPv6 /64 or one mapped IPv4 address shares the same attempt window and block."""

    async def run():
        async with live(gateway_env | {"GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS": "2"}) as rig:
            for address in (first, second):
                reply = await rig.request("code", headers={"x-visitor-address": address}, json={"code": "wrong"})
                assert reply.status_code == 403
            assert (await rig.request("code", headers={"x-visitor-address": first})).status_code == 429
            assert (await rig.request("code", headers={"x-visitor-address": other})).status_code == 200

    asyncio.run(run())


def test_missing_worker_secret_cannot_add_failed_attempts(gateway_env):
    """Requests with the visitor's header and no worker secret cannot put that address into a block."""

    async def run():
        async with live(gateway_env) as rig:
            for _ in range(rig.settings.failed_attempts_per_address + 1):
                reply = await rig.request("code", headers={"x-gateway-secret": None}, json={"code": "wrong"})
                assert reply.status_code == 403
            for _ in range(rig.settings.failed_attempts_per_address - 1):
                assert (await rig.request("code", json={"code": "wrong"})).status_code == 403
            assert (await rig.request("code")).status_code == 200
            assert not await rig.store.list_blocks(rig.clock.now())

    asyncio.run(run())


@pytest.mark.parametrize("overrides", [{}, {"GATEWAY_WARNING_FAILED_ATTEMPTS": "3", "GATEWAY_WARNING_WINDOW_SECONDS": "11"}])
def test_many_addresses_raise_one_warning_per_window(gateway_env, overrides, capsys):
    """Count across addresses for a warning, and let a valid code run in the same window."""

    async def run():
        selected = gateway_env | overrides
        async with live(selected) as rig:
            count = int(selected["GATEWAY_WARNING_FAILED_ATTEMPTS"])
            window = int(selected["GATEWAY_WARNING_WINDOW_SECONDS"])

            def warnings_seen():
                return [row for line in capsys.readouterr().err.splitlines()
                        if (row := json.loads(line))["event"] == "gateway_failed_attempts_warning"]

            async def fail_at(index):
                reply = await rig.request("code", headers={"x-visitor-address": f"203.0.113.{index}"}, json={"code": "wrong"})
                assert reply.status_code == 403

            for index in range(1, count):
                await fail_at(index)
            assert warnings_seen() == []
            await fail_at(count)
            (warning,) = warnings_seen()
            assert warning["severity"] == "WARNING" and warning["count"] == count
            await fail_at(count + 1)
            assert warnings_seen() == []
            assert (await rig.request()).status_code == 200
            rig.clock.advance(window + 1)
            for index in range(1, count + 1):
                await fail_at(index)
            assert len(warnings_seen()) == 1
            assert not await rig.store.list_blocks(rig.clock.now())

    asyncio.run(run())


def test_warning_window_drops_old_attempts_even_before_first_warning(gateway_env, capsys):
    """A combined count from two separate windows cannot raise a warning."""

    async def run():
        sample = gateway_env | {"GATEWAY_WARNING_FAILED_ATTEMPTS": "2", "GATEWAY_WARNING_WINDOW_SECONDS": "7"}
        async with live(sample) as rig:
            await rig.request("code", json={"code": "first"})
            rig.clock.advance(7)
            await rig.request("code", json={"code": "second"}, headers={"x-visitor-address": OTHER_ADDRESS})
            assert "gateway_failed_attempts_warning" not in capsys.readouterr().err

    asyncio.run(run())


@pytest.mark.parametrize("overrides", [{}, {"GATEWAY_BLOCK_SECONDS": "7"}])
def test_block_survives_restart_and_expires_at_its_end(gateway_env, overrides):
    """A new gateway reads the stored block and stops refusing once the clock reaches its end."""

    async def run():
        store = MemoryStore()
        clock = TestClock()
        env = gateway_env | overrides
        async with live(env, store=store, clock=clock) as first:
            for _ in range(first.settings.failed_attempts_per_address):
                await first.request("code", json={"code": "wrong"})
        async with live(env, store=store, clock=clock) as restarted:
            clock.advance(int(env["GATEWAY_BLOCK_SECONDS"]) - 1)
            assert (await restarted.request()).status_code == 429
            clock.advance(1)
            assert (await restarted.request()).status_code == 200

    asyncio.run(run())


@pytest.mark.parametrize("overrides", [{}, {"GATEWAY_REFRESH_SECONDS": "2"}])
def test_store_block_removal_switch_and_codes_wait_for_refresh(gateway_env, overrides):
    """A fresh copy is reused, then the gateway picks up each changed collection when it next needs it."""

    async def run():
        store = MemoryStore()
        env = gateway_env | overrides
        async with live(env, store=store) as rig:
            for _ in range(rig.settings.failed_attempts_per_address):
                await rig.request("code", json={"code": "wrong"})
            (block,) = await store.list_blocks(rig.clock.now())
            await store.delete_block(block.id)
            await store.set_switch(False)
            assert (await rig.request("status")).json() == {"live": True}
            assert (await rig.request("code")).status_code == 429
            rig.clock.advance(int(env["GATEWAY_REFRESH_SECONDS"]) + 0.01)
            assert (await rig.request("status")).json() == {"live": False}
            assert (await rig.request("code")).status_code == 503
            await store.set_switch(True)
            rig.clock.advance(int(env["GATEWAY_REFRESH_SECONDS"]) + 0.01)
            assert (await rig.request("code")).status_code == 200
            assert store.read_counts["switch"] == 3

    asyncio.run(run())


@pytest.mark.parametrize("overrides", [{}, {"GATEWAY_FAILED_ATTEMPT_WINDOW_SECONDS": "13"}])
def test_old_failed_attempts_do_not_start_a_block(gateway_env, overrides):
    """A prior failure drops out of the sliding window at the configured number of seconds."""

    async def run():
        env = gateway_env | overrides
        async with live(env) as rig:
            for _ in range(rig.settings.failed_attempts_per_address - 1):
                await rig.request("code", json={"code": "wrong"})
            rig.clock.advance(int(env["GATEWAY_FAILED_ATTEMPT_WINDOW_SECONDS"]))
            await rig.request("code", json={"code": "still wrong"})
            assert (await rig.request("code")).status_code == 200
            assert not await rig.store.list_blocks(rig.clock.now())

    asyncio.run(run())


@pytest.mark.parametrize("overrides", [{}, {"GATEWAY_RUNS_PER_CODE": "2", "GATEWAY_RUN_WINDOW_SECONDS": "17"}])
def test_run_rate_counts_each_code_for_its_window(gateway_env, overrides):
    """The next run after the code's limit waits for the configured window, even at another address."""

    async def run():
        env = gateway_env | overrides
        limit = int(env["GATEWAY_RUNS_PER_CODE"])
        window = int(env["GATEWAY_RUN_WINDOW_SECONDS"])
        async with live(env) as rig:
            for _ in range(limit):
                assert (await rig.request()).status_code == 200
            rig.clock.advance(window - 1)
            reply = await rig.request(headers={"x-visitor-address": OTHER_ADDRESS})
            assert (reply.status_code, reply.json()) == (429, {"reason": "too_many_runs"})
            assert len(rig.upstream.requests) == limit
            rig.clock.advance(1)
            assert (await rig.request()).status_code == 200

    asyncio.run(run())


def test_run_rate_drops_a_run_older_than_its_window(gateway_env):
    """An expired run frees one place without dropping the newer run from the count."""

    async def run():
        env = gateway_env | {"GATEWAY_RUNS_PER_CODE": "2"}
        window = int(env["GATEWAY_RUN_WINDOW_SECONDS"])
        async with live(env) as rig:
            assert (await rig.request()).status_code == 200
            rig.clock.advance(window - 1)
            assert (await rig.request()).status_code == 200
            rig.clock.advance(1)
            assert (await rig.request()).status_code == 200
            reply = await rig.request()
            assert (reply.status_code, reply.json()) == (429, {"reason": "too_many_runs"})

    asyncio.run(run())


@pytest.mark.parametrize("read", ["read_switch", "list_blocks", "read_counts_cleared", "list_codes"])
def test_concurrent_requests_share_one_in_flight_read(gateway_env, monkeypatch, read):
    """Requests that need the same copy at once share one read of the store."""

    async def run():
        store = MemoryStore()
        entered, release = asyncio.Event(), asyncio.Event()
        original = getattr(store, read)

        async def hold(*args):
            entered.set()
            await release.wait()
            return await original(*args)

        delayed = AsyncMock(side_effect=hold)
        monkeypatch.setattr(store, read, delayed)
        async with live(gateway_env, store=store) as rig, asyncio.TaskGroup() as group:
            tasks = [group.create_task(rig.request("code")) for _ in range(12)]
            await asyncio.wait_for(entered.wait(), 3)
            release.set()
        assert all(task.result().status_code == 200 for task in tasks)
        assert delayed.await_count == 1

    asyncio.run(run())


@pytest.mark.parametrize("read", ["list_blocks", "read_counts_cleared", "list_codes"])
def test_failed_refresh_does_not_use_old_records(gateway_env, monkeypatch, read):
    """When a refresh fails, the next request that needs the copy is refused, not served from old records."""

    async def run():
        store = MemoryStore()
        async with live(gateway_env, store=store) as rig:
            assert (await rig.request("code")).status_code == 200
            monkeypatch.setattr(store, read, AsyncMock(side_effect=ConnectionError("offline")))
            rig.clock.advance(rig.settings.refresh_seconds)
            refusal = await rig.request()
            assert (refusal.status_code, refusal.json()) == (503, {"reason": "store_unavailable"})
            assert not rig.upstream.requests

    asyncio.run(run())


def test_body_refusals_count_toward_block_and_block_write_failure_stops_request(gateway_env, monkeypatch, capsys):
    """Malformed and oversized bodies count. A failed block write is retried after a refresh."""

    async def run():
        store = MemoryStore()
        monkeypatch.setattr(store, "save_block", AsyncMock(side_effect=OSError("private details")))
        env = gateway_env | {"GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS": "2"}
        async with live(env, store=store) as rig:
            assert (await rig.request("code", content=b"[?]")).status_code == 403
            reply = await rig.request(content=b" " * (16 * 1024 + 1))
            assert (reply.status_code, reply.json()) == (503, {"reason": "store_unavailable"})
            assert (await rig.request()).status_code == 429
            rig.clock.advance(rig.settings.refresh_seconds)
            reply = await rig.request("code", json={"code": "wrong"})
            assert (reply.status_code, reply.json()) == (503, {"reason": "store_unavailable"})
            assert not rig.upstream.requests

    asyncio.run(run())
    error = capsys.readouterr().err
    assert "gateway_block_write_failed" in error and "private details" not in error


def test_long_block_clamps_end_to_latest_date(gateway_env):
    """A block that would extend past the latest date is saved at that date."""
    from datetime import UTC, datetime, timedelta

    async def run():
        env = gateway_env | {"GATEWAY_BLOCK_SECONDS": str(timedelta.max.days * 86400),
                             "GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS": "1"}
        async with live(env) as rig:
            assert (await rig.request("code", json={"code": "wrong"})).status_code == 403
            (block,) = await rig.store.list_blocks(rig.clock.now())
            assert block.end == datetime.max.replace(tzinfo=UTC)

    asyncio.run(run())
