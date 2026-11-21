"""Check the rank comparison with saved runs made entirely in temporary folders."""

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from deploydesk.offline.corpus_rank_check import main
from deploydesk.schema import AnswerTrace, CaseResult, WantedChunkRank

WANTED = "refunds.md::chunk-0"
SEEN = "billing.md::chunk-0"
NEW = "payment-methods.md::chunk-2"
FALLBACK_ONLY = "fallback.md::chunk-1"
SETTINGS = {
    "Embedding model": "`BAAI/bge-small-en-v1.5`",
    "Embedding mode": "`local`",
    "Answer window": "8 chunks",
    "Candidate fetch": "32 requested per query",
}
REPORT_MARKER = "<!-- deploydesk-eval-report -->"


def _row(
    question: str = "refund", *, runner: str = "product_mock", window: tuple[str, ...] = (),
    wanted: tuple[tuple[str, int | None], ...] = (), digest: str = "a" * 64, data_version: str = "",
) -> CaseResult:
    """Build a scored result with the same fields the evaluator saves."""

    return CaseResult(
        case_id=question, category="answerable", runner=runner, answer_text="Example answer.",
        answer_confidence=1.0, checks={}, passed=True, hallucinated=False, expects_escalation=False,
        needs_escalation=False, escalation_error="none", retrieved_docs=[],
        retrieved_chunk_ids=list(window), expected_chunk_ids=[chunk for chunk, _ in wanted],
        wanted_chunk_ranks=[WantedChunkRank(chunk_id=chunk, rank=rank) for chunk, rank in wanted],
        cited_docs=[], citations=[], tool_names=[], usage=None, latency_ms=0.0, dataset_sha256=digest,
        data_version=data_version,
        trace=AnswerTrace(retrieved_chunk_ids=list(window), tool_calls=[], final_decision="answered"),
    )


def _save_run(
    root: Path, name: str, rows: list[CaseResult], *, settings: dict[str, str] | None = None,
) -> tuple[Path, Path]:
    """Write one results file and the Markdown report paired with it by name."""

    results = root / "evals" / "results" / f"{name}.jsonl"
    report = root / "evals" / "reports" / f"{name}.md"
    results.parent.mkdir(parents=True, exist_ok=True)
    report.parent.mkdir(parents=True, exist_ok=True)
    results.write_text("".join(row.model_dump_json() + "\n" for row in rows), encoding="utf-8")
    cells = "\n".join(f"| {label} | {value} |" for label, value in (settings or SETTINGS).items())
    report.write_text(
        f"# DeployDesk eval report\n{REPORT_MARKER}\n\n## Run details\n"
        f"| Field | Value |\n| --- | --- |\n{cells}\n\n## Metrics\n",
        encoding="utf-8",
    )
    return results, report


def _run(before: Path, after: Path, *, project_root: Path) -> int:
    """Run the command with the same arguments Make passes, in a test checkout."""

    return main([f"--before={before}", f"--after={after}"], project_root=project_root)


@pytest.mark.parametrize("missing", ["before", "after"])
def test_rank_check_refuses_blank_results_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], missing: str,
) -> None:
    """Require both results paths before writing a rank comparison."""

    results, report = _save_run(tmp_path, "existing", [_row()])
    original = report.read_bytes()
    paths = {"before": str(results), "after": str(results)}
    paths[missing] = ""

    assert main([f"--before={paths['before']}", f"--after={paths['after']}"], project_root=tmp_path) == 2
    captured = capsys.readouterr()
    assert captured.err == "Set both BEFORE and AFTER to results files.\n"
    assert captured.out == ""
    assert list(report.parent.iterdir()) == [report]
    assert report.read_bytes() == original


@pytest.mark.parametrize("after_rank", [9, None], ids=["below-window", "outside-candidates"])
def test_rank_check_wanted_chunk_leaves_writes_both_reports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
    after_rank: int | None,
) -> None:
    """Record a wanted chunk that leaves from the final place in the window."""

    before, before_report = _save_run(tmp_path, "before", [
        _row(window=(WANTED,), wanted=((WANTED, 8),), data_version="abc123def456"),
    ])
    after, after_report = _save_run(tmp_path, "after", [
        _row(window=(NEW,), wanted=((WANTED, after_rank),), data_version="def456abc123"),
    ])

    date_started = datetime.now(UTC).date()
    assert _run(before, after, project_root=tmp_path) == 1

    (markdown_path,) = after_report.parent.glob("*-corpus-growth-ranks.md")
    json_path = markdown_path.with_suffix(".json")
    assert markdown_path.name in {
        f"{date}-corpus-growth-ranks.md" for date in (date_started, datetime.now(UTC).date())
    }
    markdown = markdown_path.read_text(encoding="utf-8")
    data = json.loads(json_path.read_text(encoding="utf-8"))
    expected_rank = after_rank if after_rank is not None else "not in the candidate pool"
    expected_chunk = {
        "question": "refund", "chunk_id": WANTED, "rank_before": 8, "rank_after": expected_rank,
        "in_window_before": True, "in_window_after": False,
    }
    assert data["wanted_chunks"] == [expected_chunk]
    assert data["wanted_chunks_that_left"] == [expected_chunk]
    losses = markdown.split("## Wanted chunks that left the answer window\n")[1]
    assert f"| `refund` | `{WANTED}` | 8 | {expected_rank} | yes | no |" in losses
    assert data["settings"] == {label: value.strip("`") for label, value in SETTINGS.items()}
    assert all(f"| {label} | {value} |" in markdown for label, value in data["settings"].items())
    for name, results, report in [("before", before, before_report), ("after", after, after_report)]:
        digest = hashlib.sha256(results.read_bytes()).hexdigest()
        assert data[name] == {
            "results_path": f"evals/results/{name}.jsonl", "results_sha256": digest,
            "report_path": f"evals/reports/{name}.md",
        }
        assert all(value in markdown for value in data[name].values())
        assert REPORT_MARKER in report.read_text(encoding="utf-8")

    assert all(line in markdown for line in data["rank_movement"] + data["answer_window_edge"])
    assert any(WANTED in line for line in data["answer_window_edge"])
    if after_rank is None:
        assert "a wanted chunk is absent from the candidate pool" in data["rank_movement"][0]
        assert any("(not in the candidate pool)" in line for line in data["answer_window_edge"])
    else:
        assert "| Got worse | 1 |" in data["rank_movement"]

    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.splitlines() == [
        "Wanted chunks that left the answer window: 1.",
        "Questions whose answer window gained a chunk: 1.",
        f"Markdown report: {markdown_path}",
        f"JSON report: {json_path}",
    ]


def test_rank_check_external_run_records_only_file_names(
    tmp_path: Path, tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """Keep external folders out of the Markdown and JSON evidence."""

    external = tmp_path_factory.mktemp("external-account")
    before, before_report = _save_run(external, "external-before", [_row()])
    after, after_report = _save_run(tmp_path, "after", [_row()])

    assert _run(before, after, project_root=tmp_path) == 0

    (markdown_path,) = after_report.parent.glob("*-corpus-growth-ranks.md")
    evidence = json.loads(markdown_path.with_suffix(".json").read_text(encoding="utf-8"))
    assert evidence["before"]["results_path"] == before.name
    assert evidence["before"]["report_path"] == before_report.name
    assert evidence["after"]["results_path"] == "evals/results/after.jsonl"
    assert evidence["after"]["report_path"] == "evals/reports/after.md"

    markdown = markdown_path.read_text(encoding="utf-8")
    assert f"| Before | `{before.name}` |" in markdown
    assert f"| `{before_report.name}` |" in markdown


def test_rank_check_window_changes_use_deploydesk_rows_even_without_wanted_chunks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """List new chunks from DeployDesk only, and derive wanted positions from candidate ranks."""

    before, _ = _save_run(tmp_path, "before", [
        _row(wanted=((WANTED, 8),)),
        _row(runner="baseline_extract", window=(WANTED,), wanted=((WANTED, 8),)),
        _row("no-wanted", window=(SEEN,)),
        _row("no-wanted", runner="baseline_extract", window=(NEW,)),
    ])
    after, report = _save_run(tmp_path, "after", [
        _row(wanted=((WANTED, 8),)),
        _row(runner="baseline_extract", window=(WANTED,), wanted=((WANTED, 8),)),
        _row("no-wanted", window=(NEW, SEEN)),
        _row("no-wanted", runner="baseline_extract", window=(FALLBACK_ONLY,)),
    ])

    assert _run(before, after, project_root=tmp_path) == 0

    (markdown_path,) = report.parent.glob("*-corpus-growth-ranks.md")
    data = json.loads(markdown_path.with_suffix(".json").read_text(encoding="utf-8"))
    assert data["new_answer_window_chunks"] == {
        "no-wanted": [{"chunk_id": NEW, "document": "payment-methods.md"}],
        "refund": [],
    }
    assert data["wanted_chunks_that_left"] == []
    assert data["wanted_chunks"][0]["in_window_after"] is True
    markdown = markdown_path.read_text(encoding="utf-8")
    assert "Answer key still holds (person's reading)" in markdown
    assert f"| `no-wanted` | `{NEW}` (`payment-methods.md`) | not yet read |" in markdown
    assert "| `refund` | None |  |" in markdown
    assert FALLBACK_ONLY not in markdown
    assert capsys.readouterr().out.splitlines()[:2] == [
        "Wanted chunks that left the answer window: 0.",
        "Questions whose answer window gained a chunk: 1.",
    ]


@pytest.mark.parametrize("label", list(SETTINGS))
@pytest.mark.parametrize("missing", [False, True])
def test_rank_check_search_setting_missing_or_different_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
    label: str, missing: bool,
) -> None:
    """Require each of the four settings to agree in the two Run details tables."""

    settings = dict(SETTINGS)
    if missing:
        del settings[label]
    else:
        settings[label] = "another setting"
    before, _ = _save_run(tmp_path, "before", [_row()])
    after, report = _save_run(tmp_path, "after", [_row()], settings=settings)

    assert _run(before, after, project_root=tmp_path) == 2

    captured = capsys.readouterr()
    assert (f"missing {label}" if missing else f"differ for {label}") in captured.err
    assert not captured.out
    assert not list(report.parent.glob("*-corpus-growth-ranks.*"))


@pytest.mark.parametrize(("before_rows", "after_rows", "reason"), [
    ([_row()], [_row(digest="b" * 64)], "different dataset_sha256"),
    ([_row(), _row(runner="baseline_extract", digest="b" * 64)], [_row()], "different dataset_sha256"),
    ([_row(wanted=((WANTED, 1),)), _row(runner="baseline_extract", wanted=((WANTED, 2),))],
     [_row()], "wanted chunk ranks disagree"),
    ([_row(), _row(runner="baseline_extract", wanted=((WANTED, 1),))],
     [_row()], "wanted chunk ranks disagree"),
    ([_row(), _row("absent")], [_row(), _row("absent", runner="baseline_extract")],
     "after.jsonl lacks a product_mock row for absent"),
    ([_row()], [_row(), _row("extra")], "before.jsonl lacks a product_mock row for extra"),
])
def test_rank_check_results_cannot_be_compared_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
    before_rows: list[CaseResult], after_rows: list[CaseResult], reason: str,
) -> None:
    """Reject rows that cannot establish an equivalent run for each question."""

    before, _ = _save_run(tmp_path, "before", before_rows)
    after, report = _save_run(tmp_path, "after", after_rows)

    assert _run(before, after, project_root=tmp_path) == 2

    assert reason in capsys.readouterr().err
    assert not list(report.parent.glob("*-corpus-growth-ranks.*"))


@pytest.mark.parametrize(("kind", "contents", "reason"), [
    ("report", None, "Could not read eval report"),
    ("report", b"\xff", "Could not read eval report"),
    ("report", b"# Different report\n", "Eval report marker missing"),
    ("results", None, "Could not read results file"),
    ("results", b"\xff", "Could not read results file"),
    ("results", b"{\n", "invalid result"),
])
def test_rank_check_input_cannot_be_read_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
    kind: str, contents: bytes | None, reason: str,
) -> None:
    """Report the file that needs to be restored before comparing the runs."""

    before, _ = _save_run(tmp_path, "before", [_row()])
    after, report = _save_run(tmp_path, "after", [_row()])
    broken = report if kind == "report" else after
    if contents is None:
        broken.unlink()
    else:
        broken.write_bytes(contents)

    assert _run(before, after, project_root=tmp_path) == 2

    error = capsys.readouterr().err
    assert reason in error and broken.name in error
    assert not list(report.parent.glob("*-corpus-growth-ranks.*"))


def test_rank_check_invalid_window_size_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Require a size that can be used to check which ranks fit."""

    settings = {**SETTINGS, "Answer window": "several chunks"}
    before, _ = _save_run(tmp_path, "before", [_row()], settings=settings)
    after, report = _save_run(tmp_path, "after", [_row()], settings=settings)

    assert _run(before, after, project_root=tmp_path) == 2

    assert "invalid Answer window" in capsys.readouterr().err
    assert not list(report.parent.glob("*-corpus-growth-ranks.*"))


def test_rank_check_replaces_the_utc_days_report_pair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Replace both reports on a repeat run, or keep both when a file cannot be written."""

    clock = Mock()
    clock.now.return_value = datetime(2026, 1, 2, tzinfo=UTC)
    monkeypatch.setattr("deploydesk.offline.corpus_rank_check.datetime", clock)
    before, _ = _save_run(tmp_path, "before", [_row()])
    after, report = _save_run(tmp_path, "after", [_row()])
    markdown = report.parent / "2026-01-02-corpus-growth-ranks.md"
    json_path = markdown.with_suffix(".json")

    markdown.write_text("Existing report", encoding="utf-8")
    json_path.mkdir()
    assert _run(before, after, project_root=tmp_path) == 2
    assert markdown.read_text(encoding="utf-8") == "Existing report"

    json_path.rmdir()
    json_path.write_text("Existing report", encoding="utf-8")
    assert _run(before, after, project_root=tmp_path) == 0
    assert "# Corpus growth rank check" in markdown.read_text(encoding="utf-8")
    assert json.loads(json_path.read_text(encoding="utf-8"))["wanted_chunks_that_left"] == []
    clock.now.assert_called_with(UTC)


def test_rank_check_make_target_passes_both_paths_to_shim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise the documented command from Make through to the saved reports."""

    before, _ = _save_run(tmp_path, "before with spaces", [_row()])
    after, report = _save_run(tmp_path, "after with spaces", [_row()])
    monkeypatch.setenv("PYTHONPROFILEIMPORTTIME", "1")

    args = ["make", "--no-print-directory", "corpus-rank-check", f"PYTHON={sys.executable}"]
    completed = subprocess.run([*args, f"BEFORE={before}", f"AFTER={after}"], capture_output=True, text=True)

    assert completed.returncode == 0, completed.stderr
    assert "deploydesk.offline.corpus_rank_check" in completed.stderr
    assert "chromadb" not in completed.stderr
    assert "onnxruntime" not in completed.stderr
    assert len(list(report.parent.glob("*-corpus-growth-ranks.*"))) == 2
    for before_arg, after_arg in [(before, ""), ("", after)]:
        missing = subprocess.run([*args, f"BEFORE={before_arg}", f"AFTER={after_arg}"], capture_output=True, text=True)
        assert missing.returncode == 2
        assert "Set both BEFORE and AFTER to results files." in missing.stderr
