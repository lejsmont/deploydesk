"""Run the commands you use to manage live mode: codes, the switch, spending and blocks.

Each command reads its inputs from the environment, which its make target sets. A command that
changes Firestore writes only with CONFIRM=1. Without it, the command prints what it would do.
"""

import asyncio
import os
import sys
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from functools import partial

from google.cloud.firestore_v1 import AsyncClient

from deploydesk_gateway.clock import Clock
from deploydesk_gateway.firestore import FirestoreStore
from deploydesk_gateway.settings import money, terminal_text, usd
from deploydesk_gateway.store import MAX_LABEL_CHARS, Block, Store, create_code, validate_label

# why: Without a limit, a lost connection leaves the terminal silent. Re-measure Firestore's
# slowest reply to a command run from your computer before changing it.
_STORE_TIMEOUT_SECONDS = 30


class _InputError(Exception):
    """Carry a fixed message for a missing or wrong input.

    The message never repeats the value given, which could be a code pasted by mistake.
    """


type _Action = Callable[[Store, Clock, bool], Awaitable[tuple[str, ...]]]


def _dollar_input(value: str, message: str) -> tuple[Decimal, int]:
    try:
        amount = Decimal(value)
        return amount, money(amount)
    except (ValueError, InvalidOperation, OverflowError):
        raise _InputError(message) from None


def _action(name: str, env: Mapping[str, str]) -> _Action:
    match name:
        case "code-create":
            value = env.get("ALLOWANCE", "")
            if not value.strip():
                raise _InputError("Set ALLOWANCE to the code's allowance in dollars, such as ALLOWANCE=1.00.")
            allowance, amount = _dollar_input(
                value, "ALLOWANCE must be a positive dollar amount with at most 6 decimal places, such as 1.00.",
            )
            label = env.get("LABEL", "")
            try:
                validate_label(label)
            except ValueError:
                raise _InputError(
                    f"Set LABEL to a short name for the code: 1 to {MAX_LABEL_CHARS} characters, with no control characters.",
                ) from None
            return partial(_code_create, allowance=allowance, amount=amount, label=label)
        case "code-revoke":
            code_id = env.get("ID", "")
            if not code_id.strip():
                raise _InputError("Set ID to a code id from make live-spend.")
            return partial(_code_revoke, code_id=code_id)
        case "switch":
            state = env.get("STATE")
            if state not in {"on", "off"}:
                raise _InputError("Set STATE to on or off.")
            return partial(_switch, on=state == "on")
        case "spend":
            _, ceiling = _dollar_input(
                env.get("GATEWAY_MONTHLY_CEILING_USD", ""),
                "Set GATEWAY_MONTHLY_CEILING_USD to the gateway's monthly ceiling as deployed, such as 8.00.",
            )
            return partial(_spend, ceiling=ceiling)
        case "blocks":
            return _blocks
        case "unblock":
            block_id = env.get("ID", "")
            all_blocks = env.get("ALL") == "1"
            if bool(block_id.strip()) == all_blocks:
                raise _InputError("Set ID to a block id from make live-blocks, or ALL=1 for every block.")
            return _unblock_all if all_blocks else partial(_unblock_one, block_id=block_id)
        case _:
            raise _InputError("Choose one live command from code-create, code-revoke, switch, spend, blocks or unblock.")


async def _code_create(
    store: Store, clock: Clock, confirmed: bool, *, allowance: Decimal, amount: int, label: str,
) -> tuple[str, ...]:
    if not confirmed:
        return (
            f"Would create a code. Allowance: {usd(amount)}. Label: {terminal_text(label)}.",
            "Nothing changed. Run again with CONFIRM=1 to create it.",
        )
    code, code_id = await create_code(store, allowance=allowance, label=label, now=clock.now())
    return (
        f"Code id: {code_id}.",
        "Code, shown only this once:",
        code,
        "The gateway keeps only the code's SHA-256 hash, so it can't show the code again. If it is lost, revoke it and create another.",
    )


async def _code_revoke(store: Store, _: Clock, confirmed: bool, *, code_id: str) -> tuple[str, ...]:
    code = next((code for code in await store.list_codes() if code.id == code_id), None)
    if code is None:
        raise _InputError("No code has that id. make live-spend lists the ids.")
    shown_id = terminal_text(code.id)
    if code.revoked:
        return (f"Code {shown_id} is already revoked. Nothing changed.",)
    if not confirmed:
        return (
            f"Would revoke code {shown_id}. Label: {terminal_text(code.label)}.",
            "Nothing changed. Run again with CONFIRM=1 to revoke it.",
        )
    await store.revoke_code(code.id)
    return (f"Revoked code {shown_id}. The gateway refuses it within GATEWAY_REFRESH_SECONDS.",)


async def _switch(store: Store, _: Clock, confirmed: bool, *, on: bool) -> tuple[str, ...]:
    current = await store.read_switch()
    state = "on" if on else "off"
    if current == on:
        return (f"Live mode: {state} already. Nothing changed.",)
    if not confirmed:
        return (
            f"Live mode: {'on' if current else 'off'}. Would switch it {state}.",
            "Nothing changed. Run again with CONFIRM=1 to switch it.",
        )
    await store.set_switch(on)
    return (f"Live mode: {state}. The gateway reads the change within GATEWAY_REFRESH_SECONDS.",)


async def _spend(store: Store, clock: Clock, _: bool, *, ceiling: int) -> tuple[str, ...]:
    month = clock.month()
    spent = await store.read_month(month)
    codes = sorted(await store.list_codes(), key=lambda code: code.created)
    return (
        f"Month (UTC): {month}.",
        f"Spent this month: {usd(spent)}, counting any run still going at its reservation.",
        f"Monthly ceiling: {usd(ceiling)}.",
        f"Left this month: {usd(max(0, ceiling - spent))}.",
        f"Codes: {len(codes)}.",
        *(
            f"Code id: {terminal_text(code.id)}. Label: {terminal_text(code.label)}. Allowance: {usd(code.allowance)}. "
            f"Spent: {usd(code.spent)}. Left: {usd(code.allowance_left)}. Revoked: {'yes' if code.revoked else 'no'}."
            for code in codes
        ),
    )


def _in_force(blocks: list[Block], now: datetime) -> list[Block]:
    return sorted((block for block in blocks if block.end > now), key=lambda block: block.end)


def _utc_minutes(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


async def _blocks(store: Store, clock: Clock, _: bool) -> tuple[str, ...]:
    blocks = _in_force(await store.list_blocks(), clock.now())
    return (
        f"Blocks in force: {len(blocks)}.",
        *(
            f"Block id: {terminal_text(block.id)}. Started: {_utc_minutes(block.start)}. "
            f"Ends: {_utc_minutes(block.end)}. Failed attempts: {block.count}."
            for block in blocks
        ),
    )


async def _unblock_one(store: Store, _: Clock, confirmed: bool, *, block_id: str) -> tuple[str, ...]:
    block = next((block for block in await store.list_blocks() if block.id == block_id), None)
    if block is None:
        raise _InputError("No block has that id. make live-blocks lists the blocks in force.")
    if not confirmed:
        return (
            f"Would lift block {terminal_text(block.id)}. Ends: {_utc_minutes(block.end)}.",
            "Nothing changed. Run again with CONFIRM=1 to lift it.",
        )
    await store.delete_block(block.id)
    return ("Blocks lifted: 1. The gateway lets the address through within GATEWAY_REFRESH_SECONDS.",)


async def _unblock_all(store: Store, clock: Clock, confirmed: bool) -> tuple[str, ...]:
    blocks = _in_force(await store.list_blocks(), clock.now())
    if not confirmed:
        return (
            f"Would lift every block and clear the failed-attempt counts. Blocks in force: {len(blocks)}.",
            "Nothing changed. Run again with CONFIRM=1 to lift them.",
        )
    for block in blocks:
        await store.delete_block(block.id)
    await store.clear_counts(clock.now())
    return (
        f"Blocks lifted: {len(blocks)}. Failed-attempt counts cleared. The gateway reads both within GATEWAY_REFRESH_SECONDS.",
    )


async def _execute(
    action: _Action, *, store: Store | None, clock: Clock, project: str, confirmed: bool,
) -> tuple[str, ...]:
    async with asyncio.timeout(_STORE_TIMEOUT_SECONDS):
        # why: The async Firestore client must be built on the loop that runs the command.
        active = FirestoreStore(AsyncClient(project=project)) if store is None else store
        return await action(active, clock, confirmed)


def main(
    argv: Sequence[str] | None = None, *, env: Mapping[str, str] | None = None,
    store: Store | None = None, clock: Clock | None = None,
) -> int:
    """Run the command that argv names, reading its inputs from env.

    Args:
        argv: One command: code-create, code-revoke, switch, spend, blocks or unblock. None reads
            sys.argv.
        env: The inputs, such as ALLOWANCE, ID or CONFIRM. None reads os.environ.
        store: A store to use in place of Firestore, for tests.
        clock: A clock to use in place of the real one, for tests.

    Returns:
        0 when the command did its work, printed a dry run, or found nothing to change. 1 when it
        refused an input, or Firestore failed or passed the time limit.
    """

    args = sys.argv[1:] if argv is None else argv
    values = os.environ if env is None else env
    project = values.get("PROJECT", "")
    try:
        action = _action(args[0] if len(args) == 1 else "", values)
        if store is None and not project.strip():
            raise _InputError("Set PROJECT to the Google Cloud project that holds the gateway's Firestore database.")
        lines = asyncio.run(_execute(
            action, store=store, clock=clock if clock is not None else Clock(), project=project,
            confirmed=values.get("CONFIRM") == "1",
        ))
    except _InputError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except TimeoutError:
        print(
            f"Firestore didn't reply within {_STORE_TIMEOUT_SECONDS} seconds. Check your connection.\n"
            "If you confirmed a change, check whether it was saved before trying again: "
            "make live-spend lists the codes, make live-blocks the blocks, and make live-switch without CONFIRM=1 the switch.",
            file=sys.stderr,
        )
        return 1
    except Exception as exc:
        print(
            f"Could not reach Firestore: {type(exc).__name__}. Check that gcloud auth application-default login "
            f"has run for project {terminal_text(project)}.",
            file=sys.stderr,
        )
        return 1
    print(*lines, sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
