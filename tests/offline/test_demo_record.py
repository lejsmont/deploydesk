"""Exercise the recording command with a fake checkout, Docker and answer model."""

from __future__ import annotations

import fcntl
import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path

import pytest
from src.demo_record import main

from deploydesk.config import LLMSettings
from deploydesk.offline import FROZEN_QUESTIONS_PATH, demo_record, demo_recording
from deploydesk.offline.demo_recording import DemoRecording, recording_content_issue
from deploydesk.prompting import ANSWER_PROMPT_FILES
from deploydesk.retrieval.store import IndexLoadRecord
from deploydesk.schema import (
    Answer,
    AnswerRun,
    AnswerTrace,
    ArrowTakenEvent,
    ModelCallTokens,
    RetrievalStep,
    RetrievedChunk,
    StepFinishedEvent,
    StepResult,
    StepStartedEvent,
    TraceToolCall,
)

_QUESTION = "test_recording"
_TEXT = "How does the annual billing plan work?"
_KEY = "sensitive-test-value"
_ERROR_MESSAGE = f"Unexpected provider reply from /app/details uses {_KEY}"
_LOG = Path("dev/demo-site/recording-runs.jsonl")
_PAGES = Path("dev/demo-site/page-only-questions.jsonl")
_RECORDING = Path("site/data/recordings") / f"{_QUESTION}.json"
_STAND_IN = Path("build/demo-recordings") / f"{_QUESTION}.json"
_INVOICE = {"invoice_id": "test-invoice", "status": "paid"}
_MODEL_ENV = {
    "DEPLOYDESK_LLM_MODEL": "billing-answer",
    "LLM_PROVIDER": "anthropic",
    "LLM_API_KEY": _KEY,
    "ANTHROPIC_API_KEY": "fallback-key",
    "LLM_BASE_URL": "https://answer.test.invalid",
    "LLM_MAX_OUTPUT_TOKENS": "701",
    "LLM_TRUNCATION_MAX_OUTPUT_TOKENS": "1501",
    "LLM_OUTPUT_TOKEN_PARAMETER": "max_output_tokens",
    "LLM_JSON_SCHEMA": "true",
    "LLM_EXTRA_PARAMS": '{"custom_answer": "setting"}',
    "LLM_TIMEOUT_SECONDS": "31",
    "LLM_CONNECT_TIMEOUT_SECONDS": "6",
    "LLM_MAX_RETRIES": "0",
    "REQUEST_DEADLINE_SECONDS": "121",
    "REVIEWER_MODEL": "billing-review",
    "REVIEWER_PROVIDER": "openai",
    "REVIEWER_API_KEY": "review-key",
    "REVIEWER_BASE_URL": "https://review.test.invalid",
    "REVIEWER_MAX_OUTPUT_TOKENS": "2001",
    "REVIEWER_OUTPUT_TOKEN_PARAMETER": "max_completion_tokens",
    "REVIEWER_EXTRA_PARAMS": '{"custom_review": "setting"}',
    "REVIEWER_MAX_CRITIQUE_CHARS": "4001",
}
_PG_SETTINGS = {
    "PGVECTOR_COMPOSE_PROJECT": "recording-db-project",
    "PGVECTOR_DATABASE_URL": "postgresql://host.test.invalid/db",
    "PGVECTOR_CONTAINER_DATABASE_URL": "postgresql://container.test.invalid/db",
}


def _answer(text: str = "The annual plan bills once per year.") -> Answer:
    return Answer(text=text, citations=[], needs_escalation=True)


def _events(question_id: str, *, with_review: bool, unknown: bool = False) -> list[demo_record.StepEvent]:
    """Include a repair and both kinds of model usage in the order the listener sees them."""

    return [
        StepFinishedEvent(question_id=question_id, sequence=1, at=1, step="draft", step_pass=1,
                          tokens=[ModelCallTokens(input_tokens=60, output_tokens=10)], result=StepResult()),
        ArrowTakenEvent(question_id=question_id, sequence=2, at=2, arrow="draft-check"),
        ArrowTakenEvent(question_id=question_id, sequence=3, at=3, arrow="check-repair"),
        StepFinishedEvent(question_id=question_id, sequence=4, at=4, step="check", step_pass=1,
                          tokens=[ModelCallTokens(input_tokens=15, output_tokens=5)], result=StepResult()),
        StepFinishedEvent(question_id=question_id, sequence=5, at=5, step="review", step_pass=1,
                          tokens=[ModelCallTokens(input_tokens=30, output_tokens=None if unknown else 8)]
                          if with_review else [], result=StepResult(review_on=with_review)),
        ArrowTakenEvent(question_id=question_id, sequence=6, at=6, arrow="no-time-left"),
    ]


@dataclass
class _Checkout:
    """Keep prepared Git and image results, plus the calls the command makes."""

    path: Path
    data_version: str
    index: IndexLoadRecord | None
    trace: AnswerTrace
    changes: str = ""
    commit: str = "recording-commit"
    image_details: str = "sha256:test-image linux arm64"
    fail_command: str = ""
    fail_stderr: str = _ERROR_MESSAGE
    answer: Answer = field(default_factory=_answer)
    unknown: bool = False
    interrupted: bool = False
    interrupt_step: str = ""
    image_stdout: str | None = None
    override_reply_version: bool = False
    override_reply_model: bool = False
    commands: list[list[str]] = field(default_factory=list)
    model_builds: list[str] = field(default_factory=list)
    runs: list[tuple[str, object]] = field(default_factory=list)
    sent: list[demo_record.StepEvent] = field(default_factory=list)
    requests: list[dict[str, object]] = field(default_factory=list)
    replies: list[dict[str, object]] = field(default_factory=list)

    def rows(self) -> list[dict[str, object]]:
        """Read the run log, or an empty list when the command wrote no log."""

        log = self.path / _LOG
        return [json.loads(row) for row in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _Checkout:
    """Run both command halves while faking Git, Docker and the model."""

    source = tmp_path / FROZEN_QUESTIONS_PATH
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps({
        "id": _QUESTION, "question": _TEXT, "category": "answerable", "expects_escalation": False,
    }) + "\n", encoding="utf-8")
    page = tmp_path / _PAGES
    page.parent.mkdir(parents=True)
    page.write_bytes((demo_record.PROJECT_ROOT / _PAGES).read_bytes())
    fixtures = tmp_path / "fixtures"
    fixtures.mkdir()
    (fixtures / "invoices.json").write_text(json.dumps([_INVOICE]), encoding="utf-8")
    hit = RetrievedChunk(doc_id="policy.md", chunk_id="policy.md::chunk-0", rank=1, score=0.03, text="Policy text.")
    trace = AnswerTrace(
        retrieved_chunk_ids=[hit.chunk_id], retrieval_steps=[RetrievalStep(query="Annual plans", hits=[hit])],
        tool_calls=[
            TraceToolCall(name="get_invoice", args={"invoice_id": _INVOICE["invoice_id"]}),
            TraceToolCall(name="get_invoice", args={"invoice_id": "missing-invoice"}, outcome="not_found"),
        ],
        final_decision="escalated", escalation_reason="model_chosen",
    )
    actual_version = demo_record.data_version()
    state = _Checkout(tmp_path, actual_version, IndexLoadRecord(
        load_name="chunk summaries", extra_file_sha256="summary-hash", embedding_model="bge-small",
        embedding_mode="local", vector_store="chroma", loaded_at=datetime.now(UTC),
        data_version=actual_version,
    ), trace)
    for name, value in (_MODEL_ENV | _PG_SETTINGS | {
        "QUESTION": _QUESTION, "STAND_IN": "", "AGAIN": "", "CONFIRM": "1",
        "LIVE_EVAL_INPUT_USD_PER_MTOK": "2", "LIVE_EVAL_OUTPUT_USD_PER_MTOK": "4",
        "REVIEWER_INPUT_USD_PER_MTOK": "7", "REVIEWER_OUTPUT_USD_PER_MTOK": "11",
        "API_KEY": "http-key",
    }).items():
        monkeypatch.setenv(name, value)

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        state.commands.append(command)
        assert kwargs["check"] and kwargs["capture_output"]
        assert kwargs["cwd"] == tmp_path
        operation = command[1]
        if operation == state.fail_command:
            raise subprocess.CalledProcessError(1, command, stderr=state.fail_stderr)
        match command[:2]:
            case ["git", "status"]:
                assert command[2:] == ["--porcelain", "-z", "--untracked-files=all"]
                output = state.changes
            case ["git", "rev-parse"]:
                output = state.commit + "\n"
            case ["docker", "build"]:
                assert command == ["docker", "build", "-t", "deploydesk", "."]
                output = "Built image"
            case ["docker", "compose"]:
                assert command[2:] == [
                    "--project-name", _PG_SETTINGS["PGVECTOR_COMPOSE_PROJECT"], "up", "--detach", "--wait", "db",
                ]
                output = "PostgreSQL is ready"
            case ["docker", "image"]:
                assert command[2:] == ["inspect", "--format", "{{.Id}} {{.Os}} {{.Architecture}}", "deploydesk"]
                output = state.image_details
            case ["docker", "run"]:
                assert command[-5:] == ["sha256:test-image", "python", "-m", "src.demo_record", "--image-run"]
                assert command[2:6] == ["--rm", "-i", "--network", "recording-db-project_default"]
                assert isinstance(kwargs["input"], str)
                assert isinstance(kwargs["env"], dict)
                assert kwargs["env"]["DATABASE_URL"] == _PG_SETTINGS["PGVECTOR_CONTAINER_DATABASE_URL"]
                state.requests.append(json.loads(kwargs["input"]))
                if state.image_stdout is not None:
                    return subprocess.CompletedProcess(command, 0, state.image_stdout, "")
                stdout, stderr = io.StringIO(), io.StringIO()
                with monkeypatch.context() as image, redirect_stdout(stdout), redirect_stderr(stderr):
                    image.setattr(sys, "stdin", io.StringIO(kwargs["input"]))
                    assert main(["--image-run"]) == 0
                output = stdout.getvalue()
                reply = json.loads(output)
                state.replies.append(reply)
                if state.override_reply_version:
                    reply["data_version"] = "unexpected-version"
                    output = json.dumps(reply)
                if state.override_reply_model:
                    reply["answer_model"] = {"provider": "anthropic", "name": "another-model"}
                    output = json.dumps(reply)
            case [_, "-m"]:
                assert command == [sys.executable, "-m", "src.governance"]
                assert isinstance(kwargs["env"], dict)
                assert kwargs["env"]["DATABASE_URL"] == _PG_SETTINGS["PGVECTOR_DATABASE_URL"]
                output = "Governance schema is ready."
            case _:
                pytest.fail(f"Unexpected command: {command!r}")
        return subprocess.CompletedProcess(command, 0, output, "")

    def build(settings: LLMSettings) -> object:
        state.model_builds.append(settings.model)
        return object()

    def answer(question: str, *, client: object, listener: tuple, **kwargs: object) -> object:
        assert not kwargs, "The recorder must use the normal search and ticket request store."
        state.runs.append((question, client))
        print("Library output must stay out of the JSON.")
        question_id, send = listener
        state.sent = _events(question_id, with_review=bool(os.environ.get("REVIEWER_MODEL")), unknown=state.unknown)
        if state.interrupted:
            state.sent = state.sent[:2]
            if state.interrupt_step:
                state.sent.append(StepStartedEvent(question_id=question_id, sequence=3, at=3,
                                                   step=state.interrupt_step, step_pass=1))
        for event in state.sent:
            send(event)
        if state.interrupted:
            raise RuntimeError(_ERROR_MESSAGE)
        return AnswerRun(answer=state.answer, trace=state.trace)

    monkeypatch.setattr(demo_record, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(demo_record, "DEFAULT_FIXTURES_DIR", fixtures)
    monkeypatch.setattr(demo_record, "load_local_env", lambda: set())
    monkeypatch.setattr(demo_record, "data_version", lambda: state.data_version)
    monkeypatch.setattr(demo_record, "read_index_load_record", lambda _path: state.index)
    monkeypatch.setattr(demo_record, "build_llm_client", build)
    monkeypatch.setattr(demo_record, "answer_with_trace", answer)
    monkeypatch.setattr(demo_record.subprocess, "run", run)
    return state


@pytest.mark.parametrize("kind", ["unknown", "duplicate", "invalid"])
def test_question_errors_stop_before_git(checkout: _Checkout, monkeypatch, capsys, kind: str) -> None:
    """Every question comes from a readable file and its id occurs once."""

    if kind == "unknown":
        monkeypatch.setenv("QUESTION", "missing")
        message = "does not match a question"
    else:
        content = json.dumps({"id": _QUESTION, "question": _TEXT}) if kind == "duplicate" else "{"
        (checkout.path / _PAGES).write_text(content, encoding="utf-8")
        message = "matches more than one question" if kind == "duplicate" else "Could not read the question files"
    assert main([]) == 2
    assert message in capsys.readouterr().err
    assert checkout.commands == checkout.model_builds == checkout.runs == checkout.rows() == []


@pytest.mark.parametrize("changes", [
    " M src/deploydesk/schema.py\0",
    "?? site/data/recordings-other/file.json\0",
    "?? dev/demo-site/recording-runs.jsonl.backup\0",
    "R  site/data/recordings/file.json\0scratch file.json\0",
    "R  scratch file.json\0site/data/recordings/file.json\0",
    "C  site/data/recordings/file.json\0scratch file.json\0",
])
def test_modified_tree_refuses_before_docker(checkout: _Checkout, capsys, changes: str) -> None:
    """Neither a similar path nor the other side of a rename escapes the clean-tree check."""

    checkout.changes = changes
    assert main([]) == 2
    assert "Commit the checkout's changes before recording." in capsys.readouterr().err
    assert [command[0] for command in checkout.commands] == ["git"]
    assert checkout.model_builds == checkout.runs == checkout.rows() == []
    assert not (checkout.path / _RECORDING).exists()


def test_preview_ignores_only_recording_outputs(checkout: _Checkout, monkeypatch, capsys) -> None:
    """A second question can be previewed while the first question's outputs differ from Git."""

    checkout.changes = (
        " M dev/demo-site/recording-runs.jsonl\0"
        "?? site/data/recordings/untracked question.json\0"
        "R  site/data/recordings/new.json\0site/data/recordings/old.json\0"
    )
    monkeypatch.setenv("CONFIRM", "true")

    assert main([]) == 0

    assert capsys.readouterr().out.splitlines() == [
        f"Question id: {_QUESTION}", f"Question: {_TEXT}", "Answer model: anthropic/billing-answer",
        "Answer review: on (billing-review)", "Commit: recording-commit",
        f"Recording file: {_RECORDING}",
        "Answer model prices (USD per million tokens): input $2, output $4.",
        "Answer-review model prices (USD per million tokens): input $7, output $11.",
        "Estimated cost (average, not a limit): $0.0491.", "Set CONFIRM=1 to run this recording.",
    ]
    assert [command[0] for command in checkout.commands] == ["git", "git"]
    assert checkout.model_builds == checkout.runs == checkout.rows() == []


def test_preview_reads_dotenv_before_model_settings(checkout: _Checkout, monkeypatch, capsys) -> None:
    """Prices provided by the local environment file count in a real preview."""

    monkeypatch.setenv("CONFIRM", "")
    monkeypatch.setenv("REVIEWER_MODEL", "")
    monkeypatch.delenv("LIVE_EVAL_INPUT_USD_PER_MTOK")

    def load() -> set[str]:
        monkeypatch.setenv("LIVE_EVAL_INPUT_USD_PER_MTOK", "5")
        monkeypatch.setenv("CONFIRM", "1")
        return {"LIVE_EVAL_INPUT_USD_PER_MTOK", "CONFIRM"}

    monkeypatch.setattr(demo_record, "load_local_env", load)
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "Answer review: off" in out
    assert "Answer model prices (USD per million tokens): input $5, output $4." in out
    assert "Estimated cost (average, not a limit): $0.0268." in out
    assert checkout.runs == []


@pytest.mark.parametrize("name", [
    "DEPLOYDESK_LLM_MODEL", "LIVE_EVAL_INPUT_USD_PER_MTOK", "LIVE_EVAL_OUTPUT_USD_PER_MTOK",
    "REVIEWER_API_KEY", "REVIEWER_INPUT_USD_PER_MTOK", "REVIEWER_OUTPUT_USD_PER_MTOK",
])
def test_missing_real_setting_refuses_before_docker(checkout: _Checkout, monkeypatch, capsys, name: str) -> None:
    """Blank model settings and either missing price must stop the real command."""

    monkeypatch.setenv(name, "")
    assert main([]) == 2
    assert name in capsys.readouterr().err
    assert all(command[0] == "git" for command in checkout.commands)
    assert checkout.runs == checkout.model_builds == checkout.rows() == []


@pytest.mark.parametrize(("operation", "message"), [
    ("status", "Could not check the checkout for changes"),
    ("rev-parse", "Could not read a commit for this checkout"),
    ("-m", "Could not create the ticket request tables"),
    ("image", "Could not read the Docker image id and platform"),
])
def test_failed_prerequisite_refuses_without_process_output(
    checkout: _Checkout, capsys, operation: str, message: str,
) -> None:
    """Command errors report the failed step while keeping stderr and database URLs private."""

    checkout.fail_command = operation
    if operation == "-m":
        checkout.fail_stderr = f"Could not connect to {_PG_SETTINGS['PGVECTOR_DATABASE_URL']}."
    assert main([]) == 2
    assert capsys.readouterr().err == f"Recording stopped. {message}.\n"
    assert checkout.requests == checkout.model_builds == checkout.runs == checkout.rows() == []


@pytest.mark.parametrize(("operation", "stderr", "refusal"), [
    ("build", "Cannot connect to the Docker daemon.\nIs Docker running?\n", "Could not build the Docker image."),
    ("compose", "The db container did not start.", "Could not start PostgreSQL."),
])
def test_failed_docker_setup_prints_stderr_before_refusal(
    checkout: _Checkout, capsys: pytest.CaptureFixture[str], operation: str, stderr: str, refusal: str,
) -> None:
    """Show what Docker reported before telling the person which setup step stopped."""

    checkout.fail_command = operation
    checkout.fail_stderr = stderr

    assert main([]) == 2

    output = capsys.readouterr()
    assert output.err.splitlines() == [*stderr.splitlines(), f"Recording stopped. {refusal}"]
    assert stderr.strip() not in output.out
    assert checkout.requests == checkout.model_builds == checkout.runs == checkout.rows() == []


@pytest.mark.parametrize(("field", "value", "message"), [
    ("commit", "", "Could not read a commit for this checkout."),
    ("image_details", "sha256:test-image linux", "Could not read the Docker image id and platform."),
])
def test_incomplete_command_output_refuses_before_answering(
    checkout: _Checkout, capsys: pytest.CaptureFixture[str], field: str, value: str, message: str,
) -> None:
    """A completed setup command must return the commit and all three image details."""

    setattr(checkout, field, value)
    assert main([]) == 2
    assert capsys.readouterr().err == f"Recording stopped. {message}\n"
    assert checkout.requests == checkout.model_builds == checkout.runs == checkout.rows() == []


@pytest.mark.parametrize("name", sorted(_PG_SETTINGS))
def test_confirmed_run_requires_compose_settings(
    checkout: _Checkout, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], name: str,
) -> None:
    """A missing database setting stops before the build or any database connection."""

    monkeypatch.setenv(name, "")
    assert main([]) == 2
    assert f"{name} is required" in capsys.readouterr().err
    assert [command[0] for command in checkout.commands] == ["git", "git"]
    assert checkout.rows() == []


@pytest.mark.parametrize(("reader", "message"), [
    ("load_local_env", "Could not read the local environment file."),
    ("data_version", "Could not read the checkout's data version."),
    ("recording_content_issue", "Could not read DeployDesk's prompt files."),
])
def test_unreadable_local_inputs_refuse_without_a_path(
    checkout: _Checkout, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    reader: str, message: str,
) -> None:
    """Show the reader that failed without printing details from the host error."""

    def unreadable(*_args: object) -> None:
        raise PermissionError(_ERROR_MESSAGE)

    monkeypatch.setattr(demo_record, reader, unreadable)
    if reader == "recording_content_issue":
        monkeypatch.setenv("AGAIN", "A new run was approved.")
    assert main([]) == 2
    assert capsys.readouterr().err == f"Recording stopped. {message}\n"
    assert [command[0] for command in checkout.commands] == ["git", "git"]
    assert checkout.rows() == []


@pytest.mark.parametrize("kind", ["stale_index", "missing_index", "different_data", "missing_host_data"])
def test_index_checks_stop_before_answering(checkout: _Checkout, capsys, kind: str) -> None:
    """Require agreement between the index, the image's files and the host's files."""

    if kind == "stale_index":
        assert checkout.index is not None
        checkout.index.data_version = "stale-version"
    if kind == "missing_index":
        checkout.index = None
    if kind == "different_data":
        checkout.data_version = "stale-version"
    if kind == "missing_host_data":
        checkout.data_version = ""

    assert main([]) == 2

    err = capsys.readouterr().err
    if kind in ("stale_index", "missing_index"):
        assert "search index was not loaded from its current files" in err
    elif kind == "different_data":
        assert "data version differs from the checkout's data version" in err
        assert checkout.requests[0]["expected_data_version"] == checkout.data_version
    else:
        assert "Could not read the checkout's data version." in err
        assert checkout.requests == []
    assert checkout.model_builds == checkout.runs == checkout.rows() == []
    assert not (checkout.path / _RECORDING).exists()


def test_host_rejects_a_success_reply_with_the_wrong_version(checkout: _Checkout, capsys) -> None:
    """Even a worker claiming success must return the version the host checked."""

    checkout.override_reply_version = True
    assert main([]) == 2
    assert "data version differs from the checkout's data version" in capsys.readouterr().err
    assert checkout.rows() == []
    assert not (checkout.path / _RECORDING).exists()


def test_host_does_not_apply_prices_to_an_unexpected_model(
    checkout: _Checkout, capsys: pytest.CaptureFixture[str],
) -> None:
    """A reply with a different model must not be saved or billed at the selected model's prices."""

    checkout.override_reply_model = True
    assert main([]) == 1
    [row] = checkout.rows()
    assert row["outcome"] == "did_not_finish"
    assert row["error_type"] == "ImageModelMismatch"
    assert row["cost_usd"] is None
    assert "Recording did not finish (ImageModelMismatch)." in capsys.readouterr().err
    assert not (checkout.path / _RECORDING).exists()


def test_recording_round_trips_and_docker_receives_only_setting_names(checkout: _Checkout, capsys) -> None:
    """Save the answer, trace, look-ups, ordered events and run details sent by the image."""

    assert main([]) == 0

    assert [command[1] for command in checkout.commands] == [
        "status", "rev-parse", "build", "compose", "-m", "image", "run",
    ]
    docker_args = checkout.commands[-1]
    passed = {name for flag, name in zip(docker_args, docker_args[1:], strict=False) if flag == "-e"}
    assert passed == set(_MODEL_ENV) | {"DATABASE_URL", "VECTOR_STORE", "EMBEDDINGS"}
    for name, value in _MODEL_ENV.items():
        assert f"{name}={value}" not in docker_args and value not in docker_args
    for command in checkout.commands:
        assert all(_KEY not in arg and "postgresql://" not in arg for arg in command)
    assert checkout.requests[0]["answer_key"] is None
    assert checkout.model_builds == ["billing-answer"]
    text = (checkout.path / _RECORDING).read_text(encoding="utf-8")
    raw = json.loads(text)
    recording = DemoRecording.model_validate_json(text)
    assert list(raw) == ["header", "question", "events", "answer", "trace", "tool_evidence"]
    assert raw["events"] == [event.model_dump(mode="json", by_alias=True) for event in checkout.sent]
    assert recording.events == checkout.sent
    assert recording.answer == checkout.answer
    assert recording.trace == checkout.trace
    assert raw["trace"] == checkout.replies[0]["trace"]
    assert raw["tool_evidence"] == checkout.replies[0]["tool_evidence"] == [
        {"name": "get_invoice", "args": {"invoice_id": _INVOICE["invoice_id"]}, "outcome": "ok", "data": _INVOICE},
        {"name": "get_invoice", "args": {"invoice_id": "missing-invoice"}, "outcome": "not_found"},
    ]
    assert recording.header.machine.model_dump() == {
        "image_id": "sha256:test-image", "os": "linux", "architecture": "arm64",
    }
    assert recording.header.data_version == checkout.data_version
    assert recording.header.prompt_version == demo_record.prompt_version()
    assert recording.header.run_at.tzinfo == UTC
    assert raw["header"]["answer_prices"] == {"input": 2.0, "output": 4.0}
    assert raw["header"]["review_prices"] == {"input": 7.0, "output": 11.0}
    assert raw["header"]["answer_model"] == {"provider": "anthropic", "name": "billing-answer"}
    assert raw["header"]["review_model"] == "billing-review"
    [row] = checkout.rows()
    assert row == {
        "question_id": _QUESTION, "run_at": raw["header"]["run_at"], "commit": "recording-commit",
        "image_id": "sha256:test-image", "answer_model": raw["header"]["answer_model"], "review_on": True,
        "outcome": "saved", "error_type": None, "recording_path": _RECORDING.as_posix(),
        "arrows": ["draft-check", "check-repair", "no-time-left"],
        "cost_usd": pytest.approx((60 * 2 + 10 * 4 + 15 * 2 + 5 * 4 + 30 * 7 + 8 * 11) / 1_000_000),
        "again": None,
    }
    assert capsys.readouterr().out.splitlines()[-3:] == [
        f"Recording saved: {_RECORDING}", "Cost (USD): $0.000508",
        "Arrows taken: draft-check, check-repair, no-time-left",
    ]


def test_another_recording_command_cannot_spend_at_the_same_time(checkout: _Checkout, capsys) -> None:
    """A second command stops while the first could be saving a recording or adding a run row."""

    with (checkout.path / FROZEN_QUESTIONS_PATH).open("rb") as input_file:
        fcntl.flock(input_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert main([]) == 2
    assert "Another recording command is running" in capsys.readouterr().err
    assert checkout.runs == checkout.rows() == []


@pytest.mark.parametrize("exists", [True, False])
def test_second_real_run_requires_reason_and_appends_its_row(
    checkout: _Checkout, monkeypatch, capsys, exists: bool,
) -> None:
    """Either output blocks a repeat, and a reason lets a second run replace the recording."""

    assert main([]) == 0
    original_log = (checkout.path / _LOG).read_text(encoding="utf-8")
    recording = checkout.path / _RECORDING
    if not exists:
        recording.unlink()
    else:
        # why: Prove the recording by itself is enough to stop a run.
        (checkout.path / _LOG).unlink()
    monkeypatch.setenv("AGAIN", "  ")
    assert main([]) == 2
    assert "already has a recording or run log entry" in capsys.readouterr().err
    assert len(checkout.runs) == 1
    (checkout.path / _LOG).write_text(original_log, encoding="utf-8")
    monkeypatch.setenv("AGAIN", "The first run missed the path.")
    checkout.answer = _answer("The subscription renews yearly.")

    assert main([]) == 0

    assert len(checkout.runs) == 2
    assert (checkout.path / _LOG).read_text(encoding="utf-8").startswith(original_log)
    assert [row["again"] for row in checkout.rows()] == [None, "The first run missed the path."]
    assert DemoRecording.model_validate_json(recording.read_text(encoding="utf-8")).answer == checkout.answer


def test_unsafe_again_reason_stops_before_docker(checkout: _Checkout, monkeypatch, capsys) -> None:
    """An operator reason must be safe to write to the run log."""

    monkeypatch.setenv("AGAIN", _KEY)
    assert main([]) == 2
    assert "AGAIN must contain a reason safe to put in the run log." in capsys.readouterr().err
    assert checkout.requests == checkout.rows() == []


def test_invalid_run_log_prevents_an_unconfirmed_repeat(
    checkout: _Checkout, capsys: pytest.CaptureFixture[str],
) -> None:
    """If the log cannot be read, the command cannot tell if the requested run is a repeat."""

    log_path = checkout.path / _LOG
    log_path.write_text(_ERROR_MESSAGE, encoding="utf-8")
    assert main([]) == 2
    assert capsys.readouterr().err == "Recording stopped. Could not read the recording run log.\n"
    assert checkout.requests == checkout.model_builds == checkout.runs == []
    assert log_path.read_text(encoding="utf-8") == _ERROR_MESSAGE


def test_recording_write_failure_removes_file_and_logs_cost(checkout: _Checkout, monkeypatch) -> None:
    """A partial recording must disappear even though the model calls cost money."""
    recording = checkout.path / _RECORDING
    original_open = Path.open

    def open_file(path, *args, **kwargs):
        stream = original_open(path, *args, **kwargs)
        if path == recording:
            def fail_write(text):
                assert recording.exists()
                raise OSError("disk full")

            stream.write = fail_write
        return stream

    monkeypatch.setattr(Path, "open", open_file)
    assert main([]) == 1
    assert not recording.exists()
    [row] = checkout.rows()
    assert row["outcome"] == "did_not_finish"
    assert row["error_type"] == "OSError"
    assert row["cost_usd"] == pytest.approx(0.000508)


def test_run_log_write_failure_keeps_the_finished_recording(
    checkout: _Checkout, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Keep a recording already paid for and report that its run row could not be saved."""

    (checkout.path / _LOG).mkdir()
    monkeypatch.setenv("AGAIN", "The earlier run missed the path.")
    assert main([]) == 1
    assert capsys.readouterr().err == "Could not add a row to the recording run log.\n"
    assert DemoRecording.model_validate_json((checkout.path / _RECORDING).read_bytes()).answer == checkout.answer


@pytest.mark.parametrize(("step", "cost"), [("", 0.00016), ("review", None), ("search", 0.00016)])
def test_interrupted_run_logs_events_and_type_without_message(
    checkout: _Checkout, capsys, step: str, cost: float | None,
) -> None:
    """A failed run retains arrows and known costs without copying the exception's text."""

    checkout.interrupted = True
    checkout.interrupt_step = step
    assert main([]) == 1
    assert checkout.replies[0]["error_type"] == "RuntimeError"
    assert checkout.replies[0]["events"] == [event.model_dump(mode="json", by_alias=True) for event in checkout.sent]
    assert set(checkout.replies[0]) == {"outcome", "error_type", "events"}
    [row] = checkout.rows()
    assert row["outcome"] == "did_not_finish"
    assert row["error_type"] == "RuntimeError"
    assert row["recording_path"] is None
    assert row["arrows"] == ["draft-check"]
    assert row["cost_usd"] == (pytest.approx(cost) if cost is not None else None)
    assert not (checkout.path / _RECORDING).exists()
    assert _ERROR_MESSAGE not in (checkout.path / _LOG).read_text(encoding="utf-8")
    assert capsys.readouterr().err == "Recording did not finish (RuntimeError).\n"


@pytest.mark.parametrize("invalid_json", [True, False])
def test_missing_image_reply_logs_unknown_cost(checkout: _Checkout, capsys, invalid_json: bool) -> None:
    """A broken Docker run or a malformed reply has no events from which to calculate cost."""

    if invalid_json:
        checkout.image_stdout = _ERROR_MESSAGE
    else:
        checkout.fail_command = "run"
    assert main([]) == 1
    [row] = checkout.rows()
    assert row["outcome"] == "did_not_finish"
    assert row["error_type"] == ("ValidationError" if invalid_json else "CalledProcessError")
    assert row["cost_usd"] is None
    output = capsys.readouterr()
    assert _ERROR_MESSAGE not in output.err
    assert "Cost (USD): unknown" in output.out


def test_unknown_tokens_make_the_total_unknown(checkout: _Checkout, capsys) -> None:
    """A missing count in one call rules out a cost even if all other calls have usage."""

    checkout.unknown = True
    assert main([]) == 0
    assert checkout.rows()[0]["cost_usd"] is None
    assert "Cost (USD): unknown" in capsys.readouterr().out


def test_missing_tool_evidence_prevents_a_recording(checkout: _Checkout, capsys) -> None:
    """A successful look-up without a matching fixture stops the recording."""

    (checkout.path / "fixtures" / "invoices.json").write_text("[]", encoding="utf-8")

    assert main([]) == 1

    [row] = checkout.rows()
    assert row["outcome"] == "did_not_finish"
    assert row["error_type"] == "ValueError"
    assert not (checkout.path / _RECORDING).exists()
    assert capsys.readouterr().err == "Recording did not finish (ValueError).\n"


def test_stand_in_requires_confirmation_and_has_no_keys_or_prices(checkout: _Checkout, monkeypatch, capsys) -> None:
    """The stand-in previews for free and runs only when confirmed, despite real model settings."""

    monkeypatch.setenv("STAND_IN", "1")
    monkeypatch.setenv("CONFIRM", "")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("REVIEWER_API_KEY", "")
    monkeypatch.setenv("LIVE_EVAL_INPUT_USD_PER_MTOK", "")
    monkeypatch.setenv("REVIEWER_INPUT_USD_PER_MTOK", "")

    assert main([]) == 0
    assert "Answer model: stand-in answer model" in capsys.readouterr().out
    assert all(command[0] == "git" for command in checkout.commands)
    assert not (checkout.path / _STAND_IN).exists()
    # why: A real recording cannot prevent a stand-in run of the same question.
    real = checkout.path / _RECORDING
    real.parent.mkdir(parents=True)
    real.touch()
    monkeypatch.setenv("CONFIRM", "1")
    assert main([]) == 0
    assert checkout.rows() == checkout.model_builds == []
    assert isinstance(checkout.runs[0][1], demo_record.LabelBackedLLMClient)
    assert checkout.requests[0]["answer_key"]["id"] == _QUESTION
    docker_args = checkout.commands[-1]
    assert docker_args[6:-5] == ["-e", "DATABASE_URL", "-e", "VECTOR_STORE", "-e", "EMBEDDINGS"]
    recording = DemoRecording.model_validate_json((checkout.path / _STAND_IN).read_bytes())
    assert not recording.header.review_on
    assert recording.header.answer_prices is None
    assert recording.header.review_prices is None


def test_stand_in_replaces_its_recording_without_again(
    checkout: _Checkout, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Repeat a stand-in run freely and still require AGAIN for an existing real recording."""

    monkeypatch.delenv("AGAIN")
    monkeypatch.setenv("STAND_IN", "1")
    path = checkout.path / _STAND_IN
    assert main([]) == 0

    checkout.answer = _answer("The annual plan renews every year.")
    assert main([]) == 0
    assert len(checkout.runs) == 2
    assert DemoRecording.model_validate_json(path.read_bytes()).answer == checkout.answer
    assert checkout.rows() == []

    real_path = checkout.path / _RECORDING
    real_path.parent.mkdir(parents=True)
    original = b"previous real recording"
    real_path.write_bytes(original)
    monkeypatch.delenv("STAND_IN")

    assert main([]) == 2
    assert "already has a recording or run log entry" in capsys.readouterr().err
    assert len(checkout.runs) == 2
    assert real_path.read_bytes() == original
    assert checkout.rows() == []


def test_page_only_stand_in_reaches_the_real_look_up_without_a_model_call(
    checkout: _Checkout, monkeypatch,
) -> None:
    """A page-only question reaches the look-up with an empty answer key and answer review off."""

    from deploydesk.answer import answer_with_trace

    page = json.loads((checkout.path / _PAGES).read_text(encoding="utf-8"))
    monkeypatch.setenv("QUESTION", page["id"])
    monkeypatch.setenv("STAND_IN", "1")
    monkeypatch.setenv("REVIEWER_MODEL", "test-review")

    def without_review(*args, **kwargs):
        assert os.environ.get("REVIEWER_MODEL") is None
        return answer_with_trace(*args, **kwargs)

    monkeypatch.setattr(demo_record, "answer_with_trace", without_review)
    monkeypatch.setattr(
        demo_record.LabelBackedLLMClient, "generate", lambda *_a, **_kw: pytest.fail("The look-up called the model"),
    )

    assert main([]) == 0

    assert checkout.requests[0]["answer_key"] is None
    assert checkout.model_builds == checkout.rows() == []
    path = checkout.path / _STAND_IN.parent / f"{page['id']}.json"
    recording = DemoRecording.model_validate_json(path.read_bytes())
    assert recording.question.model_dump() == page
    assert recording.answer.needs_escalation
    assert recording.trace.escalation_reason == "tool_not_found"
    assert not any(event.step == "review" and event.result.review_on is True
                   for event in recording.events if isinstance(event, StepFinishedEvent))
    assert len(recording.tool_evidence) == 1
    assert recording.tool_evidence[0] == recording.trace.tool_calls[0].model_dump()
    assert [event.arrow for event in recording.events if isinstance(event, ArrowTakenEvent)] == [
        "read-plan", "plan-account", "account-plan", "plan-decline",
    ]


def _prompt_line() -> str:
    return files("deploydesk.prompts").joinpath(ANSWER_PROMPT_FILES[0]).read_text(encoding="utf-8").splitlines()[0]


@pytest.mark.parametrize("location", ["answer", "trace", "tool_evidence"])
@pytest.mark.parametrize(("kind", "message"), [
    ("key", "an API key"), ("home", "a path from a machine"), ("prompt", "text from DeployDesk's prompt files"),
])
def test_content_refusal_keeps_the_run_row_only(
    checkout: _Checkout, monkeypatch, capsys, location: str, kind: str, message: str,
) -> None:
    """Each kind of forbidden content must prevent the recording while keeping only run details."""

    # why: The generic /Users/ and /home/ checks must not be able to catch this path.
    monkeypatch.setattr(Path, "home", lambda: Path("/private/recording-user"))
    value = {"key": _KEY, "home": str(Path.home()) + "/example", "prompt": _prompt_line()}[kind]
    if location == "answer":
        checkout.answer = _answer(value)
    elif location == "trace":
        checkout.trace.retrieval_steps[0].query = value
    else:
        (checkout.path / "fixtures" / "invoices.json").write_text(
            json.dumps([{**_INVOICE, "note": value}]), encoding="utf-8",
        )

    assert main([]) == 1

    assert not (checkout.path / _RECORDING).exists()
    [row] = checkout.rows()
    assert row["outcome"] == "refused_by_check"
    assert row["recording_path"] is None
    assert value not in (checkout.path / _LOG).read_text(encoding="utf-8")
    assert f"Recording refused. The recording contains {message}." in capsys.readouterr().err


@pytest.mark.parametrize("name", ["LLM_API_KEY", "ANTHROPIC_API_KEY", "REVIEWER_API_KEY", "API_KEY"])
def test_content_check_reads_each_key_and_decodes_json_escapes(monkeypatch, name: str) -> None:
    """A key with a quote must still be detected inside JSON's escaped string."""

    key = 'fake-"quoted"-key'
    monkeypatch.setenv(name, key)
    assert recording_content_issue(json.dumps({"answer": {"text": key}})) == "The recording contains an API key."


@pytest.mark.parametrize("value", ["sk-ant-fixture", "/Users/name/x", "/home/name/x", "/app/src/file"])
def test_content_check_finds_provider_prefix_and_machine_paths(value: str) -> None:
    """The check finds copied values from other machines without access to their settings."""

    assert recording_content_issue(json.dumps({"nested": [value]})) is not None
    assert recording_content_issue(json.dumps({"text": "deploydesk-identifier and Context:"})) is None


def test_content_check_finds_the_checkout_path_outside_a_home_folder(monkeypatch) -> None:
    """The recorder must catch its absolute checkout path even outside a usual home folder."""

    path = Path("/private/demo-recording-checkout")
    monkeypatch.setattr(demo_recording, "PROJECT_ROOT", path)
    assert recording_content_issue(json.dumps({"text": str(path / "src")})) == (
        "The recording contains a path from a machine."
    )


def test_all_site_recordings_pass_the_content_check() -> None:
    """Check every recording in the site folder. The folder can be absent before the first run."""

    for path in (demo_record.PROJECT_ROOT / demo_record.RECORDINGS).rglob("*.json"):
        text = path.read_text(encoding="utf-8")
        assert recording_content_issue(text) is None, f"Recording contains excluded text: {path.name}"
        DemoRecording.model_validate_json(text)
