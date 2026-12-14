"""Observe the live relay from its first byte through settlement and its last line."""

import asyncio
import json
import threading
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from deploydesk_gateway.cost import reservation_cost
from deploydesk_gateway.relay import id_token
from deploydesk_gateway.settings import dollars
from deploydesk_gateway.store import Code, MemoryStore, Reservation
from tests.gateway.support import FINISHED, MONTH, Chunks, TestClock, Upstream, live

_STARTED = b'{ "event": "step_started", "step": "draft", "question_id": "caf\xc3\xa9" }\r\n'
_STEP = b'{"event":"step_finished","step":"draft","tokens":[{"input_tokens":1,"output_tokens":2}]}\n'
_REVIEW = b'{"event":"step_finished","step":"review","tokens":[{"input_tokens":3,"output_tokens":4}]}\n'
_UNKNOWN = b'{"event":"step_finished","step":"draft","tokens":[{"input_tokens":null,"output_tokens":2}]}\n'


def test_gateway_waits_for_upstream_200_and_streams_each_line_as_it_arrives(gateway_env):
    """ASGI sends the first line while DeployDesk is still running and before any settlement."""

    async def run():
        entered, can_start, can_finish = asyncio.Event(), asyncio.Event(), asyncio.Event()
        cut = _STARTED.index(b"\xc3") + 1
        stream = Chunks(_STARTED[:cut], _STARTED[cut:] + _STEP[:9], _STEP[9:], FINISHED, release=can_finish)

        async def hold(_: httpx.Request) -> httpx.Response:
            entered.set()
            await can_start.wait()
            return httpx.Response(200, stream=stream)

        async with live(gateway_env, upstream=Upstream(hold)) as rig:
            exchange = rig.exchange()
            async with asyncio.TaskGroup() as group:
                group.create_task(exchange.run())
                try:
                    await asyncio.wait_for(entered.wait(), 3)
                    assert not exchange.messages
                    can_start.set()
                    await asyncio.wait_for(exchange.first_line.wait(), 3)
                    assert exchange.messages[1]["body"] == _STARTED
                    assert await rig.store.read_month(MONTH) == 102_000
                    assert not stream.closed
                finally:
                    can_start.set()
                    can_finish.set()
            first, *messages = exchange.messages
            assert first["status"] == 200 and dict(first["headers"]) == {
                b"cache-control": b"no-store", b"content-type": b"application/x-ndjson",
            }
            assert [message["body"] for message in messages[:-1]] == [_STARTED, _STEP, FINISHED]
            assert messages[-1]["more_body"] is False and messages[-1]["body"].endswith(b"\n")
            end = json.loads(messages[-1]["body"])
            assert end == {"event": "gateway_finished", "cost_usd": 0.000022, "cost_measured": True,
                           "allowance_left_usd": 0.999978, "prices_date": gateway_env["GATEWAY_PRICES_DATE"]}
            assert await rig.store.read_month(MONTH) == 22
            assert (await rig.request("code")).json() == {"allowance_left_usd": end["allowance_left_usd"]}

    asyncio.run(run())


@pytest.mark.parametrize("prices_date", [None, "2026-12-01"])
def test_review_cost_and_prices_date_reach_receipt(gateway_env, prices_date):
    """Report the configured price date and charge answer review at its own rates."""

    async def run():
        env = gateway_env if prices_date is None else gateway_env | {"GATEWAY_PRICES_DATE": prices_date}

        async def respond(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, stream=Chunks(_STEP + _REVIEW + FINISHED))

        async with live(env, upstream=Upstream(respond)) as rig:
            reply = await rig.request(json={"code": rig.code, "question": "A question", "answer_review": True})
            sent = rig.upstream.requests[0]
            assert json.loads(sent.content) == {"question": "A question", "answer_review": True}
            end = json.loads(reply.content.splitlines()[-1])
            assert end["prices_date"] == env["GATEWAY_PRICES_DATE"]
            assert end["cost_usd"] == 0.000114 and end["cost_measured"] is True

    asyncio.run(run())


@pytest.mark.parametrize(("pieces", "error", "reason"), [
    ((_UNKNOWN, FINISHED), None, "unknown_tokens"),
    ((b"invalid\n", FINISHED), None, "invalid_stream"),
    ((b'{"event":"step_finished","step":"draft","tokens":[{"input_tokens":1,"output_tokens":-2}]}\n', FINISHED), None, "invalid_stream"),
    ((b'{"event":"run_failed"}\n',), None, "run_failed"),
    ((_STEP,), httpx.ReadError("private upstream failure"), "stream_broken"),
    ((_STEP,), None, "stream_incomplete"),
    ((_STEP, FINISHED.rstrip(b"\n")), None, "stream_incomplete"),
    ((FINISHED, _STARTED), None, "invalid_stream"),
])
def test_unmeasurable_stream_keeps_the_whole_reservation(gateway_env, pieces, error, reason, capsys):
    """Unknown token counts, a broken or missing last line, or a failed connection cost the whole reservation."""

    async def run():
        async def respond(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, stream=Chunks(*pieces, error=error))

        async with live(gateway_env, upstream=Upstream(respond)) as rig:
            reply = await rig.request()
            assert reply.status_code == 200
            upstream_lines = b"".join(piece for piece in pieces if piece.endswith(b"\n"))
            assert reply.content.startswith(upstream_lines)
            end = json.loads(reply.content.splitlines()[-1])
            assert end["cost_usd"] == 0.102 and end["cost_measured"] is False
            assert end["allowance_left_usd"] == 0.898
            assert await rig.store.read_month(MONTH) == 102_000

    asyncio.run(run())
    err = capsys.readouterr().err
    assert json.loads(err)["reason"] == reason
    assert "private upstream failure" not in err


@pytest.mark.parametrize("status", [301, 401, 503])
def test_upstream_non_200_refunds_and_returns_fixed_502(gateway_env, status):
    """A reply other than 200 from the live service costs nothing, and the visitor gets only a fixed 502."""

    async def run():
        async def respond(_: httpx.Request) -> httpx.Response:
            return httpx.Response(status, content=b"upstream private body", headers={"Location": "https://no-redirect.test"})

        async with live(gateway_env, upstream=Upstream(respond)) as rig:
            reply = await rig.request()
            assert (reply.status_code, reply.json()) == (502, {"reason": "live_service_unavailable"})
            assert len(rig.upstream.requests) == 1 and await rig.store.read_month(MONTH) == 0
            assert (await rig.request("code")).json() == {"allowance_left_usd": 1.0}

    asyncio.run(run())


def test_upstream_transport_failure_before_headers_keeps_reservation(gateway_env):
    """Without an HTTP reply, the gateway cannot know what DeployDesk already spent."""

    async def run():
        async def fail(_: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("private URL or credential")

        async with live(gateway_env, upstream=Upstream(fail)) as rig:
            reply = await rig.request()
            assert (reply.status_code, reply.json()) == (502, {"reason": "live_service_unavailable"})
            assert await rig.store.read_month(MONTH) == 102_000

    asyncio.run(run())


@pytest.mark.parametrize(("phase", "alternate"), [("body", None), ("body", "181"), ("headers", "3")])
def test_gateway_deadline_covers_headers_and_body(gateway_env, phase, alternate, capsys):
    """Count the timeout from the call to the live service, before its headers arrive. A timed-out run keeps its reservation."""

    async def run():
        active, release = asyncio.Event(), asyncio.Event()
        env = gateway_env if alternate is None else gateway_env | {"GATEWAY_TIMEOUT_SECONDS": alternate}
        clock = TestClock()

        async def respond(_: httpx.Request) -> httpx.Response:
            active.set()
            if phase == "headers":
                await release.wait()
            return httpx.Response(200, stream=Chunks(_STARTED, release=release))

        async with live(env, clock=clock, upstream=Upstream(respond)) as rig:
            exchange = rig.exchange()
            task = asyncio.create_task(exchange.run())
            try:
                await asyncio.wait_for((active if phase == "headers" else exchange.first_line).wait(), 3)
                seconds = float(env["GATEWAY_TIMEOUT_SECONDS"])
                clock.advance(seconds - 1)
                assert not task.done()
                assert all(timeout.when() is None for timeout in clock.deadlines)
                clock.advance(1)
                await asyncio.wait_for(task, 3)
                end = json.loads(exchange.messages[-1]["body"])
                if phase == "headers":
                    assert exchange.messages[0]["status"] == 502 and end == {"reason": "live_service_unavailable"}
                else:
                    assert exchange.messages[0]["status"] == 200 and end["cost_measured"] is False
                assert await rig.store.read_month(MONTH) == 102_000
            finally:
                release.set()
                await task

    asyncio.run(run())
    assert json.loads(capsys.readouterr().err)["reason"] == "timeout"


def test_timed_out_stream_keeps_reservation_without_a_settlement_write(gateway_env, monkeypatch, capsys):
    """A timed-out run keeps its reservation with no write to the store, so no settlement error is logged.

    A settle that ran here had no time left, so it failed and logged a false error on every timeout.
    """

    async def run():
        clock = TestClock()
        store = MemoryStore()
        release = asyncio.Event()
        original_settle = store.settle

        async def yielding_settle(reservation: Reservation, cost: int) -> Code:
            await asyncio.sleep(0)
            return await original_settle(reservation, cost)

        settle = AsyncMock(side_effect=yielding_settle)
        monkeypatch.setattr(store, "settle", settle)

        async def respond(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, stream=Chunks(_STARTED, release=release))

        async with live(gateway_env, store=store, clock=clock, upstream=Upstream(respond)) as rig:
            exchange = rig.exchange()
            async with asyncio.TaskGroup() as group:
                task = group.create_task(exchange.run())
                try:
                    await asyncio.wait_for(exchange.first_line.wait(), 3)
                    clock.advance(rig.settings.timeout_seconds)
                    await asyncio.wait_for(task, 3)
                finally:
                    release.set()
            receipt = json.loads(exchange.messages[-1]["body"])
            assert receipt["event"] == "gateway_finished" and receipt["cost_measured"] is False
            assert receipt["cost_usd"] == 0.102 and receipt["allowance_left_usd"] == 0.898
            assert await store.read_month(MONTH) == 102_000
            logs = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
            assert all(row["event"] != "gateway_settlement_failed" for row in logs)
            assert logs[-1]["reason"] == "timeout"
            settle.assert_not_awaited()

    asyncio.run(run())


def test_run_cost_equal_to_reservation_keeps_measured_receipt_without_a_write(gateway_env, monkeypatch):
    """A measured cost equal to the reservation needs no write, and the last line still marks it measured."""

    async def run():
        store = MemoryStore()
        settle = AsyncMock(wraps=store.settle)
        monkeypatch.setattr(store, "settle", settle)

        async def respond(_: httpx.Request) -> httpx.Response:
            step = b'{"event":"step_finished","step":"draft","tokens":[{"input_tokens":0,"output_tokens":10200}]}\n'
            return httpx.Response(200, stream=Chunks(step, FINISHED))

        async with live(gateway_env, store=store, upstream=Upstream(respond)) as rig:
            reply = await rig.request()
            receipt = json.loads(reply.content.splitlines()[-1])
            assert receipt["cost_usd"] == 0.102 and receipt["cost_measured"] is True
            assert receipt["allowance_left_usd"] == 0.898
            assert await store.read_month(MONTH) == 102_000
            settle.assert_not_awaited()

    asyncio.run(run())


@pytest.mark.parametrize("departure", ["receive", "send", "cancel", "before_headers"])
def test_visitor_departure_keeps_reservation_without_a_write(gateway_env, departure, monkeypatch, capsys):
    """When the visitor leaves, the run keeps its whole reservation, even when the server cancels the request."""

    async def run():
        release = asyncio.Event()
        entered = asyncio.Event()
        store = MemoryStore()
        settle = AsyncMock(wraps=store.settle)
        monkeypatch.setattr(store, "settle", settle)
        stream = Chunks(_STARTED, release=release)

        async def respond(_: httpx.Request) -> httpx.Response:
            entered.set()
            if departure == "before_headers":
                await release.wait()
            return httpx.Response(200, stream=stream)

        async with live(gateway_env, store=store, upstream=Upstream(respond)) as rig:
            exchange = rig.exchange(break_send=departure == "send")
            task = asyncio.create_task(exchange.run())
            try:
                await asyncio.wait_for((entered if departure == "before_headers" else exchange.first_line).wait(), 3)
                if departure == "cancel":
                    task.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await asyncio.wait_for(task, 3)
                else:
                    if departure in {"receive", "before_headers"}:
                        exchange.disconnect.set()
                    await asyncio.wait_for(task, 3)
                settle.assert_not_awaited()
                assert await store.read_month(MONTH) == 102_000
                if departure != "before_headers":
                    assert stream.closed
                assert not any(b"gateway_finished" in message.get("body", b"") for message in exchange.messages)
            finally:
                release.set()

    asyncio.run(run())
    assert json.loads(capsys.readouterr().err)["reason"] == "visitor_left"


def test_settlement_uses_the_reservations_utc_month(gateway_env):
    """Crossing midnight on January 1 while relaying a reply adjusts only December's charge."""

    async def run():
        clock = TestClock()

        async def respond(_: httpx.Request) -> httpx.Response:
            clock.advance(901)
            return httpx.Response(200, stream=Chunks(_STEP, FINISHED))

        async with live(gateway_env, clock=clock, upstream=Upstream(respond)) as rig:
            assert (await rig.request()).status_code == 200
            assert await rig.store.read_month(MONTH) == 22
            assert await rig.store.read_month("2027-01") == 0

    asyncio.run(run())


def test_overrun_settles_at_measured_cost_and_warns(gateway_env, capsys):
    """A completed run can cost more than its reservation, and both records keep the measured amount."""

    async def run():
        async def respond(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, stream=Chunks(_STEP.replace(b'"output_tokens":2', b'"output_tokens":20000'), FINISHED))

        async with live(gateway_env, upstream=Upstream(respond)) as rig:
            reply = await rig.request()
            end = json.loads(reply.content.splitlines()[-1])
            assert end["cost_usd"] == 0.200002 and end["cost_measured"] is True
            assert await rig.store.read_month(MONTH) == 200_002

    asyncio.run(run())
    warning, row = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    assert warning["event"] == "gateway_cost_over_reservation" and warning["severity"] == "WARNING"
    assert row["cost_usd"] == warning["cost_usd"] and warning["reservation_usd"] == 0.102


def test_failed_settlement_leaves_the_reservation_spent(gateway_env, monkeypatch, capsys):
    """A failed settle refunds nothing, and the log line holds only the error's type."""

    async def run():
        store = MemoryStore()
        monkeypatch.setattr(store, "settle", AsyncMock(side_effect=RuntimeError("private store message")))
        async with live(gateway_env, store=store) as rig:
            reply = await rig.request()
            end = json.loads(reply.content.splitlines()[-1])
            held = reservation_cost(rig.settings, False)
            assert end["cost_usd"] == dollars(held) and end["cost_measured"] is False
            assert end["allowance_left_usd"] == 0.898 and await store.read_month(MONTH) == held

    asyncio.run(run())
    printed = capsys.readouterr().err
    error, row = [json.loads(line) for line in printed.splitlines()]
    assert error["severity"] == "ERROR" and error["event"] == "gateway_settlement_failed"
    assert row["reason"] == "settlement_failed"
    assert error["error_type"] == "RuntimeError" and "private store message" not in printed


@pytest.mark.parametrize("enabled", [True, False])
def test_service_address_key_and_identity_token_are_used_without_logging_them(gateway_env, enabled, monkeypatch, capsys):
    """Send the API key to the configured address. Fetch an identity token, in a thread, only when it is on."""

    async def run():
        loop_thread = threading.get_ident()
        env = gateway_env if enabled else gateway_env | {
            "GATEWAY_IDENTITY_TOKEN": "off", "GATEWAY_LIVE_SERVICE_URL": "https://local-upstream.test/base/",
            "GATEWAY_LIVE_SERVICE_API_KEY": "a different API key",
        }
        url = env["GATEWAY_LIVE_SERVICE_URL"].rstrip("/")

        def fetch(request, audience):
            assert threading.get_ident() != loop_thread
            assert audience == url
            return "a-private-identity-token"

        token = Mock(side_effect=fetch)
        monkeypatch.setattr(id_token, "fetch_id_token", token)
        async with live(env, identity_token=env["GATEWAY_IDENTITY_TOKEN"]) as rig:
            assert (await rig.request()).status_code == 200
            (outbound,) = rig.upstream.requests
            assert str(outbound.url) == f"{url}/query/stream"
            assert outbound.headers["X-API-Key"] == env["GATEWAY_LIVE_SERVICE_API_KEY"]
            assert outbound.headers.get("Authorization") == ("Bearer a-private-identity-token" if enabled else None)
            assert token.call_count == int(enabled)
            log = capsys.readouterr().err
            assert "a-private-identity-token" not in log and env["GATEWAY_LIVE_SERVICE_API_KEY"] not in log

    asyncio.run(run())


def test_gateway_deadline_includes_waiting_to_settle_before_the_receipt(gateway_env, monkeypatch, capsys):
    """A settle that stalls past the run's deadline gives up, and the last line reports the whole reservation."""

    async def run():
        clock = TestClock()
        store = MemoryStore()
        settling = asyncio.Event()
        never = asyncio.Event()

        async def stall(reservation, cost):
            settling.set()
            await never.wait()

        monkeypatch.setattr(store, "settle", stall)
        async with live(gateway_env, store=store, clock=clock) as rig:
            task = asyncio.create_task(rig.request())
            try:
                await asyncio.wait_for(settling.wait(), 3)
                clock.advance(rig.settings.timeout_seconds)
                reply = await asyncio.wait_for(task, 3)
                last = json.loads(reply.content.splitlines()[-1])
                assert last["cost_measured"] is False and last["cost_usd"] == 0.102
                assert await store.read_month(MONTH) == 102_000
            finally:
                never.set()

    asyncio.run(run())
    fault, request = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    assert fault["event"] == "gateway_settlement_failed" and fault["error_type"] == "TimeoutError"
    assert request["reason"] == "timeout"
