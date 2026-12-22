"""Read captured request logs with stand-in commands and check every saved field."""

from __future__ import annotations

import importlib
import json
import subprocess
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from deploydesk.offline.judge import judge_saved_answer
from deploydesk.offline.review_sheet import _case
from deploydesk.schema import SavedAnswer
from prompt_loop.judge import load_answers, newest_file
from prompt_loop.tests._commands import _make
from prompt_loop.tests.judge_helpers import StandInJudge

FIXTURES = Path(__file__).parent / "fixtures"
TEXT_ON = (FIXTURES / "docker_logs_2026_10_21_text_on.txt").read_text()
TEXT_OFF = (FIXTURES / "docker_logs_2026_10_21_text_off.txt").read_text()


def _payloads(text: str = TEXT_ON) -> list[dict]:
    """Copy the captured JSON objects without changing either fixture's bytes."""
    return [json.loads(line) for line in text.splitlines() if line.startswith("{")]


@pytest.fixture
def runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Replace command execution and output storage; no real service is contacted."""
    for name in ("SOURCE", "CONTAINER", "PROJECT", "SERVICE", "SINCE"):
        monkeypatch.delenv(name, raising=False)
    module = importlib.import_module("prompt_loop.read_logs")
    directory = tmp_path / "results"
    monkeypatch.setattr(module, "DEFAULT_RESULTS_DIR", directory)
    command = Mock(return_value=subprocess.CompletedProcess([], 0, TEXT_ON, ""))
    monkeypatch.setattr(module.subprocess, "run", command)
    return SimpleNamespace(module=module, directory=directory, command=command)


def _saved(runtime: SimpleNamespace) -> list[SavedAnswer]:
    """Use the judge's file selection and reader, including its input checks."""
    return load_answers(newest_file(runtime.directory, "answers").read_bytes())


@pytest.mark.parametrize("old_log", [False, True], ids=["current-log", "old-log"])
def test_text_on_capture_saves_every_logged_field(runtime: SimpleNamespace, capsys, old_log: bool) -> None:
    """Keep the same three answers with or without the old log field and count the blank question."""
    originals = _payloads()
    if not old_log:
        for original in originals:
            original.pop("confidence")
        runtime.command.return_value.stdout = "\n".join(json.dumps(original) for original in originals)
    assert runtime.module.main(["--source", "docker"]) == 0
    answers = _saved(runtime)
    assert len(answers) == 3
    for saved, original in zip(answers, originals[:3], strict=True):
        assert saved.case_id == "log-" + original["request_id"]
        assert saved.source == "log" and saved.defect_class == "unlabeled"
        assert saved.runner == "product_live" and saved.service_revision == ""
        assert saved.question == original["question_text"]
        assert saved.answer.model_dump(exclude={"proposal_id"}) == {
            "text": original["answer_text"], "citations": original["citations"],
            "needs_escalation": original["escalated"],
        }
        trace = saved.trace.model_dump()
        for field in ("model_calls", "retrieved_chunk_ids", "act_observe_iterations",
                      "iteration_causes", "validation_verdicts", "review_skipped",
                      "review_failure_reason", "final_decision", "escalation_reason"):
            assert trace[field] == original[field], field
        assert trace["retrieval_steps"] == ([{"query": "", "hits": original["passages"]}]
                                             if original["passages"] else [])
        assert trace["reviews"] == [] and trace["deficiency"] is None
        assert trace["tool_calls"] == [{key: item[key] for key in ("name", "args", "outcome")}
                                       for item in original["tool_evidence"]]
        assert saved.tool_evidence == original["tool_evidence"]
        for token_field in ("input_tokens", "output_tokens"):
            assert getattr(saved.usage, token_field) == sum(
                call[token_field] for call in original["model_calls"].values())
        for field in ("latency_ms", "prompt_version", "answer_provider", "answer_model"):
            assert getattr(saved, field) == original[field]
    assert [answer.answer_model for answer in answers[:3]] == ["claude-sonnet-5-5"] * 3
    assert all(answer.question.strip() for answer in answers)
    path = newest_file(runtime.directory, "answers")
    assert path.name.endswith("-log-docker-answers.jsonl")
    lines = capsys.readouterr().out.splitlines()
    assert lines == ["Answers saved: 3.", f"Results: {path}",
                     "Skipped lines: without evidence 0, failed look-up join 0, answer review on 0, "
                     "blank question 1, unreadable 0. Repeated request ids dropped: 0."]


def test_captured_answers_reach_judge_and_review_page(runtime: SimpleNamespace) -> None:
    """Grade and display each answer using only its saved chunks and account records."""
    assert runtime.module.main(["--source", "docker"]) == 0
    answers = _saved(runtime)
    assert len(answers) == 3
    client = StandInJudge([False, False, False])
    for index, saved in enumerate(answers):
        verdict = judge_saved_answer(saved, opaque_id=str(index), client=client)
        assert verdict.status == "completed" and verdict.case_id == saved.case_id
        prompt = client.prompts[-1]
        for step in saved.trace.retrieval_steps:
            for hit in step.hits:
                # why: The renderer escapes markers in untrusted text before the model sees it.
                assert hit.text in prompt
        for record in saved.tool_evidence:
            assert json.dumps(record, sort_keys=True) in prompt
        row = _case(saved.model_dump(mode="json"))
        assert row["question"] == saved.question and row["tag"] == "unlabeled"
        assert row["tool_evidence"] == saved.tool_evidence
    assert len(client.prompts) == 3


@pytest.mark.parametrize("mixed", [False, True])
def test_text_off_capture_counts_missing_evidence(runtime: SimpleNamespace, capsys, mixed: bool) -> None:
    """Skip the setting-off line, print its count, and leave no empty answers file."""
    runtime.command.return_value.stdout = (TEXT_ON if mixed else "") + TEXT_OFF
    assert runtime.module.main(["--source", "docker"]) == (0 if mixed else 1)
    lines = capsys.readouterr().out.splitlines()
    if mixed:
        assert len(_saved(runtime)) == 3
        assert lines == [
            "Answers saved: 3.", f"Results: {newest_file(runtime.directory, 'answers')}",
            "Skipped lines: without evidence 1, failed look-up join 0, answer review on 0, "
            "blank question 1, unreadable 0. Repeated request ids dropped: 0.",
        ]
    else:
        assert not runtime.directory.exists()
        assert lines == [
            "Answers saved: 0.",
            "Skipped lines: without evidence 1, failed look-up join 0, answer review on 0, "
            "blank question 0, unreadable 0. Repeated request ids dropped: 0.",
            "Set LOG_ANSWER_TEXT=true on the service, ask it questions, then run make loop-read-logs again.",
        ]


@pytest.mark.parametrize("field", [
    "request_id", "question_text", "answer_text", "citations", "escalated",
    "passages", "tool_evidence", "model_calls", "retrieved_chunk_ids", "act_observe_iterations",
    "iteration_causes", "validation_verdicts", "review_skipped", "review_failure_reason",
    "review_verdicts", "final_decision", "escalation_reason", "latency_ms", "prompt_version",
    "answer_provider", "answer_model",
])
def test_missing_field_never_saves_half_an_answer(runtime: SimpleNamespace, capsys, field: str) -> None:
    """Treat each absent required log field as missing evidence, including old request ids."""
    row = _payloads()[0]
    del row[field]
    runtime.command.return_value.stdout = json.dumps(row)
    assert runtime.module.main(["--source", "docker"]) == 1
    assert "without evidence 1" in capsys.readouterr().out
    assert not runtime.directory.exists()


@pytest.mark.parametrize("kind", [
    "join", "verdict", "skipped", "skipped_with_errors", "review_call", "invalid", "cut", "repeat",
])
def test_skip_kinds_and_repeats_have_separate_counts(runtime: SimpleNamespace, capsys, kind: str) -> None:
    """Never save a failed join, an answer with review, invalid fields, or a duplicate."""
    row = _payloads()[0]
    if kind == "join":
        row.pop("tool_evidence")
        row["tool_evidence_error"] = "ValueError"
    elif kind == "verdict":
        row["review_verdicts"] = ["accept"]
    elif kind in {"skipped", "skipped_with_errors"}:
        row["review_skipped"] = True
        row["review_failure_reason"] = "invalid_reply"
        if kind == "skipped_with_errors":
            row["review_failure_errors"] = [{"kind": "json_invalid", "field": None}]
    elif kind == "review_call":
        row["model_calls"]["review"]["application_calls"] = 1
    elif kind == "invalid":
        row["escalated"] = "unknown"
    lines = json.dumps(row) if kind != "cut" else '{"event":"request_completed"'
    if kind == "repeat":
        duplicate = deepcopy(row)
        duplicate["answer_text"] = "This later answer must not replace the first."
        lines += "\n" + json.dumps(duplicate)
    runtime.command.return_value.stdout = lines
    assert runtime.module.main(["--source", "docker"]) == (0 if kind == "repeat" else 1)
    label = {"join": "failed look-up join", "verdict": "answer review on", "skipped": "answer review on",
             "skipped_with_errors": "answer review on", "review_call": "answer review on",
             "invalid": "unreadable", "cut": "unreadable", "repeat": "repeats"}[kind]
    output = capsys.readouterr().out
    if kind == "skipped_with_errors":
        assert "unreadable 0" in output
    assert ("Repeated request ids dropped: 1." if kind == "repeat" else f"{label} 1") in output
    if kind == "repeat":
        assert len(_saved(runtime)) == 1 and _saved(runtime)[0].answer.text == row["answer_text"]
    else:
        assert "Results:" not in output and not runtime.directory.exists()
        assert len(output.splitlines()) == 3
        assert output.splitlines()[-1] == "No answer could be saved; the skipped lines above say why."


@pytest.mark.parametrize("mutation", ["passage_text", "tokens", "tool_args", "tool_data", "citation_doc", "citation_chunk"])
def test_missing_nested_evidence_is_counted(runtime: SimpleNamespace, capsys, mutation: str) -> None:
    """Refuse incomplete chunks, usage totals, and account look-up evidence."""
    row = _payloads()[1]
    if mutation == "passage_text":
        del row["passages"][0]["text"]
    elif mutation == "tokens":
        del row["model_calls"]["draft"]["input_tokens"]
    elif mutation.startswith("citation_"):
        del row["citations"][0]["doc_id" if mutation == "citation_doc" else "chunk_id"]
    else:
        del row["tool_evidence"][0]["args" if mutation == "tool_args" else "data"]
    runtime.command.return_value.stdout = json.dumps(row)
    assert runtime.module.main(["--source", "docker"]) == 1
    assert "without evidence 1" in capsys.readouterr().out
    assert not runtime.directory.exists()


def test_non_request_lines_are_ignored(runtime: SimpleNamespace, capsys) -> None:
    """Ignore server messages, other events, and JSON values that are not objects."""
    runtime.command.return_value.stdout = '\nINFO: server started\n[]\nnull\n42\n"message"\n{"event":"other"}\n'
    assert runtime.module.main(["--source", "docker"]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "Answers saved: 0.",
        "Skipped lines: without evidence 0, failed look-up join 0, answer review on 0, "
        "blank question 0, unreadable 0. Repeated request ids dropped: 0.",
        "No request lines in these logs yet. Ask the service a question, then run make loop-read-logs again.",
    ]
    assert not runtime.directory.exists()


@pytest.mark.parametrize("since", [None, "2026-10-21"])
def test_docker_command_merges_both_streams_in_order(runtime: SimpleNamespace, since: str | None) -> None:
    """Merge Docker streams and apply an optional date at midnight UTC."""
    arguments = ["--source", "docker", "--container", "desk_test.1"]
    if since:
        arguments.extend(["--since", since])
    assert runtime.module.main(arguments) == 0
    command = ["docker", "logs"]
    if since:
        command.extend(["--since", "2026-10-21T00:00:00Z"])
    runtime.command.assert_called_once_with(
        [*command, "desk_test.1"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, check=False,
    )
    assert len(_saved(runtime)) == 3


@pytest.mark.parametrize("revision", ["deploydesk-00007-test", None])
def test_cloudrun_command_filter_and_revision(runtime: SimpleNamespace, revision: str | None) -> None:
    """Read JSON payloads from the UTC date onwards, keeping the optional revision."""
    labels = {"revision_name": revision} if revision else {}
    runtime.command.return_value.stdout = json.dumps([
        {"jsonPayload": row, "resource": {"labels": labels}} for row in _payloads()
    ])
    assert runtime.module.main(["--source", "cloudrun", "--since", "2026-10-21"]) == 0
    log_filter = ('resource.type="cloud_run_revision" AND resource.labels.service_name="deploydesk" '
                  'AND jsonPayload.event="request_completed" AND timestamp>="2026-10-21T00:00:00Z"')
    runtime.command.assert_called_once_with(
        ["gcloud", "logging", "read", log_filter, "--project", "deploydesk", "--format=json", "--order=asc"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False,
    )
    assert [answer.service_revision for answer in _saved(runtime)] == [revision or ""] * 3
    assert newest_file(runtime.directory, "answers").name.endswith("-log-cloudrun-answers.jsonl")


@pytest.mark.parametrize("arguments,fix", [
    ([], "SOURCE"), (["--source", "other"], "SOURCE"),
    (["--source", "cloudrun"], "SINCE"),
    *[(["--source", "cloudrun", "--since", value], "SINCE")
      for value in ("2026-02-30", "2026-1-01", "yesterday", "2026-10-21T00:00:00Z")],
    *[(["--source", "docker", "--container", value], "CONTAINER")
      for value in ("--help", "desk;whoami", "a/b", "")],
    *[(["--source", "cloudrun", "--since", "2026-10-21", "--project", value], "PROJECT")
      for value in ("UPPERCASE", "bad.id", "-badproject", "badproject-", "short", "a" * 31)],
    *[(["--source", "cloudrun", "--since", "2026-10-21", "--service", value], "SERVICE")
      for value in ("UPPERCASE", "desk_name", 'desk" OR severity>0', "-desk", "desk-", "a" * 50)],
])
def test_invalid_arguments_refuse_before_command(runtime: SimpleNamespace, capsys, arguments, fix: str) -> None:
    """Reject bad selectors, dates, and resource names before starting a process."""
    assert runtime.module.main(arguments) == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1 and fix in lines[0]
    runtime.command.assert_not_called()
    assert not runtime.directory.exists()


@pytest.mark.parametrize("source", ["docker", "cloudrun"])
@pytest.mark.parametrize("failure", ["missing", "command"])
def test_command_failure_refuses_in_one_line(runtime: SimpleNamespace, capsys, source: str, failure: str) -> None:
    """Name a missing command, missing container, or gcloud error with its first error line."""
    if failure == "missing":
        runtime.command.side_effect = FileNotFoundError(source)
    else:
        message = "Error: No such container: deploydesk" if source == "docker" else "ERROR: permission denied"
        runtime.command.return_value = subprocess.CompletedProcess(
            [], 1, message + "\nsecond line" if source == "docker" else "", message + "\nsecond line")
    assert runtime.module.main(["--source", source, "--since", "2026-10-21"]) == 1
    output = capsys.readouterr().out
    assert len(output.splitlines()) == 1 and "second line" not in output
    assert ("docker" if source == "docker" else "gcloud") in output
    if failure == "command":
        assert message in output
    assert not runtime.directory.exists()


def test_output_collision_keeps_first_file(runtime: SimpleNamespace, monkeypatch) -> None:
    """Use the answer command's UTC filename and refuse to overwrite an earlier read."""
    clock = Mock()
    clock.now.return_value = datetime(2026, 10, 21, tzinfo=UTC)
    monkeypatch.setattr(runtime.module, "datetime", clock)
    assert runtime.module.main(["--source", "docker"]) == 0
    path = runtime.directory / "2026-10-21T000000.000000Z-log-docker-answers.jsonl"
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        runtime.module.main(["--source", "docker"])
    assert path.read_bytes() == before
    clock.now.assert_called_with(UTC)


def test_unexpected_error_keeps_traceback(runtime: SimpleNamespace) -> None:
    """Do not turn an unexpected command failure into a normal refusal."""
    error = RuntimeError("unexpected")
    runtime.command.side_effect = error
    with pytest.raises(RuntimeError) as raised:
        runtime.module.main(["--source", "docker"])
    assert raised.value is error


def test_make_without_source_prints_one_refusal() -> None:
    """Check the real Make target's missing selector without any service command."""
    result = _make("loop-read-logs", "SOURCE=")
    assert result.returncode != 0
    assert result.stdout == "Set SOURCE=docker or SOURCE=cloudrun for make loop-read-logs.\n"
    assert "Traceback" not in result.stderr


def test_older_saved_answer_defaults_revision() -> None:
    """Keep historical saved answers readable without inventing a service revision."""
    saved = SavedAnswer.model_validate_json((FIXTURES / "saved_answer_2026_09_20.jsonl").read_text())
    assert saved.service_revision == ""


@pytest.mark.parametrize("bad_entry", [None, [], "not an entry"])
def test_cloudrun_bad_entry_keeps_valid_neighbors(runtime: SimpleNamespace, capsys, bad_entry) -> None:
    """Count one broken export entry without throwing away complete neighboring answers."""
    rows = _payloads()
    runtime.command.return_value.stdout = json.dumps([
        {"jsonPayload": rows[0]}, bad_entry, {"jsonPayload": rows[1]},
    ])
    assert runtime.module.main(["--source", "cloudrun", "--since", "2026-10-21"]) == 0
    assert [saved.case_id for saved in _saved(runtime)] == ["log-" + row["request_id"] for row in rows[:2]]
    assert "unreadable 1" in capsys.readouterr().out


@pytest.mark.parametrize("field,value", [
    ("latency_ms", float("nan")), ("latency_ms", float("inf")),
    ("latency_ms", float("-inf")), ("score", float("inf")),
])
def test_nonfinite_number_cannot_poison_answers_file(runtime: SimpleNamespace, capsys, field: str, value: float) -> None:
    """Skip numbers that would serialize as null, keeping the judge's next input readable."""
    row, valid = _payloads()[:2]
    if field == "score":
        row["passages"][0][field] = value
    else:
        row[field] = value
    runtime.command.return_value.stdout = json.dumps(row) + "\n" + json.dumps(valid)
    assert runtime.module.main(["--source", "docker"]) == 0
    assert [saved.case_id for saved in _saved(runtime)] == ["log-" + valid["request_id"]]
    assert "unreadable 1" in capsys.readouterr().out


@pytest.mark.parametrize("question", ["", " ", "   "])
@pytest.mark.parametrize("missing_evidence", [False, True])
def test_blank_question_counts_once_after_evidence_check(
    runtime: SimpleNamespace, capsys, question: str, missing_evidence: bool,
) -> None:
    """Count missing evidence first; otherwise count a blank question without saving it."""
    row = _payloads()[-1]
    row["question_text"] = question
    if missing_evidence:
        del row["answer_text"]
    runtime.command.return_value.stdout = json.dumps(row)
    assert runtime.module.main(["--source", "docker"]) == 1
    without_evidence, blank = (1, 0) if missing_evidence else (0, 1)
    assert capsys.readouterr().out.splitlines() == [
        "Answers saved: 0.",
        f"Skipped lines: without evidence {without_evidence}, failed look-up join 0, answer review on 0, "
        f"blank question {blank}, unreadable 0. Repeated request ids dropped: 0.",
        "Set LOG_ANSWER_TEXT=true on the service, ask it questions, then run make loop-read-logs again."
        if missing_evidence else "No answer could be saved; the skipped lines above say why.",
    ]
    assert not runtime.directory.exists()


@pytest.mark.parametrize("source", ["eval", "log"])
@pytest.mark.parametrize("consumer", ["reader", "judge", "review_page"])
def test_shared_consumers_still_refuse_blank_questions(source: str, consumer: str) -> None:
    """Refuse a saved blank question from either source before any judge call."""
    saved = SavedAnswer.model_validate_json((FIXTURES / "saved_answer_2026_09_20.jsonl").read_text())
    saved.source = source
    saved.question = " "
    if consumer == "reader":
        with pytest.raises(ValueError, match="missing id/question"):
            load_answers((saved.model_dump_json() + "\n").encode())
    elif consumer == "judge":
        client = Mock()
        verdict = judge_saved_answer(saved, opaque_id="0", client=client)
        assert verdict.status == "failed" and verdict.failure_reason == "missing_question"
        client.generate.assert_not_called()
    else:
        with pytest.raises(ValueError, match="review cases require"):
            _case(saved.model_dump(mode="json"))


def test_missing_evidence_and_unreadable_line_use_general_message(runtime: SimpleNamespace, capsys) -> None:
    """Use the general failure message when more than missing evidence prevents saving."""
    runtime.command.return_value.stdout = TEXT_OFF + '\n{"event":"request_completed"'
    assert runtime.module.main(["--source", "docker"]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "Answers saved: 0.",
        "Skipped lines: without evidence 1, failed look-up join 0, answer review on 0, "
        "blank question 0, unreadable 1. Repeated request ids dropped: 0.",
        "No answer could be saved; the skipped lines above say why.",
    ]
    assert not runtime.directory.exists()


def test_repeated_evidence_free_line_keeps_setting_message(runtime: SimpleNamespace, capsys) -> None:
    """Keep the text-setting fix when repeated request lines all lack evidence."""
    runtime.command.return_value.stdout = TEXT_OFF + TEXT_OFF
    assert runtime.module.main(["--source", "docker"]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "Answers saved: 0.",
        "Skipped lines: without evidence 1, failed look-up join 0, answer review on 0, "
        "blank question 0, unreadable 0. Repeated request ids dropped: 1.",
        "Set LOG_ANSWER_TEXT=true on the service, ask it questions, then run make loop-read-logs again.",
    ]
    assert not runtime.directory.exists()


@pytest.mark.parametrize("problem", [
    "non_object_model_calls", "non_list_passages", "blank_request_id", "passage_without_text",
    "non_list_review_verdicts",
])
def test_invalid_field_shape_counts_unreadable(runtime: SimpleNamespace, capsys, problem: str) -> None:
    """Count invalid field shapes once and leave no unusable answers file."""
    row = _payloads()[0]
    if problem == "non_object_model_calls":
        row["model_calls"] = []
    elif problem == "non_list_passages":
        row["passages"] = {}
    elif problem == "blank_request_id":
        row["request_id"] = " "
    elif problem == "passage_without_text":
        row["passages"][0]["text"] = None
    else:
        row["review_verdicts"] = {}
    runtime.command.return_value.stdout = json.dumps(row)
    assert runtime.module.main(["--source", "docker"]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "Answers saved: 0.",
        "Skipped lines: without evidence 0, failed look-up join 0, answer review on 0, "
        "blank question 0, unreadable 1. Repeated request ids dropped: 0.",
        "No answer could be saved; the skipped lines above say why.",
    ]
    assert not runtime.directory.exists()


@pytest.mark.parametrize("export", ["{}", "{not JSON"])
def test_unreadable_cloudrun_export_counts_once(runtime: SimpleNamespace, capsys, export: str) -> None:
    """Refuse a non-list or malformed export with one unreadable count and no file."""
    runtime.command.return_value.stdout = export
    assert runtime.module.main(["--source", "cloudrun", "--since", "2026-10-21"]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "Answers saved: 0.",
        "Skipped lines: without evidence 0, failed look-up join 0, answer review on 0, "
        "blank question 0, unreadable 1. Repeated request ids dropped: 0.",
        "No answer could be saved; the skipped lines above say why.",
    ]
    assert not runtime.directory.exists()


def test_non_object_cloudrun_labels_keep_valid_neighbor(runtime: SimpleNamespace, capsys) -> None:
    """Skip broken revision labels without dropping a complete neighboring answer."""
    first, second = _payloads()[:2]
    runtime.command.return_value.stdout = json.dumps([
        {"jsonPayload": first, "resource": {"labels": []}}, {"jsonPayload": second},
    ])
    assert runtime.module.main(["--source", "cloudrun", "--since", "2026-10-21"]) == 0
    assert [saved.case_id for saved in _saved(runtime)] == ["log-" + second["request_id"]]
    assert capsys.readouterr().out.splitlines() == [
        "Answers saved: 1.", f"Results: {newest_file(runtime.directory, 'answers')}",
        "Skipped lines: without evidence 0, failed look-up join 0, answer review on 0, "
        "blank question 0, unreadable 1. Repeated request ids dropped: 0.",
    ]


def test_unknown_option_refuses_before_command(runtime: SimpleNamespace, capsys) -> None:
    """Name allowed settings in one line without starting a subprocess."""
    assert runtime.module.main(["--source", "docker", "--unknown"]) == 1
    assert capsys.readouterr().out == (
        "Unknown options; set SOURCE, CONTAINER, PROJECT, SERVICE or SINCE for make loop-read-logs.\n"
    )
    runtime.command.assert_not_called()
    assert not runtime.directory.exists()


def _receipt_file(runtime, name, rows):
    """Create one sender-format file beside the reader's output files."""
    runtime.directory.mkdir(exist_ok=True)
    path = runtime.directory / f"{name}-receipts.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return path


def _receipt(request_id, case_id="known", status=200, source="docker"):
    """Give receipt tests the sender's complete record shape."""
    return {"case_id": case_id, "defect_class": "refund", "set": "questions",
            "source": source, "status": status, "request_id": request_id, "tries": 1}


def test_receipts_from_all_files_restore_ids_and_keep_unknown_logs(runtime, capsys):
    """Join old and new receipt files while keeping ids for traffic with no receipt."""
    rows = _payloads()[:3]
    _receipt_file(runtime, "2026-10-21", [_receipt(rows[0]["request_id"], "older")])
    _receipt_file(runtime, "2026-10-22", [_receipt(rows[1]["request_id"], "newer")])
    assert runtime.module.main(["--source", "docker"]) == 0
    answers = _saved(runtime)
    assert [(answer.case_id, answer.defect_class) for answer in answers] == [
        ("older", "refund"), ("newer", "refund"), ("log-" + rows[2]["request_id"], "unlabeled")]
    assert "Missing log lines" not in capsys.readouterr().out


@pytest.mark.parametrize("missing", [False, True])
def test_only_newest_successful_receipts_without_log_lines_are_named(runtime, capsys, missing):
    """Report missing successful questions from the newest file after the skip counts."""
    row = _payloads()[0]
    _receipt_file(runtime, "2026-10-21", [_receipt("old-missing", "old")])
    path = _receipt_file(runtime, "2026-10-22", [
        _receipt("not-in-logs" if missing else row["request_id"], "wanted"),
        _receipt("", "refused", 429), _receipt("", "unavailable", 503)])
    assert runtime.module.main(["--source", "docker"]) == 0
    output = capsys.readouterr().out
    if missing:
        line = output.splitlines()[-1]
        assert "Missing log lines: 1" in line and path.name in line and "wanted" in line
        assert "old-missing" not in line and "refused" not in line and "unavailable" not in line
    else:
        assert "Missing log lines" not in output


@pytest.mark.parametrize("contents", ["{bad JSON", "[]\n", '{}\n',
                                      '{"case_id": 1}\n'])
def test_unreadable_receipts_stop_before_reading_logs(runtime, capsys, contents):
    """Name a malformed receipts file in one line and save no answers."""
    path = _receipt_file(runtime, "2026-10-22", [])
    path.write_text(contents)
    assert runtime.module.main(["--source", "docker"]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1 and path.name in lines[0]
    runtime.command.assert_not_called()
    assert not list(runtime.directory.glob("*-answers.jsonl"))


@pytest.mark.parametrize("field,value", [
    ("case_id", ""), ("defect_class", 1), ("set", " "), ("source", "other"),
    ("status", True), ("status", "200"), ("status", 99), ("status", 600),
    ("request_id", None), ("request_id", " "), ("tries", True), ("tries", 0),
])
def test_invalid_receipt_fields_stop_before_reading_logs(runtime, capsys, field, value):
    """Reject wrong receipt types and values rather than mislabeling saved answers."""
    receipt = _receipt("request")
    receipt[field] = value
    path = _receipt_file(runtime, "2026-10-22", [receipt])
    assert runtime.module.main(["--source", "docker"]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1 and path.name in lines[0]
    runtime.command.assert_not_called()
    assert not list(runtime.directory.glob("*-answers.jsonl"))


@pytest.mark.parametrize("source", ["docker", "cloudrun"])
@pytest.mark.parametrize("matching_file", [False, True])
def test_missing_lines_use_newest_same_source_file_but_all_receipts_label_answers(
    runtime, capsys, source, matching_file,
):
    """Ignore other-source files for missing lines while using their receipts to label answers."""
    other_source = "cloudrun" if source == "docker" else "docker"
    row = _payloads()[0]
    if matching_file:
        _receipt_file(runtime, "2026-10-20", [_receipt("older-missing", "older", source=source)])
        wanted = _receipt_file(runtime, "2026-10-21", [_receipt("wanted-missing", "wanted", source=source)])
    other = _receipt_file(runtime, "2026-10-22", [
        _receipt(row["request_id"], "other-labeled", source=other_source),
        _receipt("other-missing", "other-question", source=other_source),
    ])
    runtime.command.return_value.stdout = (json.dumps(row) if source == "docker"
                                           else json.dumps([{"jsonPayload": row}]))
    assert runtime.module.main(["--source", source, "--since", "2026-10-21"]) == 0
    assert [(answer.case_id, answer.defect_class) for answer in _saved(runtime)] == [("other-labeled", "refund")]
    missing_lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("Missing log lines:")]
    if matching_file:
        assert missing_lines == [f"Missing log lines: 1 from {wanted.name}: wanted."]
    else:
        assert missing_lines == []
    assert all(other.name not in line for line in missing_lines)


def test_make_reads_cloudrun_export_from_proof_run(tmp_path: Path) -> None:
    """Read the captured Cloud Run export through Make, without executing gcloud."""
    fixture = FIXTURES / "cloudrun_logs_2026_11_07.json"
    log_filter = ('resource.type="cloud_run_revision" AND resource.labels.service_name="deploydesk" '
                  'AND jsonPayload.event="request_completed" AND timestamp>="2026-11-07T00:00:00Z"')
    command = ["gcloud", "logging", "read", log_filter, "--project", "deploydesk",
               "--format=json", "--order=asc"]
    setup = ("import subprocess\n"
             "from deploydesk import config\n"
             f"config.project_root_from=lambda path: Path({str(tmp_path)!r})\n"
             "def captured_output(arguments, **options):\n"
             f"    assert arguments == {command!r}\n"
             f"    return subprocess.CompletedProcess(arguments, 0, Path({str(fixture)!r}).read_text(), '')\n"
             "subprocess.run=captured_output\n")
    result = _make("loop-read-logs", "SOURCE=cloudrun", "SINCE=2026-11-07", "PROJECT=deploydesk",
                   "SERVICE=deploydesk", setup_code=setup)
    assert result.returncode == 0, result.stdout + result.stderr
    directory = tmp_path / "evals/results/loop"
    path = newest_file(directory, "answers")
    assert result.stdout.splitlines() == [
        "Answers saved: 19.", f"Results: {path}",
        "Skipped lines: without evidence 0, failed look-up join 0, answer review on 0, "
        "blank question 0, unreadable 0. Repeated request ids dropped: 0.",
    ]
    answers = load_answers(path.read_bytes())
    assert len(answers) == 19
    assert all(answer.service_revision == "deploydesk-00006-drk" for answer in answers)
    assert all(answer.prompt_version == "cac57924d08b" for answer in answers)
    typed = [answer for answer in answers if answer.case_id == "log-ff9138051e254d368923af3ceab6314c"]
    assert len(typed) == 1 and typed[0].defect_class == "unlabeled"
