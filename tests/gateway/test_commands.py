"""Test the live-mode commands against the store in memory, with no Firestore and no credentials."""

import asyncio
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from deploydesk_gateway import commands
from deploydesk_gateway.settings import usd
from deploydesk_gateway.store import Block, MemoryStore, code_hash, create_code
from tests.gateway.support import ADDRESS, MONTH, OTHER_ADDRESS, TestClock, live

ROOT = Path(__file__).resolve().parents[2]
PROJECT = "test-gateway-project"


def _invoke(name, store, clock=None, **values):
    return commands.main([name], store=store, clock=clock or TestClock(), env={"PROJECT": PROJECT, **values})


async def _snapshot(store, month=MONTH):
    return (
        await store.list_codes(), await store.read_month(month), await store.read_switch(),
        await store.list_blocks(datetime.min.replace(tzinfo=UTC)), await store.read_counts_cleared(),
    )


def test_create_code_dry_run_and_confirmation(capsys):
    """A dry run shows the allowance and label, and saves nothing.

    CONFIRM=1 prints the code once, and saves only its hash.
    """

    store = MemoryStore()
    clock = TestClock()
    before = asyncio.run(_snapshot(store))
    assert _invoke("code-create", store, clock, ALLOWANCE="1.23", LABEL="A test visitor", CONFIRM="true") == 0
    assert capsys.readouterr() == (
        "Would create a code. Allowance: $1.23. Label: A test visitor.\n"
        "Nothing changed. Run again with CONFIRM=1 to create it.\n", "",
    )
    assert asyncio.run(_snapshot(store)) == before
    assert _invoke("code-create", store, clock, ALLOWANCE="1.23", LABEL="A test visitor", CONFIRM="1") == 0
    output, errors = capsys.readouterr()
    stored, = asyncio.run(store.list_codes())
    code = output.splitlines()[2]
    assert output == (
        f"Code id: {stored.id}.\nCode, shown only this once:\n{code}\n"
        "The gateway keeps only the code's SHA-256 hash, so it can't show the code again. If it is lost, revoke it and create another.\n"
    )
    assert not errors and output.count(code) == 1 and stored.hash not in output
    assert code_hash(code) == stored.hash and stored.label == "A test visitor" and stored.allowance == 1_230_000
    assert stored.spent == 0 and not stored.revoked and stored.created == clock.now()


@pytest.mark.parametrize(("values", "message"), [
    ({"LABEL": "Visitor"}, "Set ALLOWANCE to the code's allowance in dollars, such as ALLOWANCE=1.00."),
    *[
        ({"ALLOWANCE": value, "LABEL": "Visitor"},
         "ALLOWANCE must be a positive dollar amount with at most 6 decimal places, such as 1.00.")
        for value in ("0", "-1", "abc", "1.0000001", "NaN")
    ],
    *[
        (values, "Set LABEL to a short name for the code: 1 to 60 characters, with no control characters.")
        for values in ({"ALLOWANCE": "1"}, *({"ALLOWANCE": "1", "LABEL": label} for label in (
            "   ", "x" * 61, "red\x1b[31m", "two\nlines", "private\u200djoiner",
        )))
    ],
])
def test_invalid_code_create_inputs_write_nothing(values, message, capsys):
    """A wrong allowance or label is refused before anything is saved, even with CONFIRM=1."""

    store = MemoryStore()
    before = asyncio.run(_snapshot(store))
    assert _invoke("code-create", store, CONFIRM="1", **values) == 1
    assert capsys.readouterr() == ("", message + "\n")
    assert asyncio.run(_snapshot(store)) == before


def test_revoke_code_dry_run_confirmation_and_already_revoked(capsys):
    """A dry run shows the code's id and label. CONFIRM=1 revokes it, and running again changes nothing.

    An unknown id is refused, and the message doesn't repeat it.
    """

    store = MemoryStore()
    clock = TestClock()
    code, code_id = asyncio.run(create_code(store, allowance=Decimal("1.00"), label="Visitor", now=clock.now()))
    before = asyncio.run(_snapshot(store))
    assert _invoke("code-revoke", store, ID=code_id) == 0
    assert capsys.readouterr() == (
        f"Would revoke code {code_id}. Label: Visitor.\nNothing changed. Run again with CONFIRM=1 to revoke it.\n", "",
    )
    assert asyncio.run(_snapshot(store)) == before
    assert _invoke("code-revoke", store, ID=code_id, CONFIRM="1") == 0
    assert capsys.readouterr() == (f"Revoked code {code_id}. The gateway refuses it within GATEWAY_REFRESH_SECONDS.\n", "")
    after = asyncio.run(_snapshot(store))
    assert after[0][0].revoked and after != before
    for confirmation in ("", "1"):
        assert _invoke("code-revoke", store, ID=code_id, CONFIRM=confirmation) == 0
        assert capsys.readouterr() == (f"Code {code_id} is already revoked. Nothing changed.\n", "")
        assert asyncio.run(_snapshot(store)) == after
    assert _invoke("code-revoke", store, ID=code, CONFIRM="1") == 1
    assert capsys.readouterr() == ("", "No code has that id. make live-spend lists the ids.\n")
    assert _invoke("code-revoke", store) == 1
    assert capsys.readouterr() == ("", "Set ID to a code id from make live-spend.\n")
    assert asyncio.run(_snapshot(store)) == after


@pytest.mark.parametrize(("previous", "state"), [(False, "on"), (True, "off")])
def test_switch_dry_run_confirmation_and_already_set(previous, state, capsys):
    """A dry run shows the switch. CONFIRM=1 changes it, and running again reports it already set.

    STATE must be exactly on or off.
    """

    store = MemoryStore()
    asyncio.run(store.set_switch(previous))
    before = asyncio.run(_snapshot(store))
    assert _invoke("switch", store, STATE=state, CONFIRM="0") == 0
    assert capsys.readouterr() == (
        f"Live mode: {'on' if previous else 'off'}. Would switch it {state}.\n"
        "Nothing changed. Run again with CONFIRM=1 to switch it.\n", "",
    )
    assert asyncio.run(_snapshot(store)) == before
    assert _invoke("switch", store, STATE=state, CONFIRM="1") == 0
    assert capsys.readouterr() == (f"Live mode: {state}. The gateway reads the change within GATEWAY_REFRESH_SECONDS.\n", "")
    after = asyncio.run(_snapshot(store))
    assert after[2] is not previous and after != before
    for confirmation in ("", "1"):
        assert _invoke("switch", store, STATE=state, CONFIRM=confirmation) == 0
        assert capsys.readouterr() == (f"Live mode: {state} already. Nothing changed.\n", "")
        assert asyncio.run(_snapshot(store)) == after
    for invalid in ("", "ON", "off "):
        assert _invoke("switch", store, STATE=invalid, CONFIRM="1") == 1
        assert capsys.readouterr() == ("", "Set STATE to on or off.\n")
        assert asyncio.run(_snapshot(store)) == after


def test_spend_prints_no_code(gateway_env, capsys):
    """make live-spend prints the UTC month, the ceiling, and each code's id, label and amounts.

    It never prints a code or a hash. A revoked code is listed too.
    """

    store = MemoryStore()
    clock = TestClock()
    codes = []
    for label, amount in (("Older visitor", "1.00"), ("Newer visitor", "0.80")):
        clock.utc += timedelta(seconds=1)
        assert _invoke("code-create", store, clock, CONFIRM="1", ALLOWANCE=amount, LABEL=label) == 0
        codes.append(capsys.readouterr().out.splitlines()[2])
    old, new = asyncio.run(store.list_codes())
    reservation = asyncio.run(store.reserve(old.id, MONTH, 102_000, 8_000_000))
    asyncio.run(store.settle(reservation, 12_345))
    asyncio.run(store.reserve(new.id, MONTH, 102_000, 8_000_000))
    asyncio.run(store.revoke_code(old.id))
    before = asyncio.run(_snapshot(store))
    # why: This local time is already January, while the spending still belongs to December in UTC.
    clock.utc = datetime(2027, 1, 1, 0, 30, tzinfo=timezone(timedelta(hours=1)))
    expected = (
        "Month (UTC): 2026-12.\nSpent this month: $0.114345, counting any run still going at its reservation.\n"
        "Monthly ceiling: $8.00.\nLeft this month: $7.885655.\nCodes: 2.\n"
        f"Code id: {old.id}. Label: Older visitor. Allowance: $1.00. Spent: $0.012345. Left: $0.987655. Revoked: yes.\n"
        f"Code id: {new.id}. Label: Newer visitor. Allowance: $0.80. Spent: $0.102. Left: $0.698. Revoked: no.\n"
    )
    for confirmation in ("", "1"):
        assert _invoke("spend", store, clock, CONFIRM=confirmation,
                       GATEWAY_MONTHLY_CEILING_USD=gateway_env["GATEWAY_MONTHLY_CEILING_USD"]) == 0
        output, error = capsys.readouterr()
        assert (output, error) == (expected, "")
        assert all(secret not in output for secret in (*codes, old.hash, new.hash))
        assert asyncio.run(_snapshot(store)) == before
    for invalid in ("", "0", "0.0000001", "NaN"):
        assert _invoke("spend", store, clock, GATEWAY_MONTHLY_CEILING_USD=invalid) == 1
        assert capsys.readouterr() == (
            "", "Set GATEWAY_MONTHLY_CEILING_USD to the gateway's monthly ceiling as deployed, such as 8.00.\n",
        )


def test_spend_clamps_left_at_zero_and_shows_empty_month(capsys):
    """A month with no spending shows $0.00. Spending past the ceiling shows $0.00 left, not less."""

    store = MemoryStore()
    clock = TestClock()
    assert _invoke("spend", store, clock, GATEWAY_MONTHLY_CEILING_USD="0.000001") == 0
    assert capsys.readouterr().out == (
        "Month (UTC): 2026-12.\nSpent this month: $0.00, counting any run still going at its reservation.\n"
        "Monthly ceiling: $0.000001.\nLeft this month: $0.000001.\nCodes: 0.\n"
    )
    _, code_id = asyncio.run(create_code(store, allowance=Decimal("0.10"), label="Visitor", now=clock.now()))
    reserved = asyncio.run(store.reserve(code_id, MONTH, 100_000, 100_000))
    asyncio.run(store.settle(reserved, 150_000))
    assert _invoke("spend", store, clock, GATEWAY_MONTHLY_CEILING_USD="0.10") == 0
    assert "Left this month: $0.00." in capsys.readouterr().out
    assert usd(-12_345) == "-$0.012345"


def test_blocks_and_unblock_plans_use_live_records_in_order(capsys):
    """make live-blocks lists the blocks in force, by end time. Dry runs of make live-unblock change nothing.

    CONFIRM=1 lifts one block, or every block in force and clears the counts.
    """

    store = MemoryStore()
    clock = TestClock()
    start = clock.now() - timedelta(minutes=3)
    early = Block("early", start, clock.now() + timedelta(minutes=2), 5)
    late = Block("late", start, clock.now() + timedelta(minutes=12), 6)
    ended = Block("ended", start, clock.now(), 7)
    for block in (late, ended, early):
        asyncio.run(store.save_block(block))
    before = asyncio.run(_snapshot(store))
    expected = (
        "Blocks in force: 2.\n"
        "Block id: early. Started: 2026-12-31 23:42 UTC. Ends: 2026-12-31 23:47 UTC. Failed attempts: 5.\n"
        "Block id: late. Started: 2026-12-31 23:42 UTC. Ends: 2026-12-31 23:57 UTC. Failed attempts: 6.\n"
    )
    for confirmation in ("", "1"):
        assert _invoke("blocks", store, clock, CONFIRM=confirmation) == 0
        assert capsys.readouterr() == (expected, "")
        assert asyncio.run(_snapshot(store)) == before
    assert _invoke("unblock", store, clock, ID=early.id) == 0
    assert capsys.readouterr() == (
        "Would lift block early. Ends: 2026-12-31 23:47 UTC.\nNothing changed. Run again with CONFIRM=1 to lift it.\n", "",
    )
    assert asyncio.run(_snapshot(store)) == before
    assert _invoke("unblock", store, clock, ALL="1") == 0
    assert capsys.readouterr() == (
        "Would lift every block and clear the failed-attempt counts. Blocks in force: 2.\n"
        "Nothing changed. Run again with CONFIRM=1 to lift them.\n", "",
    )
    assert asyncio.run(_snapshot(store)) == before
    assert _invoke("unblock", store, clock, ID=early.id, CONFIRM="1") == 0
    assert capsys.readouterr() == (
        "Blocks lifted: 1. The gateway lets the address through within GATEWAY_REFRESH_SECONDS.\n", "",
    )
    assert asyncio.run(store.list_blocks(datetime.min.replace(tzinfo=UTC))) == [late, ended] and asyncio.run(store.read_counts_cleared()) is None
    assert _invoke("unblock", store, clock, ALL="1", CONFIRM="1") == 0
    assert capsys.readouterr() == (
        "Blocks lifted: 1. Failed-attempt counts cleared. The gateway reads both within GATEWAY_REFRESH_SECONDS.\n", "",
    )
    assert asyncio.run(store.list_blocks(datetime.min.replace(tzinfo=UTC))) == [ended] and asyncio.run(store.read_counts_cleared()) == clock.now()


@pytest.mark.parametrize(("values", "message"), [
    ({}, "Set ID to a block id from make live-blocks, or ALL=1 for every block."),
    ({"ALL": "1", "ID": "stored"}, "Set ID to a block id from make live-blocks, or ALL=1 for every block."),
    ({"ALL": "0"}, "Set ID to a block id from make live-blocks, or ALL=1 for every block."),
    ({"ID": "not-to-print"}, "No block has that id. make live-blocks lists the blocks in force."),
])
def test_bad_unblock_input_cannot_change_blocks(values, message, capsys):
    """Neither or both of ID and ALL=1, or an unknown id, is refused. Nothing changes, and no id is printed."""

    store = MemoryStore()
    clock = TestClock()
    asyncio.run(store.save_block(Block("stored", clock.now(), clock.now() + timedelta(minutes=5), 5)))
    before = asyncio.run(_snapshot(store))
    assert _invoke("unblock", store, clock, CONFIRM="1", **values) == 1
    assert capsys.readouterr() == ("", message + "\n")
    assert asyncio.run(_snapshot(store)) == before


def test_revoked_code_refused_within_reading_interval(gateway_env, capsys):
    """Just after the revoke, the gateway still accepts the code from its copy.

    Once GATEWAY_REFRESH_SECONDS pass, it refuses the code.
    """

    async def run():
        async with live(gateway_env) as rig:
            assert (await rig.request("code")).status_code == 200
            capsys.readouterr()
            assert await asyncio.to_thread(_invoke, "code-revoke", rig.store, rig.clock, ID=rig.code_id, CONFIRM="1") == 0
            assert capsys.readouterr() == (
                f"Revoked code {rig.code_id}. The gateway refuses it within GATEWAY_REFRESH_SECONDS.\n", "",
            )
            assert (await rig.request("code")).status_code == 200
            rig.clock.advance(rig.settings.refresh_seconds)
            result = await rig.request("code")
            assert (result.status_code, result.json()) == (403, {"reason": "code_not_accepted"})

    asyncio.run(run())


def test_switch_reaches_status_within_reading_interval(gateway_env):
    """After make live-switch STATE=off, the status route reports live mode off once GATEWAY_REFRESH_SECONDS pass."""

    async def run():
        async with live(gateway_env) as rig:
            assert (await rig.request("status")).json() == {"live": True}
            assert await asyncio.to_thread(_invoke, "switch", rig.store, rig.clock, STATE="off", CONFIRM="1") == 0
            assert (await rig.request("status")).json() == {"live": True}
            rig.clock.advance(rig.settings.refresh_seconds)
            assert (await rig.request("status")).json() == {"live": False}

    asyncio.run(run())


def test_unblock_id_lets_address_through_within_reading_interval(gateway_env, capsys):
    """make live-blocks shows a block by its id, not its address.

    Lifting it lets the address through once GATEWAY_REFRESH_SECONDS pass.
    """

    async def run():
        async with live(gateway_env) as rig:
            for _ in range(rig.settings.failed_attempts_per_address):
                assert (await rig.request("code", json={"code": "wrong"})).status_code == 403
            (block,) = await rig.store.list_blocks(rig.clock.now())
            await rig.store.save_block(Block("ended", rig.clock.now(), rig.clock.now(), 5))
            capsys.readouterr()
            assert await asyncio.to_thread(_invoke, "blocks", rig.store, rig.clock) == 0
            shown, errors = capsys.readouterr()
            assert f"Block id: {block.id}." in shown and "Blocks in force: 1." in shown
            assert ADDRESS not in shown and "Block id: ended" not in shown and not errors
            assert await asyncio.to_thread(_invoke, "unblock", rig.store, rig.clock, ID=block.id, CONFIRM="1") == 0
            assert (await rig.request("code")).json() == {"reason": "too_many_attempts"}
            rig.clock.advance(rig.settings.refresh_seconds)
            assert (await rig.request("code")).status_code == 200

    asyncio.run(run())


def test_unblock_all_lifts_blocks_and_clears_counts(gateway_env, capsys):
    """ALL=1 lifts every block, and clears each address's count once GATEWAY_REFRESH_SECONDS pass.

    The warning's count across all addresses stays.
    """

    async def run():
        limit = int(gateway_env["GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS"])
        env = gateway_env | {"GATEWAY_WARNING_FAILED_ATTEMPTS": str(3 * limit)}
        third = "192.0.2.12"
        async with live(env) as rig:
            async def fail(address):
                reply = await rig.request("code", headers={"x-visitor-address": address}, json={"code": "wrong"})
                assert reply.status_code == 403

            for address in (ADDRESS, OTHER_ADDRESS):
                for _ in range(limit):
                    await fail(address)
            for _ in range(limit - 1):
                await fail(third)
            assert "gateway_failed_attempts_warning" not in capsys.readouterr().err
            assert await asyncio.to_thread(_invoke, "unblock", rig.store, rig.clock, ALL="1", CONFIRM="1") == 0
            assert capsys.readouterr() == (
                "Blocks lifted: 2. Failed-attempt counts cleared. The gateway reads both within GATEWAY_REFRESH_SECONDS.\n", "",
            )
            for address in (ADDRESS, OTHER_ADDRESS):
                before = await rig.request("code", headers={"x-visitor-address": address})
                assert before.json() == {"reason": "too_many_attempts"}
            rig.clock.advance(rig.settings.refresh_seconds)
            for address in (ADDRESS, OTHER_ADDRESS):
                assert (await rig.request("code", headers={"x-visitor-address": address})).status_code == 200
            await fail(third)
            events = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
            (warning,) = [row for row in events if row["event"] == "gateway_failed_attempts_warning"]
            assert warning["count"] == 3 * limit
            for _ in range(limit - 1):
                assert (await rig.request("code", headers={"x-visitor-address": third})).status_code == 200
                await fail(third)
            assert (await rig.request("code", headers={"x-visitor-address": third})).json() == {"reason": "too_many_attempts"}

    asyncio.run(run())


@pytest.mark.parametrize(("name", "method", "values"), [
    ("code-create", "add_code", {"ALLOWANCE": "1", "LABEL": "Visitor"}),
    ("code-revoke", "list_codes", {"ID": "{code}"}),
    ("code-revoke", "revoke_code", {"ID": "{code}"}),
    ("switch", "read_switch", {"STATE": "on"}),
    ("switch", "set_switch", {"STATE": "on"}),
    ("spend", "read_month", {"GATEWAY_MONTHLY_CEILING_USD": "8"}),
    ("spend", "list_codes", {"GATEWAY_MONTHLY_CEILING_USD": "8"}),
    ("blocks", "list_blocks", {}),
    ("unblock", "list_blocks", {"ID": "block"}),
    ("unblock", "delete_block", {"ID": "block"}),
    ("unblock", "clear_counts", {"ALL": "1"}),
])
def test_store_failure_prints_only_its_type(name, method, values, monkeypatch, capsys):
    """A failing store call prints only the error's type, and none of the command's other lines."""

    store = MemoryStore()
    clock = TestClock()
    code, code_id = asyncio.run(create_code(store, allowance=Decimal("1"), label="Visitor", now=clock.now()))
    asyncio.run(store.save_block(Block("block", clock.now(), clock.now() + timedelta(hours=1), 5)))
    monkeypatch.setattr(store, method, AsyncMock(side_effect=RuntimeError(code)))
    assert _invoke(name, store, clock, CONFIRM="1", **{k: v.format(code=code_id) for k, v in values.items()}) == 1
    assert capsys.readouterr() == (
        "", f"Could not reach Firestore: RuntimeError. Check that gcloud auth application-default login has run for project {PROJECT}.\n",
    )


@pytest.mark.parametrize(("name", "method"), [("blocks", "list_blocks"), ("code-revoke", "revoke_code")])
def test_store_that_never_replies_stops_at_the_time_limit(name, method, monkeypatch, capsys):
    """A store call that never returns stops at the time limit, with lines that say how to check.

    A revoke that stopped this way leaves the code active.
    """

    store = MemoryStore()
    clock = TestClock()
    values = {}
    if name == "code-revoke":
        _, code_id = asyncio.run(create_code(store, allowance=Decimal("1"), label="Visitor", now=clock.now()))
        values = {"ID": code_id, "CONFIRM": "1"}

    async def never_reply(*_):
        await asyncio.Event().wait()

    stalled = AsyncMock(side_effect=never_reply)
    monkeypatch.setattr(store, method, stalled)
    monkeypatch.setattr(commands, "_STORE_TIMEOUT_SECONDS", 0.01)

    assert _invoke(name, store, clock, **values) == 1
    assert capsys.readouterr() == (
        "",
        "Firestore didn't reply within 0.01 seconds. Check your connection.\n"
        "If you confirmed a change, check whether it was saved before trying again: "
        "make live-spend lists the codes, make live-blocks the blocks, and make live-switch without CONFIRM=1 the switch.\n",
    )
    stalled.assert_awaited_once()
    if name == "code-revoke":
        (saved,) = asyncio.run(store.list_codes())
        assert not saved.revoked


def test_command_requires_project_and_uses_it_to_build_store(monkeypatch, capsys):
    """A blank PROJECT stops before any Firestore client is built. A set PROJECT is the client's project."""

    factory = Mock(side_effect=RuntimeError("private credential error"))
    monkeypatch.setattr(commands, "AsyncClient", factory)
    assert commands.main(["blocks"], env={"PROJECT": " "}) == 1
    assert capsys.readouterr() == (
        "", "Set PROJECT to the Google Cloud project that holds the gateway's Firestore database.\n",
    )
    factory.assert_not_called()
    assert commands.main(["blocks"], env={"PROJECT": PROJECT}) == 1
    factory.assert_called_once_with(project=PROJECT)
    assert capsys.readouterr() == (
        "", f"Could not reach Firestore: RuntimeError. Check that gcloud auth application-default login has run for project {PROJECT}.\n",
    )


@pytest.mark.parametrize("argv", [[], ["unknown"], ["blocks", "switch"]])
def test_command_requires_one_known_subcommand(argv, capsys):
    """A missing, unknown or extra command name gets the list of commands, without repeating what was typed."""

    assert commands.main(argv, env={}, store=MemoryStore()) == 1
    assert capsys.readouterr() == (
        "", "Choose one live command from code-create, code-revoke, switch, spend, blocks or unblock.\n",
    )


@pytest.mark.parametrize(("target", "entry"), [
    ("live-code-create", "commands code-create"), ("live-code-revoke", "commands code-revoke"),
    ("live-switch", "commands switch"), ("live-spend", "commands spend"),
    ("live-blocks", "commands blocks"), ("live-unblock", "commands unblock"), ("live-ask", "ask"),
])
def test_make_live_recipes_keep_user_inputs_out_of_the_shell(target, entry):
    """Each make target runs the right module, and a typed `$(...)` stays out of the recipe's shell command."""

    result = subprocess.run(
        ["make", "--no-print-directory", "-n", target, "LABEL=$(touch /tmp/x)", "QUESTION=$(touch /tmp/x)"],
        cwd=ROOT, capture_output=True, text=True, timeout=5, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[0].startswith("PYTHONPATH=src ")
    assert result.stdout.strip().endswith(f"-m deploydesk_gateway.{entry}")
    assert "/tmp/x" not in result.stdout


@pytest.mark.parametrize(("target", "variable"), [
    ("live-code-create", "LABEL"), ("live-ask", "QUESTION"),
    ("live-blocks", "CONFIRM"), ("live-blocks", "PROJECT"),
])
def test_make_live_exports_literal_text_to_the_program(tmp_path, target, variable):
    """Each make target hands the program the exact text typed, `$(...)` included, and runs none of it.

    A stand-in program prints its environment, so nothing reaches the gateway or Firestore.
    """

    marker = tmp_path / "unexpected"
    body = f"A literal $(touch /tmp/x) and $(shell touch {marker})"
    stub = tmp_path / "show_env.py"
    stub.write_text(f"import json, os\nprint(json.dumps([os.environ[{variable!r}], os.environ['PROJECT']]))\n")
    env = {k: v for k, v in os.environ.items() if k != "PROJECT"}
    result = subprocess.run(
        ["make", "--no-print-directory", target, f"{variable}={body}", f"PYTHON={sys.executable} {stub}"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=5, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [body, body if variable == "PROJECT" else "deploydesk"]
    assert not marker.exists()
