"""Ask the gateway one question, as the site's page does, and print each event as it arrives.

`make live-ask` runs it. Without CONFIRM=1, it prints what it would send, and reads no code.
"""

import asyncio
import getpass
import json
import os
import re
import sys
import warnings
from collections.abc import AsyncIterator, Mapping, Sequence
from pathlib import Path
from typing import TextIO

import httpx

from deploydesk_gateway.clock import Clock
from deploydesk_gateway.cost import parse_json
from deploydesk_gateway.settings import MILLIONTHS_PER_DOLLAR, http_url, terminal_text, usd

# why: The 10 predefined live questions all come from the frozen 53 eval questions.
_QUESTIONS = Path(__file__).resolve().parents[2] / "evals/datasets/golden_53.jsonl"
# why: Connecting reaches Cloudflare or your own computer, which answer within seconds. Reading
# waits longer than the gateway's suggested GATEWAY_TIMEOUT_SECONDS, 180, so its last line can
# arrive. Re-measure both if that setting or the route changes.
_TIMEOUT = httpx.Timeout(10.0, read=200.0)


class _InputError(Exception):
    """Carry a fixed message that says how to fix a missing or wrong input."""


def _text(value: object, code: str, *, multiline: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError
    # why: A faulty reply could repeat the request, code included, and this command never prints
    # a code.
    return terminal_text(value.replace(code, "[redacted]") if code else value, multiline=multiline)


def _yes_no(value: object) -> str:
    if not isinstance(value, bool):
        raise ValueError
    return "yes" if value else "no"


def _stream_usd(value: object) -> str:
    if not isinstance(value, int | float) or isinstance(value, bool):
        raise ValueError
    return usd(round(value * MILLIONTHS_PER_DOLLAR))


def _event_lines(name: str, event: dict[str, object], code: str) -> tuple[str, ...]:
    match name:
        case "step_started" | "step_finished":
            step_pass = event["pass"]
            if type(step_pass) is not int:
                raise ValueError
            label = "Started" if name == "step_started" else "Finished"
            return (f"{label}: {_text(event['step'], code)}, pass {step_pass}.",)
        case "arrow_taken":
            return (f"Arrow: {_text(event['arrow'], code)}.",)
        case "run_finished":
            answer = event["answer"]
            if not isinstance(answer, dict) or not isinstance(citations := answer.get("citations"), list):
                raise ValueError
            return (
                f"Answer: {_text(answer['text'], code, multiline=True)}",
                f"Handoff: {_yes_no(answer['needs_escalation'])}.",
                f"Citations: {len(citations)}.",
            )
        case "run_failed":
            return (f"Run failed: {_text(event['reason'], code)}.",)
        case "gateway_finished":
            return (
                f"Cost: {_stream_usd(event['cost_usd'])}. Cost measured: {_yes_no(event['cost_measured'])}. "
                f"Allowance left: {_stream_usd(event['allowance_left_usd'])}. Prices date: {_text(event['prices_date'], code)}.",
            )
        case _:
            return (f"Event: {_text(name, code)}.",)


async def _stream_lines(response: httpx.Response) -> AsyncIterator[bytes]:
    # why: Each event ends with a newline byte. HTTPX's line reader also splits at Unicode line
    # separators, which can appear inside an event's JSON text.
    pending = bytearray()
    async for chunk in response.aiter_bytes():
        *lines, tail = chunk.split(b"\n")
        for line in lines:
            pending.extend(line)
            yield bytes(pending)
            pending.clear()
        pending.extend(tail)
    if pending:
        yield bytes(pending)


async def _print_refusal(response: httpx.Response, code: str, out: TextIO) -> None:
    try:
        reply = parse_json(await response.aread())
    except (ValueError, RecursionError):
        reply = None
    if isinstance(reply, dict) and isinstance(reason := reply.get("reason"), str):
        print(f"Refused: {_text(reason, code)}. Status: {response.status_code}.", file=out, flush=True)
    else:
        print(f"Refused. Status: {response.status_code}.", file=out, flush=True)


async def ask(
    question: str, review: bool, code: str, url: str, *,
    transport: httpx.AsyncBaseTransport | None = None, out: TextIO = sys.stdout,
) -> int:
    """Send one question to `url` + "run", and print a line for each event as it arrives.

    The code goes only in the request's JSON body. The caller has already checked `url`, which ends
    in `/live/`. Print the times to the first line and the last line, in seconds. If the gateway's
    last line never arrives, measure the stream's end instead.

    Returns:
        0 when the gateway's last line arrives. 1 when the gateway refuses the run, can't be
        reached, or ends the stream without its last line.
    """

    endpoint = url + "run"
    clock = Clock()
    first_event: float | None = None
    finished = False
    try:
        async with httpx.AsyncClient(transport=transport, timeout=_TIMEOUT, trust_env=False) as client:
            started = clock.elapsed()
            async with client.stream(
                "POST", endpoint, json={"code": code, "question": question, "answer_review": review},
            ) as response:
                if response.status_code != 200:
                    await _print_refusal(response, code, out)
                    return 1
                async for raw in _stream_lines(response):
                    received = clock.elapsed() - started
                    if first_event is None:
                        first_event = received
                    try:
                        event = parse_json(raw)
                        if not isinstance(event, dict) or not isinstance(name := event.get("event"), str):
                            raise ValueError
                        lines = _event_lines(name, event, code)
                    except (KeyError, ValueError, RecursionError, OverflowError):
                        print("Unreadable line from the gateway.", file=out, flush=True)
                        continue
                    for line in lines:
                        print(line, file=out, flush=True)
                    if name == "gateway_finished":
                        finished = True
                        # why: The run is complete even if the connection breaks after this line.
                        total = received
                        break
                else:
                    total = clock.elapsed() - started
    except (httpx.RequestError, httpx.InvalidURL, OSError, UnicodeError) as exc:
        print(f"Could not reach {_text(endpoint, code)}: {type(exc).__name__}.", file=out, flush=True)
        return 1
    if not finished:
        print("The stream ended before the gateway's last line.", file=out, flush=True)
    if first_event is not None:
        print(f"Seconds to the first event: {first_event:.1f}.", file=out, flush=True)
    print(f"Seconds to the stream's end: {total:.1f}.", file=out, flush=True)
    return int(not finished)


def _question(value: str) -> tuple[str | None, str]:
    if not value.strip():
        raise _InputError("Set QUESTION to a question id from the frozen 53 eval questions, or to a question's text.")
    try:
        with _QUESTIONS.open(encoding="utf-8") as source:
            for line in source:
                saved = json.loads(line)
                if saved["id"] == value:
                    question = saved["question"]
                    if not isinstance(question, str):
                        raise ValueError
                    return value, question
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise _InputError("Could not read the frozen 53 eval questions from evals/datasets/golden_53.jsonl.") from exc
    if re.fullmatch(r"[a-z0-9_]+", value):
        raise _InputError(
            f"No question in evals/datasets/golden_53.jsonl has the id {value}. A question of your own needs more than one word.",
        )
    return None, value


def _live_url(value: str) -> str:
    try:
        url = http_url(value)
        if url.path.endswith("/live/") and (url.scheme == "https" or url.hostname in {"127.0.0.1", "::1", "localhost"}):
            return value
    except ValueError:
        pass
    raise _InputError("Set LIVE_URL to https://deploydesk.dev/live/ or the local stack's address, ending in /live/.")


def _access_code(env: Mapping[str, str]) -> str:
    code = env.get("LIVE_CODE", "")
    if not code.strip():
        try:
            # why: Without a terminal, getpass reads the code with echo on, so it would show on
            # screen. Stop instead.
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                code = getpass.getpass("Access code: ")
        except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
            code = ""
    if not code.strip():
        raise _InputError("No access code given. Set LIVE_CODE, or type the code when asked.")
    return code


def main(
    argv: Sequence[str] | None = None, *, env: Mapping[str, str] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> int:
    """Ask one question, reading QUESTION, REVIEW, LIVE_URL, CONFIRM and LIVE_CODE from env.

    The code is read only after CONFIRM=1: from LIVE_CODE, or typed at a prompt that doesn't show
    it.

    Returns:
        0 for a dry run, or when the gateway's last line arrives. 1 for a wrong input or a failed
        run.
    """

    args = sys.argv[1:] if argv is None else argv
    values = os.environ if env is None else env
    try:
        if args:
            raise _InputError("Set live-ask inputs in the shell or through make live-ask.")
        question_id, question = _question(values.get("QUESTION", ""))
        review = values.get("REVIEW")
        if review not in {"on", "off"}:
            raise _InputError("Set REVIEW to on or off.")
        url = _live_url(values.get("LIVE_URL", ""))
        if values.get("CONFIRM") != "1":
            print(f"Would ask through: {url}run")
            if question_id is not None:
                print(f"Question id: {terminal_text(question_id)}.")
            print(f"Question: {terminal_text(question)}")
            print(f"Answer review: {review}.")
            print("Nothing sent. Run again with CONFIRM=1 to ask. The run is paid for from the code's allowance.")
            return 0
        code = _access_code(values)
    except _InputError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return asyncio.run(ask(question, review == "on", code, url, transport=transport, out=sys.stdout))


if __name__ == "__main__":
    raise SystemExit(main())
