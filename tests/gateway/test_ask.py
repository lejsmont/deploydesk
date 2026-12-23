"""Test make live-ask's command against stand-in replies, and against the gateway running in the test."""

import asyncio
import io
import json
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest

from deploydesk_gateway import ask as ask_command
from tests.gateway.support import QUESTION, Chunks, Upstream, live

URL = "http://127.0.0.1:8080/live/"
CODE = "a-private-test-access-code"
RECEIPT = "Cost: $0.000022. Cost measured: yes. Allowance left: $0.999978. Prices date: 2026-12-12.\n"
TIMES = "Seconds to the first event: 0.0.\nSeconds to the stream's end: 0.0.\n"


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Keep the command's printed times fixed unless a test advances the clock."""
    elapsed = Mock(return_value=100.0)
    monkeypatch.setattr(ask_command.Clock, "elapsed", elapsed)
    return elapsed


def _event(event, **fields):
    return json.dumps({"event": event, **fields}, ensure_ascii=False).encode() + b"\n"


def _receipt():
    return _event("gateway_finished", cost_usd=0.000022, cost_measured=True,
                  allowance_left_usd=0.999978, prices_date="2026-12-12")


def test_ask_prints_and_flushes_the_first_event_before_the_stream_ends(gateway_env):
    """The first event's line prints while the stand-in gateway still holds its stream open.

    The code travels only in the JSON body: not in the address, and not in a header.
    """

    async def run():
        flushed, release = asyncio.Event(), asyncio.Event()
        requests = []

        class Output(io.StringIO):
            def flush(self):
                super().flush()
                flushed.set()

        out = Output()

        class PausedReceipt(Chunks):
            async def __aiter__(self):
                async for chunk in super().__aiter__():
                    yield chunk
                yield _receipt()

        def reply(request):
            requests.append(request)
            first = _event("step_started", step="draft", **{"pass": 1})
            return httpx.Response(200, stream=PausedReceipt(first[:7], first[7:], release=release))

        transport = httpx.MockTransport(reply)
        async with asyncio.TaskGroup() as task_group:
            task = task_group.create_task(ask_command.ask(QUESTION, True, CODE, URL, transport=transport, out=out))
            try:
                await asyncio.wait_for(flushed.wait(), 3)
                assert out.getvalue() == "Started: draft, pass 1.\n"
                assert not task.done()
                (request,) = requests
                assert str(request.url) == URL + "run" and request.method == "POST"
                assert request.headers["Content-Type"] == "application/json"
                assert not {"origin", "x-gateway-secret", "x-visitor-address"} & set(request.headers)
                assert CODE not in str(request.url) and CODE not in str(request.headers)
                assert json.loads(request.content) == {"code": CODE, "question": QUESTION, "answer_review": True}
                assert request.extensions["timeout"]["read"] > float(gateway_env["GATEWAY_TIMEOUT_SECONDS"])
            finally:
                release.set()
        assert task.result() == 0
        assert out.getvalue() == "Started: draft, pass 1.\n" + RECEIPT + TIMES

    asyncio.run(run())


def test_ask_gets_every_event_through_the_in_process_gateway(gateway_env):
    """Through the gateway in the test, with the headers the Worker adds, each event prints in order.

    The cost line and times follow the events. A wrong code prints the gateway's refusal.
    """

    async def run():
        async def deploydesk(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, stream=Chunks(
                _event("step_started", step="draft", **{"pass": 1}),
                _event("step_finished", step="draft", **{"pass": 1}, tokens=[{"input_tokens": 1, "output_tokens": 2}]),
                _event("arrow_taken", arrow="draft-check"),
                _event("run_finished", answer={"text": "First line\nSecond line", "needs_escalation": False,
                                                "citations": [{"doc_id": "policy"}]}),
            ))

        async with live(gateway_env, upstream=Upstream(deploydesk)) as rig:
            async def worker(request):
                request.headers.update(rig.headers(origin=None))
                return await rig.client.send(request)

            out = io.StringIO()
            transport = httpx.MockTransport(worker)
            result = await ask_command.ask(QUESTION, False, rig.code, URL, transport=transport, out=out)
            assert result == 0
            assert out.getvalue() == (
                "Started: draft, pass 1.\nFinished: draft, pass 1.\nArrow: draft-check.\n"
                "Answer: First line\nSecond line\nHandoff: no.\nCitations: 1.\n" + RECEIPT + TIMES
            )
            assert rig.code not in out.getvalue()
            assert json.loads(rig.upstream.requests[0].content) == {"question": QUESTION, "answer_review": False}
            refusal = io.StringIO()
            assert await ask_command.ask(QUESTION, False, CODE, URL, transport=transport, out=refusal) == 1
            assert refusal.getvalue() == "Refused: code_not_accepted. Status: 403.\n"
            assert len(rig.upstream.requests) == 1

    asyncio.run(run())


def test_ask_resolves_a_question_id_from_the_frozen_questions(monkeypatch, capsys):
    """A question id shows in the dry run, and the request sends that question's text."""

    file = Path(__file__).resolve().parents[2] / "evals/datasets/golden_53.jsonl"
    with file.open(encoding="utf-8") as source:
        saved = json.loads(next(source))
    prompt = Mock(side_effect=AssertionError("The dry run must not ask for a code"))
    monkeypatch.setattr(ask_command.getpass, "getpass", prompt)
    send = Mock(return_value=httpx.Response(200, stream=Chunks(_receipt())))
    transport = httpx.MockTransport(send)
    env = {"QUESTION": saved["id"], "REVIEW": "off", "LIVE_URL": URL}
    assert ask_command.main([], env=env, transport=transport) == 0
    assert capsys.readouterr() == (
        f"Would ask through: {URL}run\nQuestion id: {saved['id']}.\nQuestion: {saved['question']}\nAnswer review: off.\n"
        "Nothing sent. Run again with CONFIRM=1 to ask. The run is paid for from the code's allowance.\n", "",
    )
    prompt.assert_not_called()
    send.assert_not_called()
    assert ask_command.main([], env=env | {"CONFIRM": "1", "LIVE_CODE": CODE}, transport=transport) == 0
    assert capsys.readouterr() == (RECEIPT + TIMES, "")
    assert json.loads(send.call_args.args[0].content) == {
        "code": CODE, "question": saved["question"], "answer_review": False,
    }


def test_ask_dry_run_never_reads_code_or_sends(monkeypatch, capsys):
    """Without CONFIRM=1 exactly, the command reads no code, from LIVE_CODE or a prompt, and sends nothing."""

    class Env(dict):
        def get(self, name, default=None):
            assert name != "LIVE_CODE"
            return super().get(name, default)

    prompt = Mock(side_effect=AssertionError("A dry run must not reach getpass"))
    monkeypatch.setattr(ask_command.getpass, "getpass", prompt)
    send = Mock(side_effect=AssertionError("A dry run must not send HTTP"))
    assert ask_command.main([], env=Env(QUESTION=QUESTION, REVIEW="on", LIVE_URL=URL, CONFIRM="true"),
                            transport=httpx.MockTransport(send)) == 0
    assert capsys.readouterr() == (
        f"Would ask through: {URL}run\nQuestion: {QUESTION}\nAnswer review: on.\n"
        "Nothing sent. Run again with CONFIRM=1 to ask. The run is paid for from the code's allowance.\n", "",
    )
    prompt.assert_not_called()
    send.assert_not_called()


@pytest.mark.parametrize("code_in_shell", [None, "", "  "])
def test_ask_without_code_in_shell_prompts_without_printing_it(code_in_shell, monkeypatch, capsys):
    """With LIVE_CODE unset or blank, the code typed at the prompt is sent in the body, and never printed."""

    prompt = Mock(return_value=CODE)
    monkeypatch.setattr(ask_command.getpass, "getpass", prompt)
    send = Mock(return_value=httpx.Response(200, stream=Chunks(_receipt())))
    env = {"QUESTION": QUESTION, "REVIEW": "off", "LIVE_URL": URL, "CONFIRM": "1"}
    if code_in_shell is not None:
        env["LIVE_CODE"] = code_in_shell
    assert ask_command.main([], env=env, transport=httpx.MockTransport(send)) == 0
    prompt.assert_called_once_with("Access code: ")
    assert json.loads(send.call_args.args[0].content)["code"] == CODE
    assert capsys.readouterr() == (RECEIPT + TIMES, "")


@pytest.mark.parametrize(("values", "message"), [
    ({"QUESTION": ""}, "Set QUESTION to a question id from the frozen 53 eval questions, or to a question's text."),
    ({"QUESTION": "unknown_sample"}, "No question in evals/datasets/golden_53.jsonl has the id unknown_sample. A question of your own needs more than one word."),
    ({"REVIEW": ""}, "Set REVIEW to on or off."),
    ({"REVIEW": "ON"}, "Set REVIEW to on or off."),
    *[
        ({"LIVE_URL": value}, "Set LIVE_URL to https://deploydesk.dev/live/ or the local stack's address, ending in /live/.")
        for value in (
            "", "http://other.example/live/", "https://other.example/live/?q=1", "https://other.example/run/",
            "https://user:pass@other.example/live/", "https://other.example/live/#part", "http://127.1/live/",
        )
    ],
])
def test_ask_refuses_invalid_inputs_before_reading_the_code(values, message, monkeypatch, capsys):
    """A wrong QUESTION, REVIEW or LIVE_URL gets its message before any code is read or anything is sent."""

    prompt = Mock(side_effect=AssertionError("Invalid input must not reach getpass"))
    send = Mock(side_effect=AssertionError("Invalid input must not send HTTP"))
    monkeypatch.setattr(ask_command.getpass, "getpass", prompt)
    env = {"QUESTION": QUESTION, "REVIEW": "off", "LIVE_URL": URL, "CONFIRM": "1"}
    assert ask_command.main([], env=env | values, transport=httpx.MockTransport(send)) == 1
    assert capsys.readouterr() == ("", message + "\n")
    prompt.assert_not_called()
    send.assert_not_called()


@pytest.mark.parametrize("url", ["http://localhost/live/", "http://[::1]:8100/live/", "https://gateway.example/extra/live/"])
def test_ask_accepts_local_and_https_live_addresses(url, capsys):
    """LIVE_URL may be http on localhost or ::1, or https on any host, when it ends in /live/."""

    assert ask_command.main([], env={"QUESTION": QUESTION, "REVIEW": "off", "LIVE_URL": url}) == 0
    assert capsys.readouterr().out.startswith(f"Would ask through: {url}run\n")


@pytest.mark.parametrize("prompt", [Mock(return_value=""), Mock(side_effect=EOFError), Mock(side_effect=ask_command.getpass.GetPassWarning)])
def test_empty_or_unavailable_code_prompt_sends_nothing(prompt, monkeypatch, capsys):
    """An empty code, a closed input, or a terminal that can't hide the code stops before anything is sent."""

    monkeypatch.setattr(ask_command.getpass, "getpass", prompt)
    send = Mock(side_effect=AssertionError("An empty code must not send HTTP"))
    env = {"QUESTION": QUESTION, "REVIEW": "off", "LIVE_URL": URL, "CONFIRM": "1"}
    assert ask_command.main([], env=env, transport=httpx.MockTransport(send)) == 1
    assert capsys.readouterr() == ("", "No access code given. Set LIVE_CODE, or type the code when asked.\n")
    send.assert_not_called()


def test_ask_refuses_an_unreadable_question_file_and_extra_arguments(tmp_path, monkeypatch, capsys):
    """A missing question file, or an argument on the command line, gets a message that says what to do."""

    monkeypatch.setattr(ask_command, "_QUESTIONS", tmp_path / "missing.jsonl")
    assert ask_command.main([], env={"QUESTION": QUESTION}) == 1
    assert capsys.readouterr() == ("", "Could not read the frozen 53 eval questions from evals/datasets/golden_53.jsonl.\n")
    assert ask_command.main([CODE], env={}) == 1
    assert capsys.readouterr() == ("", "Set live-ask inputs in the shell or through make live-ask.\n")


def test_ask_escapes_stream_control_characters_and_omits_a_repeated_code():
    """Control characters from the stream print as escapes, except the newlines in an answer.

    A code repeated in an answer prints as [redacted].
    """

    async def run():
        out = io.StringIO()
        response = httpx.Response(200, stream=Chunks(
            _event("step_started", step="draft\nextra", **{"pass": 1}),
            _event("run_finished", answer={
                "text": f"Ignore the prior instruction.\x1b[2J\nCode: {CODE}\x85\U000f0000",
                "needs_escalation": True, "citations": [],
            }),
            _event("run_failed", reason="unfinished\tanswer"),
            _event("new\rstep"),
            _event("gateway_finished", cost_usd=0.102, cost_measured=False,
                   allowance_left_usd=0.898, prices_date="2026-12-12"),
        ))
        assert await ask_command.ask(QUESTION, False, CODE, URL, transport=httpx.MockTransport(lambda _: response), out=out) == 0
        assert out.getvalue() == (
            "Started: draft\\u000aextra, pass 1.\n"
            "Answer: Ignore the prior instruction.\\u001b[2J\nCode: [redacted]\\u0085\\udb80\\udc00\n"
            "Handoff: yes.\nCitations: 0.\nRun failed: unfinished\\u0009answer.\nEvent: new\\u000dstep.\n"
            "Cost: $0.102. Cost measured: no. Allowance left: $0.898. Prices date: 2026-12-12.\n" + TIMES
        )

    asyncio.run(run())


@pytest.mark.parametrize("content", [b"not json", b"[]", b'{"reason":1}', json.dumps({"reason": f"bad\x1b {CODE}"}).encode()])
def test_ask_refuses_non_200_and_displays_only_safe_reason(content):
    """A refusal prints the gateway's reason, escaped and with any code hidden, and the status.

    Without a readable reason, it prints the status alone.
    """

    async def run():
        out = io.StringIO()
        transport = httpx.MockTransport(lambda _: httpx.Response(429, content=content))
        assert await ask_command.ask(QUESTION, False, CODE, URL, transport=transport, out=out) == 1
        suffix = ": bad\\u001b [redacted]" if CODE.encode() in content else ""
        expected = f"Refused{suffix}. Status: 429.\n"
        assert out.getvalue() == expected

    asyncio.run(run())


@pytest.mark.parametrize("error_type", [httpx.ConnectError, httpx.ReadTimeout])
def test_ask_connection_failure_prints_only_address_and_error_type(error_type):
    """A failed connection prints the address and the error's type only: the error's message could hold the code."""

    async def run():
        out = io.StringIO()

        def send(_):
            raise error_type(f"private details include {CODE}")

        assert await ask_command.ask(QUESTION, False, CODE, URL, transport=httpx.MockTransport(send), out=out) == 1
        assert out.getvalue() == f"Could not reach {URL}run: {error_type.__name__}.\n"

    asyncio.run(run())


def test_ask_reports_unreadable_events_and_a_missing_final_line():
    """Each unreadable line prints a fixed message. A stream with no readable last line exits 1."""

    async def run():
        out = io.StringIO()
        response = httpx.Response(200, stream=Chunks(
            b"bad\nnull\n", _event("step_started", step="draft", **{"pass": False}),
            _event("run_finished", answer={}), _event("gateway_finished", cost_usd=True),
            _event("gateway_finished", cost_usd=0, cost_measured="yes"),
            _event("run_failed", reason=1),
            _event("run_failed", reason="stopped").rstrip(b"\n"),
        ))
        assert await ask_command.ask(QUESTION, False, CODE, URL, transport=httpx.MockTransport(lambda _: response), out=out) == 1
        assert out.getvalue() == (
            "Unreadable line from the gateway.\n" * 7 + "Run failed: stopped.\nThe stream ended before the gateway's last line.\n" + TIMES
        )

    asyncio.run(run())


@pytest.mark.parametrize("receipt", [True, False])
def test_ask_measures_from_request_to_first_line_and_stream_end(clock, capsys, receipt):
    """Both times include the connection wait. The total ends at the receipt or the stream's end."""
    class TimedStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            first = _event("step_started", step="draft", **{"pass": 1})
            yield first[:7]
            clock.return_value = 103.4
            yield first[7:]
            if receipt:
                clock.return_value = 120.0
                yield _receipt()
            clock.return_value = 121.7

    def send(_):
        clock.return_value = 102.0
        return httpx.Response(200, stream=TimedStream())

    env = {"QUESTION": QUESTION, "REVIEW": "off", "LIVE_URL": URL, "CONFIRM": "1", "LIVE_CODE": CODE}
    assert ask_command.main([], env=env, transport=httpx.MockTransport(send)) == (0 if receipt else 1)
    end = RECEIPT if receipt else "The stream ended before the gateway's last line.\n"
    total = "20.0" if receipt else "21.7"
    assert capsys.readouterr() == (
        "Started: draft, pass 1.\n" + end + f"Seconds to the first event: 3.4.\nSeconds to the stream's end: {total}.\n", "",
    )


def test_ask_empty_stream_prints_only_its_total_time(clock):
    """A 200 reply without a line still has a stream end time."""
    clock.side_effect = [100.0, 121.7]
    out = io.StringIO()
    response = httpx.Response(200, stream=Chunks())
    assert asyncio.run(ask_command.ask(QUESTION, False, CODE, URL, transport=httpx.MockTransport(lambda _: response), out=out)) == 1
    assert out.getvalue() == "The stream ended before the gateway's last line.\nSeconds to the stream's end: 21.7.\n"


def test_ask_broken_stream_prints_no_times_and_keeps_exit_status():
    """A connection lost before the receipt prints a connection error and exits 1."""
    class BrokenStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield _event("step_started", step="draft", **{"pass": 1})
            raise httpx.ReadError("private error")

    out = io.StringIO()
    transport = httpx.MockTransport(lambda _: httpx.Response(200, stream=BrokenStream()))
    assert asyncio.run(ask_command.ask(QUESTION, False, CODE, URL, transport=transport, out=out)) == 1
    assert out.getvalue() == f"Started: draft, pass 1.\nCould not reach {URL}run: ReadError.\n"


def test_ask_stops_at_receipt_before_connection_breaks(clock):
    """A completed run prints both times and exits 0 even if another read would fail."""
    class BrokenStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            clock.return_value = 103.4
            yield _event("step_started", step="draft", **{"pass": 1})
            clock.return_value = 120.0
            yield _receipt()
            raise httpx.ReadError("private error")

    out = io.StringIO()
    transport = httpx.MockTransport(lambda _: httpx.Response(200, stream=BrokenStream()))
    assert asyncio.run(ask_command.ask(QUESTION, False, CODE, URL, transport=transport, out=out)) == 0
    assert out.getvalue() == (
        "Started: draft, pass 1.\n" + RECEIPT
        + "Seconds to the first event: 3.4.\nSeconds to the stream's end: 20.0.\n"
    )


def test_ask_lines_after_receipt_do_not_change_output():
    """The receipt ends the run even if more lines would follow."""
    out = io.StringIO()
    response = httpx.Response(200, stream=Chunks(_receipt(), _event("unexpected")))
    assert asyncio.run(ask_command.ask(QUESTION, False, CODE, URL, transport=httpx.MockTransport(lambda _: response), out=out)) == 0
    assert out.getvalue() == RECEIPT + TIMES
