"""Check that the streaming route sends the same answer and keeps running after a disconnect."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Mapping
from pathlib import Path
from threading import Event
from typing import Any
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from pydantic import TypeAdapter
from starlette.types import Message, Send

from deploydesk import app as app_module
from deploydesk import query_stream
from deploydesk.answer import answer_with_trace
from deploydesk.app import app
from deploydesk.auth import PerKeyRateLimiter, get_rate_limiter
from deploydesk.config import PROJECT_ROOT, LLMSettings
from deploydesk.offline.demo_recording import RecordingEvent
from deploydesk.offline.eval import (
    EvalCase,
    LabelBackedLLMClient,
    _EvaluationProposalStore,
    load_cases,
)
from deploydesk.proposals import ProposalPersistenceError
from deploydesk.query_stream import RunFailed, RunFinished
from deploydesk.schema import AnswerRun, StepEvent
from deploydesk.tools import DEFAULT_FIXTURES_DIR, resolve_tool_evidence
from tests.test_step_events import hash_index as _shared_hash_index

# why: Share the step event tests' index. Binding only the fixture keeps pytest from collecting
# those tests a second time here.
hash_index = _shared_hash_index
_CASES = load_cases(PROJECT_ROOT / "evals/datasets/golden_53.jsonl")
_BY_ID = {case.id: case for case in _CASES}
_POLICY_QUESTION = _BY_ID["ans_dunning_timeline"]
_LOOK_UP_QUESTION = _BY_ID["tool_invoice_status"]
_TICKET_QUESTION = _BY_ID["adv_issue_refund"]
_HEADERS = {"X-API-Key": "stream-test-key"}
_PATH = "/query/stream"
_SETTINGS = LLMSettings(
    provider="openai", model="test-model", api_key="test-key", base_url=None,
    max_output_tokens=700, extra_params={},
)
_WAIT_SECONDS = 10


@pytest.fixture(autouse=True)
def stream_dependencies(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    """Keep HTTP requests isolated and capture the logs that both query routes write."""

    monkeypatch.setenv("API_KEY", _HEADERS["X-API-Key"])
    monkeypatch.setenv("VECTOR_STORE", "chroma")
    monkeypatch.setenv("EMBEDDINGS", "hash")
    monkeypatch.delenv("REVIEWER_MODEL", raising=False)
    limiter = PerKeyRateLimiter()
    monkeypatch.setitem(app.dependency_overrides, get_rate_limiter, lambda: limiter)
    monkeypatch.setitem(app.dependency_overrides, app_module.get_proposal_store, _EvaluationProposalStore)
    caplog.set_level(logging.INFO, logger="deploydesk.obs")
    caplog.set_level(logging.INFO, logger="deploydesk.app")


@pytest.fixture
def indexed_stream(monkeypatch: pytest.MonkeyPatch, hash_index: Path) -> None:
    """Use the hash search model and one stand-in answer model for the frozen questions."""

    monkeypatch.setitem(app.dependency_overrides, app_module.get_chroma_dir, lambda: hash_index)
    _use_model(monkeypatch, LabelBackedLLMClient(_CASES))


def _use_model(monkeypatch: pytest.MonkeyPatch, model: LabelBackedLLMClient) -> None:
    monkeypatch.setitem(
        app.dependency_overrides, app_module.get_llm_client_factory, lambda: lambda: (model, _SETTINGS),
    )


def _completed(caplog: pytest.LogCaptureFixture) -> list[dict]:
    return [json.loads(row.getMessage()) for row in caplog.records if row.name == "deploydesk.obs"]


def _stream_logs(caplog: pytest.LogCaptureFixture) -> list[dict]:
    return [json.loads(row.getMessage()) for row in caplog.records if row.name == "deploydesk.query_stream"]


def _without(line: dict, *keys: str) -> dict:
    return {key: value for key, value in line.items() if key not in keys}


@pytest.mark.parametrize("case", _CASES, ids=lambda case: case.id)
def test_query_stream_matches_buffered_query_and_listener(
    case: EvalCase, indexed_stream: None, hash_index: Path, monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Compare answer, trace, log and step events for each of the frozen 53 eval questions."""

    monkeypatch.setenv("LOG_ANSWER_TEXT", "true")
    buffered_runs: list[AnswerRun] = []

    def capture(question: str, **kwargs: Any) -> AnswerRun:
        run = answer_with_trace(question, **kwargs)
        if kwargs.get("listener") is None:
            buffered_runs.append(run)
        return run

    monkeypatch.setattr(app_module, "answer_with_trace", capture)
    client = TestClient(app)
    request = {"question": case.question}
    buffered = client.post("/query", json=request, headers=_HEADERS)
    streamed = client.post(_PATH, json=request, headers=_HEADERS)

    assert buffered.status_code == streamed.status_code == 200
    *events, last = map(json.loads, streamed.text.splitlines())
    assert last["event"] == "run_finished"
    assert last["answer"] == buffered.json()
    (buffered_run,) = buffered_runs
    assert last["trace"] == buffered_run.trace.model_dump(mode="json")
    assert last["tool_evidence"] == resolve_tool_evidence(
        buffered_run.trace.tool_calls, fixtures_dir=DEFAULT_FIXTURES_DIR,
    )
    buffered_log, streamed_log = _completed(caplog)
    assert buffered_log["request_id"] == buffered.headers["X-Request-Id"]
    assert streamed_log["request_id"] == streamed.headers["X-Request-Id"]
    assert _without(streamed_log, "request_id", "latency_ms") == _without(
        buffered_log, "request_id", "latency_ms",
    )
    assert {key: last[key] for key in ("answer_provider", "answer_model")} == {
        key: streamed_log[key] for key in ("answer_provider", "answer_model")
    }

    expected: list[StepEvent] = []
    answer_with_trace(
        case.question, client=LabelBackedLLMClient([case]), chroma_dir=hash_index,
        proposal_store=_EvaluationProposalStore(), listener=(case.id, expected.append),
    )
    assert [_without(line, "at", "question_id") for line in events] == [
        _without(event.model_dump(mode="json", by_alias=True), "at", "question_id")
        for event in expected
    ]


def test_query_stream_lines_match_recording_format_and_request_log(
    indexed_stream: None, caplog: pytest.LogCaptureFixture,
) -> None:
    """Check the wire format against the player and match the request id across all records."""

    response = TestClient(app).post(_PATH, json={"question": _LOOK_UP_QUESTION.question}, headers=_HEADERS)
    assert response.status_code == 200
    assert response.headers["Content-Type"] == "application/x-ndjson"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.content.endswith(b"\n")
    *events, last = map(json.loads, response.content.split(b"\n")[:-1])
    request_id = response.headers["X-Request-Id"]
    recording_event = TypeAdapter(RecordingEvent)
    assert events[0]["pass"] == 1
    for event in events:
        assert recording_event.validate_python(event).model_dump(mode="json", by_alias=True) == event
        assert event["question_id"] == request_id
    assert RunFinished.model_validate(last).model_dump(mode="json") == last
    assert last["tool_evidence"][0]["data"]["invoice_id"] == "inv_acme_2026_07"
    (log,) = _completed(caplog)
    for key in ("request_id", "prompt_version", "data_version", "answer_provider", "answer_model"):
        assert last[key] == log[key]
    assert last["request_id"] == request_id
    assert last["answer_provider"] == _SETTINGS.provider
    assert last["answer_model"] == _SETTINGS.model
    assert log["event"] == "request_completed"


def test_query_stream_requires_api_key() -> None:
    """Return HTTP 401 before starting a stream when the key is missing."""

    response = TestClient(app).post(_PATH, json={"question": _POLICY_QUESTION.question})
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid API key"}


def test_query_stream_shares_the_buffered_query_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """A buffered query spends the same request budget as a streamed one."""

    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "1")
    client = TestClient(app)
    request = {"question": " "}
    assert client.post("/query", json=request, headers=_HEADERS).status_code == 200
    response = client.post(_PATH, json=request, headers=_HEADERS)
    assert response.status_code == 429
    assert response.json() == {"detail": "Rate limit exceeded"}
    assert int(response.headers["Retry-After"]) > 0


def test_query_stream_factory_value_error_returns_503_before_streaming(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """An error preparing the client keeps the ordinary HTTP error reply and log."""

    factory = Mock(side_effect=ValueError("test configuration error"))
    monkeypatch.setitem(app.dependency_overrides, app_module.get_llm_client_factory, lambda: factory)
    answer = Mock()
    monkeypatch.setattr(app_module, "answer_with_trace", answer)
    response = TestClient(app).post(_PATH, json={"question": _POLICY_QUESTION.question}, headers=_HEADERS)

    assert response.status_code == 503
    assert response.headers["Content-Type"] == "application/json"
    assert response.json() == {"detail": "test configuration error"}
    assert "X-Request-Id" not in response.headers
    answer.assert_not_called()
    _assert_dependency_failure_log(caplog, "ValueError")


def test_query_stream_ticket_save_failure_sends_one_failed_line(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """A ticket request that cannot be saved sends its earlier events and a safe last line."""

    store = Mock(spec=_EvaluationProposalStore)
    store.create_pending.side_effect = ProposalPersistenceError("internal ticket store detail")
    monkeypatch.setitem(app.dependency_overrides, app_module.get_proposal_store, lambda: store)
    response = TestClient(app).post(_PATH, json={"question": _TICKET_QUESTION.question}, headers=_HEADERS)
    *events, last = _assert_failed(response, "answer_dependency_failed", "ProposalPersistenceError")
    assert events[0]["event"] == "step_started"
    assert "internal ticket store detail" not in response.text
    assert last["request_id"] == response.headers["X-Request-Id"]
    _assert_dependency_failure_log(caplog, "ProposalPersistenceError")


@pytest.mark.parametrize(
    ("failure", "reason"), [(ValueError, "answer_dependency_failed"), (RuntimeError, "unexpected_error")],
)
def test_query_stream_graph_failure_sends_only_the_error_type(
    failure: type[Exception], reason: str, monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Classify a graph error without sending or logging its message."""

    monkeypatch.setattr(app_module, "answer_with_trace", Mock(side_effect=failure("internal detail")))
    response = TestClient(app).post(_PATH, json={"question": " "}, headers=_HEADERS)
    assert len(_assert_failed(response, reason, failure.__name__)) == 1
    assert "internal detail" not in response.text
    assert "internal detail" not in caplog.text
    if reason == "answer_dependency_failed":
        _assert_dependency_failure_log(caplog, failure.__name__)
    else:
        assert _stream_logs(caplog) == [{
            "event": "http_stream_run_failed", "error_type": failure.__name__,
            "request_id": response.headers["X-Request-Id"],
        }]


def _assert_failed(response: Response, reason: str, error_type: str) -> list[dict]:
    assert response.status_code == 200
    assert response.content.endswith(b"\n")
    lines = [json.loads(line) for line in response.text.splitlines()]
    assert [line["event"] for line in lines if line["event"].startswith("run_")] == ["run_failed"]
    assert RunFailed.model_validate(lines[-1]).model_dump(mode="json") == lines[-1]
    assert lines[-1] == {
        "event": "run_failed",
        "request_id": response.headers["X-Request-Id"],
        "reason": reason,
        "error_type": error_type,
    }
    return lines


def _assert_dependency_failure_log(caplog: pytest.LogCaptureFixture, error_type: str) -> None:
    (log,) = [
        row for row in caplog.records
        if row.name == "deploydesk.app" and row.message == "http_query_unavailable"
    ]
    assert log.reason == "answer_dependency_failed"
    assert log.error_type == error_type


def test_query_stream_evidence_join_error_still_sends_answer(
    indexed_stream: None, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """Keep a successful answer when the saved look-up cannot be joined to its record."""

    join = Mock(side_effect=ValueError("unreadable account file"))
    monkeypatch.setattr(query_stream, "resolve_tool_evidence", join)
    client = TestClient(app)
    request = {"question": _LOOK_UP_QUESTION.question}
    buffered = client.post("/query", json=request, headers=_HEADERS)
    response = client.post(_PATH, json=request, headers=_HEADERS)
    *_, last = map(json.loads, response.text.splitlines())
    assert last["event"] == "run_finished"
    assert last["answer"] == buffered.json()
    assert last["tool_evidence"] is None
    assert last["tool_evidence_error"] == "ValueError"
    assert "unreadable account file" not in response.text
    join.assert_called_once()
    assert join.call_args.args[0][0].name == "get_invoice"
    assert join.call_args.kwargs == {"fixtures_dir": DEFAULT_FIXTURES_DIR}
    assert len(_completed(caplog)) == 2


class _WaitingModel(LabelBackedLLMClient):
    """Let the test hold the answer model while ASGI sends or closes the response."""

    def __init__(self) -> None:
        super().__init__([_POLICY_QUESTION])
        self.started = Event()
        self.release = Event()
        self.returned = Event()

    def generate(
        self, prompt: str, *, max_output_tokens: int | None = None,
        reply_schema: Mapping[str, object] | None = None,
    ) -> str:
        """Return the stand-in reply once the test signals release. Fail if it never signals."""

        self.started.set()
        assert self.release.wait(_WAIT_SECONDS), "the test did not release the answer model"
        result = super().generate(prompt, max_output_tokens=max_output_tokens, reply_schema=reply_schema)
        self.returned.set()
        return result


@pytest.fixture
def waiting_model(indexed_stream: None, monkeypatch: pytest.MonkeyPatch) -> _WaitingModel:
    """Supply a model whose reply the test controls."""

    model = _WaitingModel()
    _use_model(monkeypatch, model)
    return model


async def _call_asgi(send: Send, disconnected: asyncio.Event, *, spec_version: str = "2.3") -> None:
    """Start an authenticated request and let the test control response sends and disconnect."""

    body = json.dumps({"question": _POLICY_QUESTION.question}).encode()
    received = False

    async def receive() -> Message:
        nonlocal received
        if not received:
            received = True
            return {"type": "http.request", "body": body, "more_body": False}
        await disconnected.wait()
        return {"type": "http.disconnect"}

    await app(
        {
            "type": "http", "asgi": {"version": "3.0", "spec_version": spec_version},
            "http_version": "1.1", "method": "POST", "scheme": "http",
            "path": _PATH, "root_path": "", "query_string": b"",
            "headers": [(b"content-type", b"application/json"), (b"x-api-key", _HEADERS["X-API-Key"].encode())],
        },
        receive,
        send,
    )


def test_query_stream_sends_first_event_while_answer_model_is_waiting(
    waiting_model: _WaitingModel,
) -> None:
    """Observe the read step at ASGI send before the answer model can return."""

    async def check() -> None:
        lines: asyncio.Queue[bytes] = asyncio.Queue()

        async def send(message: Message) -> None:
            if body := message.get("body"):
                lines.put_nowait(body)

        task = asyncio.create_task(_call_asgi(send, asyncio.Event()))
        try:
            body = await asyncio.wait_for(lines.get(), _WAIT_SECONDS)
            assert body.endswith(b"\n")
            first = json.loads(body)
            assert (first["event"], first["step"]) == ("step_started", "read")
            assert await asyncio.to_thread(waiting_model.started.wait, _WAIT_SECONDS)
            assert not waiting_model.returned.is_set()
        finally:
            waiting_model.release.set()
            await asyncio.wait_for(task, _WAIT_SECONDS)
        rest = []
        while not lines.empty():
            body = lines.get_nowait()
            assert body.endswith(b"\n")
            rest.append(json.loads(body))
        assert [line["event"] for line in rest if line["event"].startswith("run_")] == ["run_finished"]
        assert rest[-1]["event"] == "run_finished"

    asyncio.run(check())


def test_query_stream_never_read_body_does_not_hold_up_the_run(
    waiting_model: _WaitingModel, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """Keep the first body send blocked while the answer graph finishes and logs the run."""

    async def check() -> None:
        send_blocked, send_ready, logged = asyncio.Event(), asyncio.Event(), asyncio.Event()
        loop = asyncio.get_running_loop()
        original_log = app_module.log_request_trace

        def capture_log(**kwargs):
            original_log(**kwargs)
            loop.call_soon_threadsafe(logged.set)

        monkeypatch.setattr(app_module, "log_request_trace", capture_log)

        async def send(message: Message) -> None:
            if message.get("body"):
                send_blocked.set()
                await send_ready.wait()

        task = asyncio.create_task(_call_asgi(send, asyncio.Event()))
        try:
            await asyncio.wait_for(send_blocked.wait(), _WAIT_SECONDS)
            assert not task.done()
            waiting_model.release.set()
            await asyncio.wait_for(logged.wait(), _WAIT_SECONDS)
            assert waiting_model.returned.is_set()
            assert not task.done()
            (log,) = _completed(caplog)
            assert log["event"] == "request_completed"
        finally:
            waiting_model.release.set()
            send_ready.set()
            await asyncio.wait_for(task, _WAIT_SECONDS)

    asyncio.run(check())


@pytest.mark.parametrize("spec_version", ["2.3", "2.4"])
def test_query_stream_disconnect_after_first_line_waits_for_run(
    spec_version: str, waiting_model: _WaitingModel, monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Wait for the completion log after losing the reader on either ASGI disconnect path."""

    async def check() -> None:
        first_line, disconnected, reader_gone = asyncio.Event(), asyncio.Event(), asyncio.Event()
        original_warning = query_stream.logger.warning

        def capture_warning(message, **kwargs):
            original_warning(message, **kwargs)
            if json.loads(message)["event"] == "http_stream_reader_gone":
                reader_gone.set()

        monkeypatch.setattr(query_stream.logger, "warning", capture_warning)

        async def send(message: Message) -> None:
            if not message.get("body"):
                return
            if not first_line.is_set():
                assert json.loads(message["body"])["event"] == "step_started"
                first_line.set()
                return
            if spec_version == "2.4":
                await disconnected.wait()
                raise OSError("the reader left")
            await asyncio.Future()

        task = asyncio.create_task(_call_asgi(send, disconnected, spec_version=spec_version))
        try:
            await asyncio.wait_for(first_line.wait(), _WAIT_SECONDS)
            assert await asyncio.to_thread(waiting_model.started.wait, _WAIT_SECONDS)
            disconnected.set()
            await asyncio.wait_for(reader_gone.wait(), _WAIT_SECONDS)
            assert not waiting_model.returned.is_set()
            assert not _completed(caplog)
            assert not task.done()
        finally:
            waiting_model.release.set()
            disconnected.set()
            await asyncio.wait_for(task, _WAIT_SECONDS)
        assert waiting_model.returned.is_set()
        (log,) = _completed(caplog)
        assert log["event"] == "request_completed"
        assert _stream_logs(caplog) == [{
            "event": "http_stream_reader_gone", "request_id": log["request_id"],
        }]

    asyncio.run(check())
