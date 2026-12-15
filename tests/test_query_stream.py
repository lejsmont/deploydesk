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

from deploydesk import answer as answer_module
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
from tests.test_answer_review import ScriptedClient, _draft, _retrieve, _review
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


def test_query_stream_answer_review_field_switches_answer_review(
    indexed_stream: None, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only an explicit request for answer review builds and calls the answer-review model."""

    reviewer = ScriptedClient([_review("accept")])
    build_reviewer = Mock(return_value=reviewer)
    monkeypatch.setattr(app_module, "build_llm_client", build_reviewer)
    monkeypatch.setattr(answer_module, "build_llm_client", build_reviewer)
    monkeypatch.setenv("REVIEWER_API_KEY", "review-key")
    client = TestClient(app)
    request = {"question": _POLICY_QUESTION.question}

    monkeypatch.setenv("REVIEWER_MODEL", "")
    unconfigured = _finished_lines(client.post(_PATH, json=request, headers=_HEADERS))
    monkeypatch.setenv("REVIEWER_MODEL", "review-example")
    missing = _finished_lines(client.post(_PATH, json=request, headers=_HEADERS))
    assert _review_on(missing) is False
    assert len(reviewer.prompts) == 0
    assert [_without(line, "at", "question_id", "request_id") for line in missing] == [
        _without(line, "at", "question_id", "request_id") for line in unconfigured
    ]

    off = _finished_lines(client.post(_PATH, json={**request, "answer_review": False}, headers=_HEADERS))
    assert _review_on(off) is False
    assert len(reviewer.prompts) == 0
    build_reviewer.assert_not_called()

    on = _finished_lines(client.post(_PATH, json={**request, "answer_review": True}, headers=_HEADERS))
    assert _review_on(on) is True
    assert len(reviewer.prompts) == 1
    build_reviewer.assert_called_once()


@pytest.fixture
def query_setup(monkeypatch: pytest.MonkeyPatch) -> tuple[Mock, Mock, ScriptedClient]:
    """Track whether a request reads the data version, builds the client, or drafts an answer."""

    answerer = ScriptedClient([_draft()])
    factory = Mock(return_value=(answerer, _SETTINGS))
    data_version = Mock(return_value="")
    monkeypatch.setitem(app.dependency_overrides, app_module.get_llm_client_factory, lambda: factory)
    monkeypatch.setitem(app.dependency_overrides, app_module.get_retriever, lambda: _retrieve)
    monkeypatch.setattr(app_module, "_request_data_version", data_version)
    return factory, data_version, answerer


def test_query_stream_refuses_answer_review_without_an_answer_review_model(
    query_setup: tuple[Mock, Mock, ScriptedClient],
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """Refuse answer review before preparing the run when the answer-review model is blank."""

    monkeypatch.setenv("REVIEWER_MODEL", "")
    question = _POLICY_QUESTION.question
    response = TestClient(app).post(_PATH, json={"question": question, "answer_review": True}, headers=_HEADERS)

    _assert_unstreamed(response, 422)
    assert response.json() == {"detail": {"reason": "answer_review_not_configured"}}
    _assert_query_not_prepared(query_setup)
    _assert_refusal_log(caplog, "answer_review_not_configured", question)


@pytest.mark.parametrize("error_type", [ValueError, RuntimeError], ids=["settings", "client"])
def test_query_stream_refuses_answer_review_when_setup_fails(
    query_setup: tuple[Mock, Mock, ScriptedClient], error_type: type[Exception],
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """Reject broken answer review when requested and ignore its settings when off."""

    monkeypatch.setenv("REVIEWER_MODEL", "review-example")
    monkeypatch.setenv("REVIEWER_API_KEY", "" if error_type is ValueError else "review-key")
    build_reviewer = Mock(side_effect=RuntimeError("internal provider error"))
    monkeypatch.setattr(app_module, "build_llm_client", build_reviewer)
    route_settings = Mock(wraps=app_module.configured_reviewer_llm_settings)
    graph_settings = Mock(wraps=answer_module.configured_reviewer_llm_settings)
    monkeypatch.setattr(app_module, "configured_reviewer_llm_settings", route_settings)
    monkeypatch.setattr(answer_module, "configured_reviewer_llm_settings", graph_settings)
    client = TestClient(app)
    question = "When is payment due?"

    failed = client.post(_PATH, json={"question": question, "answer_review": True}, headers=_HEADERS)
    _assert_unstreamed(failed, 503)
    log = _unavailable_log(caplog, "answer_review_unavailable")
    assert log.error_type == error_type.__name__
    assert question not in caplog.text
    assert "internal provider error" not in failed.text + caplog.text
    _assert_query_not_prepared(query_setup)
    route_settings.assert_called_once()
    assert build_reviewer.call_count == (1 if error_type is RuntimeError else 0)

    route_settings.reset_mock()
    build_reviewer.reset_mock()
    response = client.post(_PATH, json={"question": question, "answer_review": False}, headers=_HEADERS)
    assert _review_on(_finished_lines(response)) is False
    assert len(query_setup[2].prompts) == 1
    route_settings.assert_not_called()
    graph_settings.assert_not_called()
    build_reviewer.assert_not_called()


def test_query_stream_question_length_limit(
    query_setup: tuple[Mock, Mock, ScriptedClient],
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """Count Unicode code points and spaces before setting up either model or reading the data version."""

    question = "  When is payment due? 📅 "
    client = TestClient(app)
    monkeypatch.setenv("QUESTION_MAX_CHARS", str(len(question) - 1))
    reviewer_factory = Mock()
    monkeypatch.setitem(app.dependency_overrides, app_module.get_reviewer_client_factory, lambda: reviewer_factory)

    too_long = client.post(_PATH, json={"question": question, "answer_review": True}, headers=_HEADERS)
    _assert_unstreamed(too_long, 422)
    assert too_long.json() == {"detail": {"reason": "question_too_long"}}
    reviewer_factory.assert_not_called()
    _assert_query_not_prepared(query_setup)
    _assert_refusal_log(caplog, "question_too_long", question)

    monkeypatch.setenv("QUESTION_MAX_CHARS", str(len(question)))
    response = client.post(_PATH, json={"question": question}, headers=_HEADERS)
    assert _finished_lines(response)[-1]["answer"]["text"] == "Payment is due in ten days."
    assert len(query_setup[2].prompts) == 1


def test_query_stream_invalid_question_length_limit(
    query_setup: tuple[Mock, Mock, ScriptedClient],
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """An invalid limit gets a warning and an HTTP error before the run is prepared."""

    monkeypatch.setenv("QUESTION_MAX_CHARS", "abc")
    response = TestClient(app).post(_PATH, json={"question": _POLICY_QUESTION.question}, headers=_HEADERS)

    _assert_unstreamed(response, 503)
    _unavailable_log(caplog, "invalid_question_max_chars")
    _assert_query_not_prepared(query_setup)


def test_query_stream_checks_key_and_rate_limit_before_question_length(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """A missing key or spent request budget takes priority over an overlong question."""

    monkeypatch.setenv("QUESTION_MAX_CHARS", "1")
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "1")
    client = TestClient(app)
    request = {"question": _POLICY_QUESTION.question, "answer_review": True}

    assert client.post(_PATH, json=request).status_code == 401
    assert client.post(_PATH, json=request, headers=_HEADERS).status_code == 422
    assert client.post(_PATH, json=request, headers=_HEADERS).status_code == 429
    _assert_refusal_log(caplog, "question_too_long", request["question"])


def _finished_lines(response: Response) -> list[dict]:
    assert response.status_code == 200
    lines = [json.loads(line) for line in response.text.splitlines()]
    assert lines[-1]["event"] == "run_finished"
    return lines


def _review_on(lines: list[dict]) -> bool:
    (review,) = (line for line in lines if line["event"] == "step_finished" and line["step"] == "review")
    return review["result"]["review_on"]


def _assert_unstreamed(response: Response, status: int) -> None:
    assert response.status_code == status
    assert response.headers["Content-Type"] == "application/json"
    assert "X-Request-Id" not in response.headers


def _assert_query_not_prepared(query_setup: tuple[Mock, Mock, ScriptedClient]) -> None:
    factory, data_version, answerer = query_setup
    factory.assert_not_called()
    data_version.assert_not_called()
    assert answerer.prompts == []


def _assert_refusal_log(caplog: pytest.LogCaptureFixture, reason: str, question: str) -> None:
    (log,) = [
        row for row in caplog.records
        if row.name == "deploydesk.app" and row.message == "http_query_refused"
    ]
    assert (log.levelno, log.reason) == (logging.INFO, reason)
    assert question not in str(vars(log))


def _unavailable_log(caplog: pytest.LogCaptureFixture, reason: str) -> logging.LogRecord:
    (log,) = [
        row for row in caplog.records
        if row.name == "deploydesk.app" and row.message == "http_query_unavailable"
    ]
    assert (log.levelno, log.reason) == (logging.WARNING, reason)
    return log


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


def test_query_stream_ticket_request_kept_nowhere(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, no_ticket_database: Mock,
) -> None:
    """Show a live ticket request in the stream without opening a database or calling a model."""

    monkeypatch.setenv("TICKET_REQUEST_STORE", "none")
    monkeypatch.delitem(app.dependency_overrides, app_module.get_proposal_store)
    model_factory = Mock(side_effect=AssertionError("Unexpected answer model client"))
    monkeypatch.setitem(app.dependency_overrides, app_module.get_llm_client_factory, lambda: model_factory)
    caplog.set_level(logging.INFO, logger="deploydesk.answer")
    client = TestClient(app)
    request = {"question": _TICKET_QUESTION.question}

    streamed = client.post(_PATH, json=request, headers=_HEADERS)
    buffered = client.post("/query", json=request, headers=_HEADERS)

    assert streamed.status_code == buffered.status_code == 200
    *events, last = map(json.loads, streamed.text.splitlines())
    (gate,) = [row for row in events if row["event"] == "step_finished" and row["step"] == "read"]
    assert gate["result"]["ticket_request"] == {
        "action": "ticket_create",
        "details": {"request": _TICKET_QUESTION.question, "customer_id": "cus_acme"},
    }
    assert [row["arrow"] for row in events if row["event"] == "arrow_taken"] == ["read-ticket"]
    assert [row["step"] for row in events if row["event"] == "step_started"] == ["read", "ticket"]
    (ticket,) = [row for row in events if row["event"] == "step_finished" and row["step"] == "ticket"]
    assert ticket["result"]["ticket_request"] == gate["result"]["ticket_request"]
    assert last["event"] == "run_finished"
    assert last["answer"]["text"] == (
        "DeployDesk wrote a ticket request for a billing specialist. "
        "This service keeps no ticket requests, because it is for demonstration only. "
        "No account change has been made."
    )
    assert last["answer"]["proposal_id"] is None
    assert last["answer"]["needs_escalation"] is True
    assert last["trace"]["escalation_reason"] == "gate"
    assert buffered.json() == last["answer"]
    logs = [row for row in caplog.records if row.name == "deploydesk.answer" and row.message == "answer_escalated"]
    assert [row.reason for row in logs] == ["state_changing_request", "state_changing_request"]
    assert all("proposal_id" not in vars(row) for row in logs)
    no_ticket_database.assert_not_called()
    model_factory.assert_not_called()


@pytest.mark.parametrize("path", ["/query", _PATH])
def test_query_invalid_ticket_request_store_returns_503(
    path: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """Reject an unknown store setting before either query route starts answering."""

    monkeypatch.setenv("TICKET_REQUEST_STORE", "mongo")
    monkeypatch.delitem(app.dependency_overrides, app_module.get_proposal_store)

    response = TestClient(app).post(path, json={"question": _TICKET_QUESTION.question}, headers=_HEADERS)

    assert response.status_code == 503
    assert response.json() == {"detail": "TICKET_REQUEST_STORE must be one of: postgres, none"}
    _unavailable_log(caplog, "invalid_ticket_request_store")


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
