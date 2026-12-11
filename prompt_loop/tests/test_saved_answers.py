"""Check saved answers, prompt bytes, and run metadata without a model call."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

import deploydesk.offline.eval as evaluation
from deploydesk.data_version import data_version

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).parent / "fixtures" / "saved_answer_2026_09_20.jsonl"


def test_real_old_answer_keeps_evidence_and_defaults() -> None:
    """Keep an old saved answer's evidence, fill its defaults, and drop confidence."""

    from deploydesk.schema import SavedAnswer

    original = json.loads(FIXTURE.read_text())
    answer = SavedAnswer.model_validate(original)
    assert answer.prompt_version == ""
    assert answer.data_version == ""
    assert answer.source == "eval"
    assert answer.answer_provider == ""
    assert answer.answer_model == ""
    assert answer.service_revision == ""
    expected = original | {"data_version": "", "prompt_version": "", "source": "eval", "answer_provider": "", "answer_model": "", "service_revision": ""}
    del expected["answer"]["confidence"]
    assert answer.model_dump(mode="json") == expected
    assert answer.tool_evidence
    assert any(hit.text for step in answer.trace.retrieval_steps for hit in step.hits)


def test_prompt_version_hashes_names_lengths_and_bytes_in_order(tmp_path: Path) -> None:
    """Match the specified byte stream and detect a one-byte prompt edit."""

    from deploydesk.prompting import ANSWER_PROMPT_FILES, prompt_version

    names = ("answer_draft.txt", "answer_repair.txt", "answer_revision.txt", "reviewer.txt")
    assert ANSWER_PROMPT_FILES == names
    source = ROOT / "src" / "deploydesk" / "prompts"
    for name in names:
        shutil.copyfile(source / name, tmp_path / name)
    digest = hashlib.sha256()
    for name in names:
        content = (tmp_path / name).read_bytes()
        digest.update(f"{name}\n{len(content)}\n".encode() + content)
    before = prompt_version(tmp_path)
    assert before == digest.hexdigest()[:12] == prompt_version()
    path = tmp_path / "answer_draft.txt"
    content = path.read_bytes()
    path.write_bytes(bytes([content[0] ^ 1]) + content[1:])
    assert prompt_version(tmp_path) != before


@pytest.mark.parametrize("state", ["clean", "modified", None])
@pytest.mark.parametrize("runner", ["product_mock", "baseline_extract"])
def test_scored_run_file_carries_prompt_and_worktree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, state: str | None,
    runner: str,
) -> None:
    """Save the same tree status used in the report and the prompts used at run start."""

    monkeypatch.setattr(evaluation, "_worktree_state", lambda: state)
    cases = evaluation.load_cases(evaluation.DEFAULT_DATASET_PATH)[:1]
    report = evaluation.run_evaluations(
        cases, dataset_path=evaluation.DEFAULT_DATASET_PATH, chroma_dir=tmp_path / "index", runners=[runner],
    )
    path = evaluation.write_results(report, results_path=tmp_path / "answers.jsonl")
    row = json.loads(path.read_text())
    assert len(row["prompt_version"]) == 12
    assert row["prompt_version"] == report.run_details.prompt_version
    assert row["data_version"] == report.run_details.data_version == data_version()
    assert row["worktree_state"] == state == report.run_details.worktree_state
    assert row["answer_provider"] == ""
    assert row["answer_model"] == ""


def test_public_question_loader_and_runner_keep_contracts() -> None:
    """Both packages can use public eval functions with documented inputs and failures."""

    loader = getattr(evaluation, "load_adjudication_cases", None)
    runner = getattr(evaluation, "run_adjudication", None)
    assert callable(loader)
    assert callable(runner)
    for function in (loader, runner):
        assert all(section in function.__doc__ for section in ("Args:", "Returns:", "Raises:"))
    cases = loader(ROOT / "evals/datasets/fresh_adjudication.jsonl")
    assert len(cases) == 18
