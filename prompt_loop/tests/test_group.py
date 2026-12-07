"""Check failure grouping, source matching, and the free Make command."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shlex
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from deploydesk.data_version import data_version
from deploydesk.offline.categories import question_tags
from deploydesk.prompting import prompt_version
from deploydesk.schema import ModelCallTotals, SavedAnswer
from prompt_loop import group
from prompt_loop.tests._commands import _make

FIXTURE = Path(__file__).parent / "fixtures/saved_answer_2026_09_20.jsonl"


@pytest.fixture
def runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Prepare model-free current answers, matching judge rows, and tags."""
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "test-answer")
    monkeypatch.setattr(group, "DEFAULT_RESULTS_DIR", tmp_path)
    monkeypatch.setattr(group, "question_tags", lambda: {"q0": "refunds"})
    saved = SavedAnswer.model_validate_json(FIXTURE.read_text())
    saved.case_id = "q0"
    saved.question = "Working question?"
    saved.prompt_version = prompt_version()
    saved.data_version = data_version()
    saved.answer_provider, saved.answer_model = "anthropic", "test-answer"
    saved.answer.needs_escalation = False
    saved.trace.escalation_reason = None
    saved.trace.model_calls = {"draft": ModelCallTotals(application_calls=1)}
    judge = dict(case_id="q0", source_runner="product_live", status="completed", checks={},
                 reason="Missing handoff.", escalation_direction="missed",
                 retrieved_text_supports_answer="supported", tool_supports_answer="supported",
                 judge_provider="anthropic", judge_model="test-judge", judge_prompt_version="judge-version")
    return SimpleNamespace(directory=tmp_path, answers=[saved], judges=[judge],
                           answers_path=tmp_path / "2026-10-23T010000Z-working-answers.jsonl",
                           judge_path=tmp_path / "2026-10-23T020000Z-judge.jsonl",
                           output=tmp_path / "2026-10-23T020000Z-groups.json")


def _save(runtime: SimpleNamespace) -> None:
    runtime.answers_path.write_text("".join(answer.model_dump_json() + "\n" for answer in runtime.answers))
    digest = hashlib.sha256(runtime.answers_path.read_bytes()).hexdigest()
    runtime.judge_path.write_text("".join(json.dumps(dict(row, artifact_sha256=digest,
                                                        answer_index=index)) + "\n"
                                         for index, row in enumerate(runtime.judges) if row is not None))


def _run(runtime: SimpleNamespace) -> dict:
    _save(runtime)
    assert group.main([]) == 0
    return json.loads(runtime.output.read_bytes())


@pytest.mark.parametrize("version", ["old-data", ""])
def test_other_data_is_not_grouped_and_is_counted(runtime, capsys, version) -> None:
    """Old and unknown data versions never become prompt-edit targets."""
    runtime.answers[0] = runtime.answers[0].model_copy(update={"data_version": version})
    saved = _run(runtime)
    assert saved["counts"]["other_data"] == 1
    assert saved["counts"]["grouped"] == 0
    assert not saved["failures"] and not saved["groups"]
    assert "other data 1" in capsys.readouterr().out


@pytest.mark.parametrize("version", ["old-data", ""])
@pytest.mark.parametrize("reader", ["saved_groups", "newest_groups"])
def test_cached_groups_with_other_data_are_refused_without_rewriting(runtime, version, reader) -> None:
    """A saved groups file must not bypass the data check after files change."""
    _run(runtime)
    saved = json.loads(runtime.output.read_bytes())
    saved["data_version"] = version
    runtime.output.write_text(json.dumps(saved))
    before = runtime.output.read_bytes()
    argument = runtime.judge_path if reader == "saved_groups" else runtime.directory
    with pytest.raises(group.GroupingError, match="groups use other data"):
        getattr(group, reader)(argument)
    assert runtime.output.read_bytes() == before


@pytest.mark.parametrize(("field", "value", "bucket"), [
    ("prompt_version", "old", "older_prompt"),
    ("prompt_version", "", "older_prompt"),
    ("answer_provider", "other", "other_answer_model"),
    ("answer_model", "other", "other_answer_model"),
    ("answer_provider", "", "other_answer_model"),
    ("answer_model", "", "other_answer_model"),
])
def test_old_prompts_and_other_models_are_counted_without_grouping(
    runtime: SimpleNamespace, field: str, value: str, bucket: str,
) -> None:
    """Unknown prompt and model names count as mismatches too."""
    setattr(runtime.answers[0], field, value)
    saved = _run(runtime)
    assert saved["counts"][bucket] == 1 and saved["counts"]["grouped"] == 0
    assert not saved["failures"] and not saved["groups"]


@pytest.mark.parametrize("reason", ["answer_truncated", None])
def test_unneeded_declines_become_flags(
    runtime: SimpleNamespace, reason: str | None, capsys: pytest.CaptureFixture[str],
) -> None:
    """Flag an unneeded decline using its recorded reason or `decline` for older traces."""
    runtime.answers[0].answer.needs_escalation = True
    runtime.answers[0].trace.final_decision = "abstained"
    runtime.answers[0].trace.escalation_reason = reason
    runtime.judges[0]["escalation_direction"] = "over"
    saved = _run(runtime)
    assert saved["counts"]["flag"] == 1
    assert saved["flags"] == [dict(answer_index=0, question_id="q0", kinds=["unneeded handoff"],
                                   reason=reason or "decline")]
    assert not saved["failures"] and not saved["groups"]
    lines = capsys.readouterr().out.splitlines()
    assert lines[:2] == ["No failures to group.", f"Flag: q0: {reason or 'decline'}"]


def test_passed_decline_has_no_flag(runtime: SimpleNamespace) -> None:
    """Keep a decline the judge model passed out of the flags."""
    runtime.answers[0].answer.needs_escalation = True
    runtime.answers[0].trace.final_decision = "abstained"
    runtime.answers[0].trace.escalation_reason = "answer_truncated"
    runtime.judges[0]["escalation_direction"] = "none"
    saved = _run(runtime)
    assert saved["counts"]["passed"] == 1 and not saved["flags"]


def test_passed_answers_never_reach_groups(runtime: SimpleNamespace) -> None:
    """Only failures enter groups; passed questions may later supply the held-out draw."""
    runtime.judges[0]["escalation_direction"] = "none"
    saved = _run(runtime)
    assert saved["counts"]["passed"] == 1
    assert "held_out" not in saved["counts"]
    assert not saved["failures"] and not saved["flags"] and not saved["groups"]


def test_two_kinds_share_one_failure_and_topics_sort(runtime: SimpleNamespace) -> None:
    """Reuse answer positions across kinds; alphabetize topics and put missing tags last."""
    runtime.judges[0]["retrieved_text_supports_answer"] = "unsupported"
    for question_id in ("log-without-receipt", "qa"):
        answer = runtime.answers[0].model_copy(deep=True)
        answer.case_id = question_id
        answer.source = "log"
        runtime.answers.append(answer)
        runtime.judges.append(dict(runtime.judges[0], case_id=question_id))
    original = group.question_tags
    try:
        group.question_tags = lambda: {"q0": "refunds", "qa": "account"}
        saved = _run(runtime)
    finally:
        group.question_tags = original
    assert len(saved["failures"]) == 3
    assert saved["failures"][0]["kinds"] == ["missed handoff", "passages don't support it"]
    assert [(g["kind"], g["topic"], g["failures"]) for g in saved["groups"]] == [
        (kind, topic, [index]) for kind in ("missed handoff", "passages don't support it")
        for topic, index in (("account", 2), ("refunds", 0), (None, 1))]
    assert all(re.fullmatch("[a-z0-9-]+-[0-9a-f]{8}", g["id"]) for g in saved["groups"])
    assert len({g["id"] for g in saved["groups"]}) == 6


def test_group_failures_keep_answer_order_and_stable_distinct_ids(runtime: SimpleNamespace) -> None:
    """Repeated answers keep separate positions, while ids distinguish topics with matching slug text."""
    runtime.answers.append(runtime.answers[0].model_copy(deep=True))
    runtime.judges.append(dict(runtime.judges[0]))
    saved = _run(runtime)
    assert [f["answer_index"] for f in saved["failures"]] == [0, 1]
    assert saved["groups"][0]["failures"] == [0, 1]
    failures = [group.Failure(answer_index=i, question_id=f"q{i}", kinds=["missed handoff"], prompt_files=[])
                for i in range(3)]
    tags = {"q0": "a-b", "q1": "a b"}
    groups = group._groups(failures, tags)
    assert groups == group._groups(failures, tags)
    assert len({g.id for g in groups}) == 3


def test_all_failure_kinds_follow_judge_order(runtime: SimpleNamespace) -> None:
    """Order both handoff failures before chunk and look-up failures, even when answers arrive differently."""
    runtime.judges[0].update(retrieved_text_supports_answer="unsupported", tool_supports_answer="unsupported")
    answer = runtime.answers[0].model_copy(deep=True)
    answer.answer.needs_escalation = True
    answer.trace.escalation_reason = "model_chosen"
    runtime.answers.append(answer)
    runtime.judges.append(dict(runtime.judges[0], escalation_direction="over",
                               retrieved_text_supports_answer="supported", tool_supports_answer="supported"))
    saved = _run(runtime)
    assert [item["kind"] for item in saved["groups"]] == [
        "missed handoff", "unneeded handoff", "passages don't support it", "look-up results don't support it"]


@pytest.mark.parametrize(("calls", "revise", "files"), [
    ({"draft": {"application_calls": 1}}, False, ["answer_draft.txt"]),
    ({"repair": {"application_calls": 2, "expanded_reply_calls": 1}}, False, ["answer_repair.txt"]),
    ({"repair": {"application_calls": 1, "expanded_reply_calls": None}}, False, ["answer_repair.txt"]),
    ({"repair": {"application_calls": 1, "expanded_reply_calls": 1}}, False, []),
    ({"review": {"application_calls": 1}}, False, ["reviewer.txt"]),
    ({"review": {"application_calls": 0}}, False, []),
    ({"draft": {"application_calls": 2}}, True, ["answer_draft.txt", "answer_revision.txt"]),
    (None, True, []),
])
def test_prompt_files_follow_trace_rules(
    runtime: SimpleNamespace, calls: dict | None, revise: bool, files: list[str],
) -> None:
    """Count actual repairs, review calls, and revision verdicts, preserving unknown call totals."""
    data = runtime.answers[0].model_dump()
    data["trace"]["model_calls"] = calls
    if revise:
        data["trace"]["reviews"] = [dict(verdict="revise", reason="Fix it.",
                                         reviewed_draft=data["answer"], revision_requested=True,
                                         cited_chunk_ids=[], usage={"input_tokens": 0, "output_tokens": 0})]
    runtime.answers[0] = SavedAnswer.model_validate(data)
    assert _run(runtime)["failures"][0]["prompt_files"] == files


def test_buckets_count_each_answer_once_in_priority_order(runtime: SimpleNamespace) -> None:
    """Earlier exclusions win even when an answer also meets later rules."""
    base_answer, base_judge = runtime.answers[0], runtime.judges[0]
    runtime.answers = [base_answer.model_copy(deep=True) for _ in range(8)]
    runtime.judges = [dict(base_judge) for _ in range(8)]
    runtime.answers[0].prompt_version = "old"
    runtime.answers[0].answer_model = "other"
    runtime.answers[1].answer_model = "other"
    runtime.judges[1] = None
    runtime.answers[7].data_version = "old-data"
    runtime.judges[2] = None
    runtime.judges[3]["status"] = "failed"
    runtime.judges[4]["escalation_direction"] = "none"
    runtime.answers[5].answer.needs_escalation = True
    runtime.answers[5].trace.escalation_reason = None
    saved = _run(runtime)
    assert all(value == 1 for value in saved["counts"].values())
    assert sum(saved["counts"].values()) == len(runtime.answers)
    assert sum(value for name, value in saved["counts"].items() if name not in {"flag", "grouped"}) + len(
        saved["flags"]) + len(saved["failures"]) == 8


def test_model_chosen_handoff_can_be_grouped(runtime: SimpleNamespace) -> None:
    """The model's own unneeded handoff remains a prompt-edit target."""
    runtime.answers[0].answer.needs_escalation = True
    runtime.answers[0].trace.escalation_reason = "model_chosen"
    runtime.judges[0]["escalation_direction"] = "over"
    assert _run(runtime)["counts"]["grouped"] == 1


def test_sources_metadata_summary_and_structured_counts(
    runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture,
) -> None:
    """Save exact source hashes and model settings; show question counts and log them once."""
    caplog.set_level(logging.INFO, logger=group.__name__)
    saved = _run(runtime)
    assert saved["judge_sha256"] == hashlib.sha256(runtime.judge_path.read_bytes()).hexdigest()
    assert saved["answers_sha256"] == hashlib.sha256(runtime.answers_path.read_bytes()).hexdigest()
    for key, path in (("judge_file", runtime.judge_path), ("answers_file", runtime.answers_path)):
        assert not Path(saved[key]).is_absolute()
        assert (group.ROOT / saved[key]).resolve() == path
    assert saved["prompt_version"] == prompt_version()
    assert (saved["answer_provider"], saved["answer_model"]) == ("anthropic", "test-answer")
    assert [saved[k] for k in ("judge_provider", "judge_model", "judge_prompt_version")] == [
        "anthropic", "test-judge", "judge-version"]
    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        "missed handoff / refunds. Failed answers: 1 (q0).",
        "Not grouped: older prompt 0, other answer model 0, other data 0, not judged 0, no verdict 0, passed 0, flags 0.",
        f"Groups file: {runtime.output}"]
    records = [r for r in caplog.records if r.name == group.__name__]
    assert len(records) == 1 and records[0].counts == saved["counts"]
    assert records[0].message == "loop_failures_grouped"
    assert records[0].groups_path == str(runtime.output)


def test_second_run_prints_saved_summary_and_preserves_bytes(
    runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Reprinting needs neither settings nor source files and never rewrites the saved groups."""
    _run(runtime)
    first = capsys.readouterr().out
    before = runtime.output.read_bytes()
    runtime.answers_path.unlink()
    monkeypatch.setattr(group, "load_local_env", lambda: pytest.fail("Must use saved groups"))
    caplog.set_level(logging.INFO, logger=group.__name__)
    caplog.clear()
    assert group.main([]) == 0
    assert capsys.readouterr().out == (
        "These groups were saved earlier for the newest verdicts file; nothing was rewritten.\n" + first)
    assert runtime.output.read_bytes() == before
    assert not caplog.records


@pytest.mark.parametrize("problem", [
    "no_judge", "no_answers", "hash_mismatch", "hash_disagreement", "index_range", "index_repeat",
    "id_mismatch", "unreadable_judge", "unreadable_answers", "provider_error", "missing_model",
    "invalid_judge", "invalid_answers", "empty_judge", "mixed_judge", "invalid_tags",
])
def test_refusals_name_fix_on_one_line(
    runtime: SimpleNamespace, problem: str, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Refuse missing, unreadable, or mismatched inputs without saving partial groups."""
    if problem in {"hash_disagreement", "mixed_judge"}:
        # why: Both rows need valid, distinct positions so a removed consistency check reaches grouping.
        runtime.answers.append(runtime.answers[0].model_copy(deep=True))
        runtime.judges.append(dict(runtime.judges[0]))
    _save(runtime)
    rows = [json.loads(line) for line in runtime.judge_path.read_text().splitlines()]
    if problem == "no_judge":
        runtime.judge_path.unlink()
    elif problem == "no_answers":
        runtime.answers_path.unlink()
    elif problem == "hash_mismatch":
        runtime.answers_path.write_text("changed")
    elif problem == "hash_disagreement":
        rows[1]["artifact_sha256"] = "0" * 64
    elif problem == "index_range":
        rows[0]["answer_index"] = 1
    elif problem == "index_repeat":
        rows.append(dict(rows[0]))
    elif problem == "id_mismatch":
        rows[0]["case_id"] = "different"
    elif problem.startswith("unreadable_"):
        unreadable = runtime.judge_path if problem.endswith("judge") else runtime.answers_path
        original = Path.read_bytes

        def read(path: Path) -> bytes:
            if path == unreadable:
                raise PermissionError("Cannot read")
            return original(path)

        monkeypatch.setattr(Path, "read_bytes", read)
    elif problem == "provider_error":
        monkeypatch.setattr(group, "configured_answerer_llm_provider",
                            lambda: (_ for _ in ()).throw(ValueError("bad provider")))
    elif problem.startswith("missing_"):
        monkeypatch.delenv("LLM_PROVIDER" if problem.endswith("provider") else "DEPLOYDESK_LLM_MODEL")
    elif problem == "invalid_judge":
        rows[0]["answer_index"] = True
    elif problem == "invalid_answers":
        runtime.answers_path.write_text("{}\n")
        rows[0]["artifact_sha256"] = hashlib.sha256(runtime.answers_path.read_bytes()).hexdigest()
    elif problem == "empty_judge":
        rows = []
    elif problem == "mixed_judge":
        rows[1]["judge_model"] = "other"
    elif problem == "invalid_tags":
        monkeypatch.setattr(group, "question_tags", lambda: (_ for _ in ()).throw(ValueError("bad tags")))
    if problem not in {"no_judge"}:
        runtime.judge_path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    assert group.main([]) == 1
    lines = capsys.readouterr().out.splitlines()
    if problem == "no_judge":
        expected = f"No verdicts file in {runtime.directory}; run make loop-judge first."
    elif problem in {"no_answers", "hash_mismatch", "unreadable_answers", "invalid_answers"}:
        expected = ("No readable answers file matches the newest verdicts file; "
                    "run make loop-judge CONFIRM=1 to grade the newest answers.")
    elif problem in {"provider_error", "missing_model"}:
        expected = "Answer model settings are missing or invalid; run make loop-check."
    elif problem == "invalid_tags":
        expected = "Cannot read evals/datasets/question_categories_v1.jsonl; restore it from Git."
    else:
        expected = ("The newest verdicts file can't be read, or doesn't match its answers file; "
                    "run make loop-judge CONFIRM=1 again.")
    assert lines == [expected]
    assert not runtime.output.exists()


@pytest.mark.parametrize("provider", [None, "", "  "])
def test_missing_provider_uses_configured_provider_default(
    runtime: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, provider: str | None,
) -> None:
    """Use the configured provider helper's established default when LLM_PROVIDER is unset."""
    if provider is None:
        monkeypatch.delenv("LLM_PROVIDER")
    else:
        monkeypatch.setenv("LLM_PROVIDER", provider)
    assert _run(runtime)["answer_provider"] == "anthropic"


def test_question_tags_reuses_category_validation(tmp_path: Path) -> None:
    """The public tag reader returns actual categories and refuses a repeated question id."""
    tags = question_tags()
    assert tags["fresh_04"] == "refunds"
    source = group.ROOT / "evals/datasets/question_categories_v1.jsonl"
    invalid = tmp_path / "tags.jsonl"
    invalid.write_bytes(source.read_bytes() + source.read_bytes().splitlines(keepends=True)[0])
    with pytest.raises(ValueError, match="repeated question id"):
        question_tags(invalid)


def test_make_group_uses_copies_without_model_calls(runtime: SimpleNamespace) -> None:
    """Run the real Make target with copied paths and no paid clients or local environment file."""
    _save(runtime)
    launcher = runtime.directory / "group-python"
    script = (
        "from pathlib import Path; import prompt_loop.group as g; "
        "from deploydesk.config import load_local_env; "
        f"load_local_env.__defaults__=(Path({str(runtime.directory / '.env')!r}),); "
        f"g.DEFAULT_RESULTS_DIR=Path({str(runtime.directory)!r}); "
        "raise SystemExit(g.main([]))"
    )
    launcher.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} -c {shlex.quote(script)} \"$@\"\n")
    launcher.chmod(0o700)
    result = _make("loop-group", f"PYTHON={launcher}", "DEPLOYDESK_LLM_MODEL=test-answer")
    assert result.returncode == 0, result.stdout + result.stderr
    saved = json.loads(runtime.output.read_text())
    assert saved["counts"]["grouped"] == 1
    assert f"Groups file: {runtime.output}" in result.stdout
    assert "loop_failures_grouped" not in result.stdout
    assert "loop_failures_grouped" not in result.stderr


@pytest.mark.parametrize("problem", ["unreadable", "invalid"])
def test_saved_groups_refusal_names_relative_path(
    runtime: SimpleNamespace, problem: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An unreadable or invalid saved groups file gets its own exact repair instruction."""
    _run(runtime)
    capsys.readouterr()
    if problem == "invalid":
        runtime.output.write_text("not JSON")
    else:
        original = Path.read_bytes

        def read(path: Path) -> bytes:
            if path == runtime.output:
                raise PermissionError("No read permission")
            return original(path)

        monkeypatch.setattr(Path, "read_bytes", read)
    assert group.main([]) == 1
    assert capsys.readouterr().out == (
        f"Cannot read {os.path.relpath(runtime.output, group.ROOT)}; "
        "move it out of evals/results/loop/, then run make loop-group again.\n")


@pytest.mark.parametrize("error", [OSError("Disk full"), ValueError("Unexpected value")])
def test_unexpected_grouping_errors_pass_through(
    runtime: SimpleNamespace, error: Exception, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A write failure or an unexpected value error keeps its traceback instead of becoming a refusal."""
    _save(runtime)
    if isinstance(error, OSError):
        original = Path.open

        def open_file(path: Path, *args: object, **kwargs: object) -> object:
            if path == runtime.output:
                raise error
            return original(path, *args, **kwargs)

        monkeypatch.setattr(Path, "open", open_file)
    else:
        monkeypatch.setattr(group, "prompt_version", lambda: (_ for _ in ()).throw(error))
    with pytest.raises(type(error), match=str(error)):
        group.main([])
    assert capsys.readouterr().out == ""


def test_summary_without_topic_or_groups(
    runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Print the exact group line without a topic, and the exact empty line after all answers pass."""
    monkeypatch.setattr(group, "question_tags", lambda: {})
    _run(runtime)
    assert capsys.readouterr().out.splitlines()[0] == "missed handoff / no topic. Failed answers: 1 (q0)."
    runtime.output.unlink()
    runtime.judges[0]["escalation_direction"] = "none"
    _run(runtime)
    assert capsys.readouterr().out.splitlines() == [
        "No failures to group.",
        "Not grouped: older prompt 0, other answer model 0, other data 0, not judged 0, no verdict 0, passed 1, flags 0.",
        f"Groups file: {runtime.output}"]
