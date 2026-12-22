"""Send made-up questions through local clients and join their receipts to request logs."""

from __future__ import annotations

import importlib
import json
import logging
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from deploydesk import app as app_module
from deploydesk.config import LLMSettings
from deploydesk.offline.eval import load_adjudication_cases
from deploydesk.retrieve import Chunk
from prompt_loop import answer, read_logs
from prompt_loop.tests._commands import _make


@pytest.fixture
def runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Use two question-only rows, a temporary output folder, and a transport with no network."""
    send = importlib.import_module("prompt_loop.send")
    for name in ("SOURCE", "SET", "CONFIRM", "PROJECT", "SERVICE", "REGION"):
        monkeypatch.delenv(name, raising=False)
    for name, value in {"API_KEY": "synthetic-service-key", "LIVE_EVAL_INPUT_USD_PER_MTOK": "3",
                        "LIVE_EVAL_OUTPUT_USD_PER_MTOK": "15"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(send, "PROJECT_ROOT", tmp_path)
    directory = tmp_path / "results"
    monkeypatch.setattr(send, "DEFAULT_RESULTS_DIR", directory)
    path = tmp_path / "evals/datasets/questions.jsonl"
    path.parent.mkdir(parents=True)
    cases = [{"id": f"q{i}", "question": f"What is the renewal refund policy {i}?",
              "defect_class": f"policy{i}"} for i in range(2)]
    path.write_text("".join(json.dumps(case) + "\n" for case in cases))
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        """Assert that the receipt file exists before the first request finishes."""
        assert len(list(directory.glob("*-receipts.jsonl"))) == 1
        requests.append(request)
        return httpx.Response(200, headers={"X-Request-Id": f"r{len(requests)}"})

    real_client = send._client
    factory = Mock(side_effect=lambda source: httpx.Client(transport=httpx.MockTransport(respond)))
    monkeypatch.setattr(send, "_client", factory)
    command = Mock(side_effect=AssertionError("No real gcloud allowed"))
    monkeypatch.setattr(send.subprocess, "run", command)
    sleep = Mock()
    monkeypatch.setattr(send, "sleep", sleep)
    return SimpleNamespace(module=send, directory=directory, source=path, cases=cases,
                           requests=requests, factory=factory, command=command, sleep=sleep,
                           real_client=real_client,
                           argv=["--source", "docker", "--set", "questions", "--confirm", "1"])


def _receipts(runtime: SimpleNamespace) -> tuple[Path, list[dict]]:
    """Read the run's single receipts file in file order."""
    paths = list(runtime.directory.glob("*-receipts.jsonl"))
    assert len(paths) == 1
    return paths[0], [json.loads(line) for line in paths[0].read_text().splitlines()]


def _responses(runtime: SimpleNamespace, replies: list, monkeypatch) -> list[httpx.Request]:
    """Return fixed statuses or raise fixed connection errors without starting a service."""
    requests = []

    def respond(request):
        requests.append(request)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(runtime.module, "_client", lambda source: httpx.Client(transport=httpx.MockTransport(respond)))
    return requests


def test_estimate_sends_nothing_and_runs_no_gcloud(runtime, capsys) -> None:
    """Use imported token estimates and service pricing before any client or cloud command."""
    assert runtime.module.main(["--source", "cloudrun", "--set", "questions"]) == 0
    output = capsys.readouterr().out
    cost = 2 * (answer.ESTIMATED_INPUT_TOKENS * 3 + answer.ESTIMATED_OUTPUT_TOKENS * 15) / 1_000_000
    assert f"${cost:.4f}" in output and "2 questions" in output
    assert "service's own answer model" in output
    assert "4669 input and 873 output tokens" in output
    assert "No questions sent. Run with CONFIRM=1 to send them." in output
    runtime.factory.assert_not_called()
    runtime.command.assert_not_called()
    assert not runtime.directory.exists()


def test_success_saves_receipts_in_order_and_counts(runtime, capsys) -> None:
    """Record only receipt fields and send each question to Docker with the service key."""
    assert runtime.module.main(runtime.argv) == 0
    path, rows = _receipts(runtime)
    assert path.name.endswith("-questions-receipts.jsonl")
    assert rows == [{"case_id": case["id"], "defect_class": case["defect_class"],
                     "set": "questions", "source": "docker", "status": 200,
                     "request_id": f"r{i + 1}", "tries": 1}
                    for i, case in enumerate(runtime.cases)]
    for request, case in zip(runtime.requests, runtime.cases, strict=True):
        assert str(request.url) == "http://localhost:8080/query"
        assert request.headers["X-API-Key"] == "synthetic-service-key"
        assert json.loads(request.content) == {"question": case["question"]}
    output = capsys.readouterr().out
    assert "Answered: 2. Refused by the request budget: 0. Other statuses: 0." in output
    assert f"Receipts: {path}" in output


def test_budget_waits_retries_and_continues(runtime, monkeypatch, capsys) -> None:
    """Wait Retry-After seconds, save the final refusal, and still send the next question."""
    replies = [httpx.Response(429, headers={"Retry-After": "7"})
               for _ in range(runtime.module.MAX_RETRIES + 1)]
    replies.append(httpx.Response(200, headers={"X-Request-Id": "next"}))
    requests = _responses(runtime, replies, monkeypatch)
    assert runtime.module.main(runtime.argv) == 1
    _, rows = _receipts(runtime)
    assert [row["status"] for row in rows] == [429, 200]
    assert rows[0]["tries"] == runtime.module.MAX_RETRIES + 1
    assert rows[0]["request_id"] == ""
    assert [call.args for call in runtime.sleep.call_args_list] == [(7.0,)] * runtime.module.MAX_RETRIES
    assert len(requests) == runtime.module.MAX_RETRIES + 2
    assert "Answered: 1. Refused by the request budget: 1. Other statuses: 0." in capsys.readouterr().out


def test_budget_retry_can_succeed(runtime, monkeypatch) -> None:
    """Count both attempts when the service answers after one budget wait."""
    _responses(runtime, [httpx.Response(429, headers={"Retry-After": "2"}),
                         httpx.Response(200, headers={"X-Request-Id": "first"}),
                         httpx.Response(200, headers={"X-Request-Id": "second"})], monkeypatch)
    assert runtime.module.main(runtime.argv) == 0
    assert _receipts(runtime)[1][0]["tries"] == 2
    runtime.sleep.assert_called_once_with(2.0)


@pytest.mark.parametrize("reply,fix", [
    (httpx.Response(200), "X-Request-Id"), (httpx.Response(401), "API_KEY"),
    (httpx.Response(403), "gcloud auth login"),
    (httpx.ConnectError("synthetic-service-key"), "docker ps"),
    (httpx.ReadTimeout("synthetic-service-key"), "docker ps"),
])
@pytest.mark.parametrize("prior", [False, True])
def test_stop_names_fix_preserves_only_finished_receipts(runtime, monkeypatch, capsys, reply, fix, prior) -> None:
    """Stop immediately, remove an empty file, and keep earlier receipts with their path."""
    requests = _responses(runtime, ([httpx.Response(200, headers={"X-Request-Id": "prior"})] if prior else [])
                          + [reply], monkeypatch)
    assert runtime.module.main(runtime.argv) == 1
    assert len(requests) == (2 if prior else 1)
    output = capsys.readouterr().out
    assert fix in output and "synthetic-service-key" not in output
    if isinstance(reply, httpx.RequestError):
        assert "http://localhost:8080" in output
    if isinstance(reply, httpx.Response) and reply.status_code == 403:
        assert "permission" in output
    if prior:
        path, rows = _receipts(runtime)
        assert [row["request_id"] for row in rows] == ["prior"]
        assert f"Receipts: {path}" in output
    else:
        assert list(runtime.directory.glob("*.jsonl")) == []
        assert "Receipts:" not in output


def test_other_status_is_recorded_then_sending_continues(runtime, monkeypatch, capsys) -> None:
    """Record an unavailable response without pretending the whole run succeeded."""
    _responses(runtime, [httpx.Response(503), httpx.Response(200, headers={"X-Request-Id": "next"})], monkeypatch)
    assert runtime.module.main(runtime.argv) == 1
    assert [row["status"] for row in _receipts(runtime)[1]] == [503, 200]
    assert "Other statuses: 1." in capsys.readouterr().out


def test_missing_api_key_refuses_before_client_or_cloud(runtime, monkeypatch, capsys) -> None:
    """Name API_KEY and the settings check before attempting a request."""
    monkeypatch.delenv("API_KEY")
    assert runtime.module.main(runtime.argv) == 1
    output = capsys.readouterr().out
    assert "API_KEY" in output and "Run make loop-check to see every missing setting." in output
    runtime.factory.assert_not_called()
    runtime.command.assert_not_called()


def test_cloudrun_commands_address_headers_and_secrets(runtime, monkeypatch, capsys, caplog) -> None:
    """Resolve the service and token once after the estimate; keep both credentials out of output."""
    def command(argv, **kwargs):
        if runtime.command.call_count == 1:
            assert "Estimated answer cost:" in capsys.readouterr().out
        return subprocess.CompletedProcess(argv, 0, "https://desk.example\n" if "describe" in argv else "synthetic-token\n", "")

    runtime.command.side_effect = command
    caplog.set_level(logging.INFO)
    assert runtime.module.main(["--source", "cloudrun", "--set", "questions", "--confirm", "1"]) == 0
    assert [call.args[0] for call in runtime.command.call_args_list] == [
        ["gcloud", "run", "services", "describe", "deploydesk", "--project", "deploydesk",
         "--region", "europe-central2", "--format=value(status.url)"],
        ["gcloud", "auth", "print-identity-token"],
    ]
    for call in runtime.command.call_args_list:
        assert call.kwargs == {"capture_output": True, "text": True, "check": False}
    for request in runtime.requests:
        assert str(request.url) == "https://desk.example/query"
        assert request.headers["Authorization"] == "Bearer synthetic-token"
        assert request.headers["X-API-Key"] == "synthetic-service-key"
    path, rows = _receipts(runtime)
    assert all(row["source"] == "cloudrun" for row in rows)
    exposed = capsys.readouterr().out + caplog.text + path.read_text()
    assert "synthetic-token" not in exposed and "synthetic-service-key" not in exposed


@pytest.mark.parametrize("args,fix", [
    ([], "SOURCE"), (["--source", "other"], "SOURCE"),
    (["--source", "docker", "--set", "../questions"], "SET"),
    (["--source", "docker", "--set", "questions.jsonl"], "SET"),
    *[(["--source", "cloudrun", f"--{name}", value], name.upper())
      for name, value in [("service", "desk;id"), ("project", "--help"), ("region", "x;id")]],
    (["--source", "docker", "--unknown"], "SOURCE"),
])
def test_invalid_settings_refuse_in_one_line(runtime, capsys, args, fix) -> None:
    """Reject selectors, paths, names and unknown options before commands or requests."""
    assert runtime.module.main(args) == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1 and fix in lines[0]
    runtime.factory.assert_not_called()
    runtime.command.assert_not_called()


def test_receipt_collision_stops_before_request(runtime, monkeypatch) -> None:
    """Refuse an existing UTC filename without sending any question twice."""
    clock = Mock()
    clock.now.return_value = datetime(2026, 10, 22, tzinfo=UTC)
    monkeypatch.setattr(runtime.module, "datetime", clock)
    assert runtime.module.main(runtime.argv) == 0
    path, _ = _receipts(runtime)
    before = path.read_bytes()
    runtime.requests.clear()
    with pytest.raises(FileExistsError):
        runtime.module.main(runtime.argv)
    assert not runtime.requests and path.read_bytes() == before
    assert path.name == "2026-10-22T000000.000000Z-questions-receipts.jsonl"


def test_app_receipts_join_captured_logs_to_question_ids(runtime, monkeypatch, caplog) -> None:
    """Exercise the real HTTP app and log reader with a stand-in answer model."""
    monkeypatch.setenv("LOG_ANSWER_TEXT", "true")
    settings = LLMSettings("openai", "test-model", "model-key", None, 700, {})
    monkeypatch.setattr(app_module, "configured_answerer_llm_settings", lambda: settings)
    model = Mock()
    model.generate.return_value = json.dumps({"text": "Renewals are not refundable.",
                                             "citations": [{"doc_id": "policy.md", "chunk_id": "p1"}],
                                             "needs_escalation": False})
    monkeypatch.setattr(app_module, "build_llm_client", lambda settings: model)
    app_module.app.dependency_overrides[app_module.get_retriever] = lambda: Mock(return_value=[
        Chunk(doc_id="policy.md", chunk_id="p1", text="Renewals are not refundable.", score=0.5)])
    responses = []

    def record_response(response):
        responses.append(response)

    client = TestClient(app_module.app)
    client.event_hooks = {"response": [record_response]}
    monkeypatch.setattr(runtime.module, "_client", lambda source: client)
    caplog.set_level(logging.INFO, logger="deploydesk.obs")
    try:
        assert runtime.module.main(runtime.argv) == 0
    finally:
        app_module.app.dependency_overrides.clear()
    _, receipts = _receipts(runtime)
    assert [row["request_id"] for row in receipts] == [response.headers["X-Request-Id"] for response in responses]
    assert model.generate.call_count == 2
    text = "\n".join(record.message for record in caplog.records if record.name == "deploydesk.obs")
    monkeypatch.setattr(read_logs, "DEFAULT_RESULTS_DIR", runtime.directory)
    runtime.command.side_effect = None
    runtime.command.return_value = subprocess.CompletedProcess([], 0, text, "")
    assert read_logs.main(["--source", "docker"]) == 0
    saved = next(runtime.directory.glob("*-answers.jsonl"))
    rows = [json.loads(line) for line in saved.read_text().splitlines()]
    assert [(row["case_id"], row["defect_class"]) for row in rows] == [(case["id"], case["defect_class"]) for case in runtime.cases]


def test_make_unconfirmed_prints_estimate() -> None:
    """Run the Make entry with confirmation blank and no real service or local credentials."""
    result = _make("loop-send", "SOURCE=cloudrun", "SET=fresh_adjudication", "API_KEY=synthetic-service-key")
    assert result.returncode == 0, result.stderr
    assert "18 questions" in result.stdout and "Estimated answer cost:" in result.stdout
    assert "No questions sent. Run with CONFIRM=1 to send them." in result.stdout


@pytest.mark.parametrize("problem", ["missing", "empty", "invalid"])
def test_unreadable_question_set_refuses_before_sending(runtime, capsys, problem) -> None:
    """Name SET without constructing a client when its file cannot supply question rows."""
    if problem == "missing":
        runtime.source.unlink()
    else:
        runtime.source.write_text("" if problem == "empty" else "not JSON")
    assert runtime.module.main(runtime.argv) == 1
    assert "SET" in capsys.readouterr().out
    runtime.factory.assert_not_called()
    runtime.command.assert_not_called()


@pytest.mark.parametrize("name", ["LIVE_EVAL_INPUT_USD_PER_MTOK", "LIVE_EVAL_OUTPUT_USD_PER_MTOK"])
def test_missing_price_names_setting_before_sending(runtime, monkeypatch, capsys, name) -> None:
    """Both prices are required to estimate the service's answer cost."""
    monkeypatch.delenv(name)
    assert runtime.module.main(runtime.argv) == 1
    assert name in capsys.readouterr().out
    runtime.factory.assert_not_called()
    runtime.command.assert_not_called()


@pytest.mark.parametrize("failure", ["missing", "denied", "empty", "bad_address", "token"])
def test_cloud_failures_hide_command_output_and_send_nothing(runtime, capsys, caplog, failure) -> None:
    """Refuse cloud discovery or token failures without printing captured output."""
    args = ["--source", "cloudrun", "--set", "questions", "--confirm", "1"]
    if failure == "missing":
        runtime.command.side_effect = FileNotFoundError("synthetic-token")
    elif failure == "token":
        runtime.command.side_effect = [subprocess.CompletedProcess([], 0, "https://desk.example", ""),
                                       subprocess.CompletedProcess([], 1, "synthetic-token", "synthetic-service-key")]
    else:
        runtime.command.side_effect = None
        runtime.command.return_value = subprocess.CompletedProcess(
            [], 1 if failure == "denied" else 0,
            "" if failure == "empty" else "synthetic-token", "synthetic-service-key")
    assert runtime.module.main(args) == 1
    output = capsys.readouterr().out + caplog.text
    assert "gcloud" in output
    assert "synthetic-token" not in output and "synthetic-service-key" not in output
    runtime.factory.assert_not_called()
    assert not runtime.directory.exists()


@pytest.mark.parametrize("header", [None, "invalid", "-1", "nan"])
def test_budget_without_usable_wait_stops_without_retry(runtime, monkeypatch, capsys, header) -> None:
    """An invalid wait must not cause a tight loop or lose earlier completed receipts."""
    requests = _responses(runtime, [httpx.Response(429, headers={} if header is None else {"Retry-After": header})], monkeypatch)
    assert runtime.module.main(runtime.argv) == 1
    assert len(requests) == 1
    runtime.sleep.assert_not_called()
    assert "Retry-After" in capsys.readouterr().out
    assert not list(runtime.directory.glob("*.jsonl"))


def test_client_timeout_exceeds_service_limit(runtime) -> None:
    """Give the real client more than the service's 120 seconds to receive a response."""
    with runtime.real_client("docker") as client:
        assert client.timeout.read > 120


def test_make_missing_api_key_names_fix() -> None:
    """Exercise the Make path's API-key refusal with local-file loading redirected."""
    result = _make("loop-send", "SOURCE=docker", "SET=fresh_adjudication", "API_KEY=")
    assert result.returncode != 0
    assert "API_KEY" in result.stdout and "make loop-check" in result.stdout
    assert "Traceback" not in result.stderr


def test_make_without_set_estimates_fresh_adjudication_questions(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let Make choose fresh_adjudication and compare its estimate's count with that question file."""
    path = Path(__file__).resolve().parents[2] / "evals/datasets/fresh_adjudication.jsonl"
    count = len(load_adjudication_cases(path))
    monkeypatch.delenv("SET", raising=False)
    result = _make("loop-send", "SOURCE=docker", "API_KEY=synthetic-service-key")
    assert result.returncode == 0, result.stderr
    assert f"for {count} questions; the service's own answer model answers them." in result.stdout
    assert "No questions sent. Run with CONFIRM=1 to send them." in result.stdout


def test_docker_send_ignores_environment_proxies(runtime, monkeypatch):
    """Docker connects directly while Cloud Run retains the environment's proxy settings."""
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example:1234")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example:1234")
    monkeypatch.setenv("NO_PROXY", "")
    with runtime.real_client("docker") as docker, runtime.real_client("cloudrun") as cloud:
        assert docker.trust_env is False
        assert cloud.trust_env is True
        assert docker._transport_for_url(httpx.URL("http://localhost:8080")) is docker._transport
        assert cloud._transport_for_url(httpx.URL("https://desk.example")) is not cloud._transport


@pytest.mark.parametrize("address", ["http://desk.example", "https://user@desk.example", "https://desk.example/x",
                                     "https://desk.example?x=1", "https://desk.example#f", "https://"])
def test_bad_cloud_address_refuses_before_sending(runtime, capsys, address):
    """Refuse malformed or non-HTTPS service addresses before sending credentials."""
    runtime.command.side_effect = [subprocess.CompletedProcess([], 0, address, ""),
                                   subprocess.CompletedProcess([], 0, "synthetic-token", "")]
    assert runtime.module.main(["--source", "cloudrun", "--set", "questions", "--confirm", "1"]) == 1
    assert "gcloud returned no usable service address" in capsys.readouterr().out
    runtime.factory.assert_not_called()
    assert not runtime.requests
