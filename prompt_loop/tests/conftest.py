"""Share fixtures across prompt loop tests."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from deploydesk.data_version import data_version
from deploydesk.prompting import prompt_version
from deploydesk.schema import ModelCallTotals, SavedAnswer
from prompt_loop import group, history


@pytest.fixture
def group_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Prepare model-free current answers, matching judge rows, and tags."""
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "test-answer")
    monkeypatch.setattr(group, "DEFAULT_RESULTS_DIR", tmp_path)
    monkeypatch.setattr(group, "question_tags", lambda: {"q0": "refunds"})
    saved = SavedAnswer.model_validate_json((Path(__file__).parent / "fixtures/saved_answer_2026_09_20.jsonl").read_text())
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


@pytest.fixture
def review_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Save two repeated failures and one decline after a second cut-off in temporary files."""
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "test-answer")
    monkeypatch.setattr(group, "DEFAULT_RESULTS_DIR", tmp_path)
    monkeypatch.setattr(group, "load_local_env", lambda: None)
    monkeypatch.setattr(group, "prompt_version", lambda: "current")
    monkeypatch.setattr(group, "question_tags", lambda: {"q0": "refunds"})
    original = SavedAnswer.model_validate_json(
        (Path(__file__).parent / "fixtures/saved_answer_2026_09_20.jsonl").read_bytes())
    answers = [original.model_copy(deep=True) for _ in range(3)]
    judges = []
    for index, answer in enumerate(answers):
        answer.case_id = "q0" if index < 2 else "flag"
        answer.question = "What is the refund policy?"
        answer.prompt_version = "current"
        answer.data_version = data_version()
        answer.answer_provider, answer.answer_model = "anthropic", "test-answer"
        answer.answer.needs_escalation = index == 2
        answer.trace.final_decision = "abstained" if index == 2 else "answered"
        answer.trace.escalation_reason = "answer_truncated" if index == 2 else None
        answer.trace.retrieval_steps = []
        answer.tool_evidence = []
        judges.append(dict(case_id=answer.case_id, source_runner="product_live", status="completed",
                           checks={}, reason="A person was needed.", answer_index=index,
                           judge_needs_escalation=index != 2,
                           escalation_direction="over" if index == 2 else "missed",
                           retrieved_text_supports_answer="unsupported", tool_supports_answer="supported",
                           judge_provider="anthropic", judge_model="test-judge", judge_prompt_version="v1"))
    answers_path = tmp_path / "2026-10-23T010000Z-working-answers.jsonl"
    judge_path = tmp_path / "2026-10-23T020000Z-judge.jsonl"
    groups_path = tmp_path / "2026-10-23T020000Z-groups.json"
    history_path = tmp_path / "history.jsonl"
    history.start_history(history_path)
    result = SimpleNamespace(answers=answers, judges=judges, answers_path=answers_path,
                             judge_path=judge_path, groups_path=groups_path, history_path=history_path,
                             directory=tmp_path)
    from prompt_loop.tests.review_helpers import _sources as save_sources

    save_sources(result)
    assert group.main([]) == 0
    return result
