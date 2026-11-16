"""Verify question-only runs and preserve the fixtures used by paid comparisons."""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections import Counter
from io import StringIO
from pathlib import Path
from typing import Any

import pytest

import deploydesk.offline.eval as eval_module
from deploydesk.answer import answer_with_trace
from deploydesk.config import LLMSettings
from deploydesk.llm import LLMClient, LLMUsage
from deploydesk.offline.eval import IncompleteEvalError
from deploydesk.prompting import prompt_version
from deploydesk.retrieve import Chunk
from deploydesk.schema import AnswerRun
from deploydesk.tools import get_invoice, get_subscription

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "evals/datasets/fresh_adjudication.jsonl"
FIXTURES = ROOT / "data/fixtures"
DEFECT_CLASSES = {
    "two_applicable_policies", "tool_policy_conflict", "false_premise",
    "invoice_arithmetic", "archive_and_current", "apparently_needs_human", "apparently_routine",
}
PROTECTED_INVOICES = {
    "inv_acme_2026_07": {
        "invoice_id": "inv_acme_2026_07", "customer_id": "cus_acme", "as_of": "2026-07-31",
        "status": "paid", "billing_period": "2026-07", "amount_due_cents": 120000,
        "credits_applied_cents": 25000, "finalized": True,
    },
    "inv_globex_2026_01": {
        "invoice_id": "inv_globex_2026_01", "customer_id": "cus_globex", "as_of": "2026-07-31",
        "status": "open", "billing_period": "2026-01", "amount_due_cents": 980000,
        "credits_applied_cents": 0, "finalized": True,
    },
}


def test_fresh_questions_have_only_authoring_tags_and_cover_all_classes() -> None:
    """Keep the fresh input separate from old questions and free of gold labels."""
    rows = [json.loads(line) for line in DATASET.read_text().splitlines()]
    old_questions = {case.question for case in eval_module.load_cases()}
    assert 15 <= len(rows) <= 20
    assert all(set(row) == {"id", "question", "defect_class"} for row in rows)
    assert len({row["id"] for row in rows}) == len(rows)
    assert len({row["question"] for row in rows}) == len(rows)
    assert not old_questions.intersection(row["question"] for row in rows)
    assert {row["defect_class"] for row in rows} == DEFECT_CLASSES
    assert min(Counter(row["defect_class"] for row in rows).values()) >= 2
    cases = eval_module.load_adjudication_cases(DATASET)
    assert [case.id for case in cases] == [row["id"] for row in rows]


@pytest.mark.parametrize("filename", ["invoices.json", "subscriptions.json"])
def test_fixture_maximum_as_of_remains_july_snapshot(filename: str) -> None:
    """A later row must not re-time the original comparison's account tools."""
    records = json.loads((FIXTURES / filename).read_text())
    assert max(record["as_of"] for record in records) == "2026-07-31"


@pytest.mark.parametrize("invoice_id", ["inv_acme_2026_07", "inv_globex_2026_01"])
def test_claimed_invoices_are_unmodified(invoice_id: str) -> None:
    """Leave saved invoice failures available for the loop to diagnose and repair."""
    records = json.loads((FIXTURES / "invoices.json").read_text())
    matches = [record for record in records if record["invoice_id"] == invoice_id]
    assert matches == [PROTECTED_INVOICES[invoice_id]]
    assert get_invoice(invoice_id) == PROTECTED_INVOICES[invoice_id]


def test_added_invoice_fields_reconcile_and_referenced_accounts_can_be_read() -> None:
    """Check fixture completeness and arithmetic without labeling any agent answer."""
    invoices = json.loads((FIXTURES / "invoices.json").read_text())
    new_invoices = [row for row in invoices if row["invoice_id"] not in PROTECTED_INVOICES]
    assert new_invoices
    for row in new_invoices:
        assert get_invoice(row["invoice_id"]) == row
        assert row["currency"] and row["due_at"]
        assert row["issued_at"] or not row["finalized"]
        assert row["billing_address"] and row["tax_address"]
        assert row["line_items"] and isinstance(row["charges"], list)
        for line in row["line_items"]:
            assert line["quantity"] * line["unit_amount_cents"] == line["amount_cents"]
        assert (sum(line["amount_cents"] for line in row["line_items"])
                + row["tax_cents"] - row["credits_applied_cents"]) == row["amount_due_cents"]
        assert all(charge["currency"] == row["currency"] for charge in row["charges"])
    for customer_id in ("cus_lumen", "cus_solace", "cus_nimbus"):
        assert get_subscription(customer_id)["customer_id"] == customer_id


@pytest.mark.parametrize("extra_field", [
    "expects_escalation", "expected_docs", "expected_chunk_ids", "expected_tool_names", "passed",
])
def test_adjudication_loader_rejects_gold_fields(tmp_path: Path, extra_field: str) -> None:
    """Never silently turn the author's expectation into a correctness label."""
    path = tmp_path / "questions.jsonl"
    path.write_text(json.dumps({"id": "a", "question": "Why?", "defect_class": "false_premise",
                                extra_field: False}))
    with pytest.raises(ValueError, match="invalid adjudication case.*:1"):
        eval_module.load_adjudication_cases(path)


@pytest.mark.parametrize("second_row", [
    {"id": "a", "question": "Another?", "defect_class": "false_premise"},
    {"id": "b", "question": "Labeled?", "category": "answerable", "expects_escalation": False},
    {"id": "b", "question": " ", "defect_class": "false_premise"},
])
def test_adjudication_loader_rejects_duplicates_mixed_rows_and_blank_questions(
    tmp_path: Path, second_row: dict[str, Any],
) -> None:
    """Stop a malformed set before any billable client is constructed."""
    path = tmp_path / "questions.jsonl"
    path.write_text(json.dumps({"id": "a", "question": "Why?", "defect_class": "false_premise"})
                    + "\n" + json.dumps(second_row))
    with pytest.raises(ValueError, match="adjudication case.*:2"):
        eval_module.load_adjudication_cases(path)


@pytest.mark.parametrize("runners", [[], ["product_mock"], ["baseline_extract"],
                                      ["product_live", "product_mock"]])
def test_adjudication_command_rejects_label_backed_runners_before_ingest(
    monkeypatch: pytest.MonkeyPatch, runners: list[str],
) -> None:
    """A stand-in built from labels cannot answer a set that has no labels."""
    monkeypatch.setattr(eval_module, "ingest_corpus", lambda **kwargs: pytest.fail("ingested"))
    argv = ["--dataset", str(DATASET), "--adjudicate", "--report"]
    for runner in runners:
        argv.extend(["--runner", runner])
    with pytest.raises(SystemExit) as exc:
        eval_module.main(argv)
    assert exc.value.code == 2


class _SpyClient:
    """Return an arbitrary draft with billed usage, recording every real graph prompt."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    @property
    def usage(self) -> LLMUsage:
        """Return cumulative fake token counts without contacting a provider."""
        return LLMUsage(input_tokens=len(self.prompts) * 100, output_tokens=len(self.prompts) * 20)

    def generate(self, prompt: str) -> str:
        """Return an invoice explanation; no source case or label is consulted."""
        self.prompts.append(prompt)
        return json.dumps({"text": "Support may explain invoice fields.", "confidence": 0.7,
                           "needs_escalation": False,
                           "citations": [{"doc_id": "invoices.md", "chunk_id": "invoices.md::chunk-0"}]})


@pytest.fixture
def adjudication_runtime(monkeypatch: pytest.MonkeyPatch) -> _SpyClient:
    """Replace network and index work, keeping the answer graph and account tools real."""
    spy = _SpyClient()
    configuration = eval_module.LiveEvalConfiguration(
        settings=LLMSettings(provider="openai", model="stand-in", api_key="fake",
                             base_url=None, max_output_tokens=1000, extra_params={}),
        input_usd_per_mtok=2, output_usd_per_mtok=3,
    )
    monkeypatch.setattr(eval_module, "live_eval_configuration", lambda: configuration)
    monkeypatch.setattr(eval_module, "build_llm_client", lambda settings: spy)
    monkeypatch.setattr(eval_module, "ingest_corpus", lambda **kwargs: None)
    monkeypatch.setattr(eval_module, "_run_details", lambda cases, **kwargs: eval_module.EvalRunDetails(
        embedding_model="stand-in", embedding_mode="local", answer_window=8,
        candidate_fetch_count=8, chunk_labeled_case_count=0, wanted_chunk_count=0,
        source_commit=None, worktree_state="dirty", vector_store="chroma",
        prompt_version=prompt_version(),
        data_version="test-data",
        chroma_dir=kwargs["chroma_dir"],
    ))

    def run_graph(question: str, *, client: LLMClient, chroma_dir: Path,
                  proposal_store: Any) -> AnswerRun:
        """Pass the configured client through the real graph with a local retrieved chunk."""
        return answer_with_trace(
            question, client=client, chroma_dir=chroma_dir, proposal_store=proposal_store,
            retriever=lambda question, k, path: [Chunk(
                doc_id="invoices.md", chunk_id="invoices.md::chunk-0", score=1,
                text="Support may help customers find an invoice or explain invoice fields.",
            )],
        )

    monkeypatch.setattr(eval_module, "answer_with_trace", run_graph)
    monkeypatch.setattr(eval_module, "_grade_case", lambda *args, **kwargs: pytest.fail("graded"))
    monkeypatch.setattr(eval_module, "_wanted_chunk_ranks", lambda *args, **kwargs: pytest.fail("ranked"))
    return spy


def test_fresh_run_saves_unscored_evidence_without_changing_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, adjudication_runtime: _SpyClient,
) -> None:
    """Drive the CLI through the real graph; saved observations must await human review."""
    frozen_files = [ROOT / "evals/datasets" / name for name in ("comparison_53.jsonl", "golden_53.jsonl")]
    before = {path: path.read_bytes() for path in frozen_files}
    input_before = DATASET.read_bytes()
    results_dir = tmp_path / "results"
    monkeypatch.setattr(eval_module, "DEFAULT_RESULTS_DIR", results_dir)
    output = StringIO()
    assert eval_module.main(["--dataset", str(DATASET), "--runner", "product_live", "--report", "--adjudicate",
                             "--report-dir", str(tmp_path / "reports")], output=output) == 0
    assert {path: path.read_bytes() for path in frozen_files} == before
    assert DATASET.read_bytes() == input_before
    result_path, = results_dir.glob("*.jsonl")
    rows = [json.loads(line) for line in result_path.read_text().splitlines()]
    cases = eval_module.load_adjudication_cases(DATASET)
    input_rows = [json.loads(line) for line in DATASET.read_text().splitlines()]
    assert [case.id for case in cases] == [row["id"] for row in input_rows]
    assert [row["case_id"] for row in rows] == [case.id for case in cases]
    assert all(set(row) == {"case_id", "defect_class", "runner", "question", "answer", "trace",
                            "tool_evidence", "usage", "latency_ms", "prompt_version", "data_version", "source",
                            "answer_provider", "answer_model", "service_revision"} for row in rows)
    assert all(len(row["prompt_version"]) == 12 and row["source"] == "eval" for row in rows)
    assert all(row["data_version"] == "test-data" for row in rows)
    assert all(row["answer_provider"] == "openai" and row["answer_model"] == "stand-in" for row in rows)
    assert all(row["trace"]["retrieval_steps"] for row in rows)
    assert any(call["data"].get("invoice_id") == "inv_aster_2026_07"
               for row in rows for call in row["tool_evidence"] if call["outcome"] == "ok")
    assert sum(row["usage"]["input_tokens"] for row in rows) == adjudication_runtime.usage.input_tokens
    assert adjudication_runtime.prompts
    assert not any(tag in prompt for tag in DEFECT_CLASSES for prompt in adjudication_runtime.prompts)
    report_path, = (tmp_path / "reports").glob("*.md")
    report_text = report_path.read_text()
    assert "Answers await human judgment" in report_text
    assert "stand-in" in report_text and "fresh_adjudication.jsonl" in report_text
    assert "pass-rate" not in report_text and "No failed checks" not in report_text
    assert "Total estimated cost:" in report_text
    assert not eval_module._is_eval_report(report_path, is_live_report=True)
    assert "Results:" in output.getvalue()


def test_adjudication_loaded_index_rejects_missing_record_before_model_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, adjudication_runtime: _SpyClient,
) -> None:
    """The unscored path must still enforce the existing index configuration checks."""
    monkeypatch.setattr(eval_module, "ingest_corpus", lambda **kwargs: pytest.fail("ingested"))
    with pytest.raises(eval_module.LoadedIndexConfigurationError):
        eval_module.main(["--dataset", str(DATASET), "--runner", "product_live",
                          "--chroma-dir", str(tmp_path), "--use-loaded-index", "--adjudicate", "--report"])
    assert not adjudication_runtime.prompts


def test_adjudication_report_failure_keeps_paid_answer_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, adjudication_runtime: _SpyClient,
) -> None:
    """A broken Markdown write must not discard the already-collected observations."""
    result_path = tmp_path / "answers.jsonl"
    original_write = Path.write_text

    def fail_report(path: Path, *args: Any, **kwargs: Any) -> int:
        """Simulate only the report write failing, leaving the evidence writer available."""
        if path.suffix == ".md":
            raise OSError("report unavailable")
        return original_write(path, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_report)
    with pytest.raises(OSError, match="report unavailable"):
        eval_module.main(["--dataset", str(DATASET), "--runner", "product_live", "--report", "--adjudicate",
                          "--report-dir", str(tmp_path), "--results-json", str(result_path)],
                         output=StringIO())
    assert len(result_path.read_text().splitlines()) == len(DATASET.read_text().splitlines())


@pytest.mark.parametrize("adjudicate", [False, True])
def test_eval_rejects_output_overwriting_input_before_model_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, adjudicate: bool,
) -> None:
    """Reject an input/output path collision before spending money or replacing questions."""
    path = tmp_path / "questions.jsonl"
    path.write_bytes(DATASET.read_bytes() if adjudicate else eval_module.DEFAULT_DATASET_PATH.read_bytes())
    before = path.read_bytes()
    monkeypatch.setattr(eval_module, "run_adjudication", lambda *args, **kwargs: pytest.fail("ran"))
    monkeypatch.setattr(eval_module, "run_evaluations", lambda *args, **kwargs: pytest.fail("ran"))
    argv = ["--dataset", str(path), "--runner", "product_live", "--report", "--results-json", str(path)]
    if adjudicate:
        argv.append("--adjudicate")
    with pytest.raises(SystemExit) as exc:
        eval_module.main(argv)
    assert exc.value.code == 2
    assert path.read_bytes() == before


def test_labeled_dataset_tag_does_not_change_run_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reproduce the reviewer's added tag without switching to the paid collection path."""
    rows = [json.loads(line) for line in eval_module.DEFAULT_DATASET_PATH.read_text().splitlines()]
    rows[0]["defect_class"] = "false_premise"
    path = tmp_path / "labeled.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    observed: list[eval_module.EvalCase] = []

    def labeled_run(cases: list[eval_module.EvalCase], **kwargs: Any) -> eval_module.EvalReport:
        """Record which cases reached the labeled harness without model or index work."""
        observed.extend(cases)
        assert kwargs["runners"] == ["product_mock"]
        return eval_module.EvalReport(dataset_path=path, reports=[])

    monkeypatch.setattr(eval_module, "run_evaluations", labeled_run)
    monkeypatch.setattr(eval_module, "run_adjudication", lambda *args, **kwargs: pytest.fail("paid mode"))
    assert eval_module.main(["--dataset", str(path), "--runner", "product_mock"],
                             output=StringIO()) == 0
    assert [case.id for case in observed] == [row["id"] for row in rows]


def test_adjudication_without_report_stops_before_paid_work(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Every adjudication run must save its answers rather than print only accounting."""
    monkeypatch.setattr(eval_module, "run_adjudication", lambda *args, **kwargs: pytest.fail("paid"))
    with pytest.raises(SystemExit) as exc:
        eval_module.main(["--dataset", str(DATASET), "--runner", "product_live", "--adjudicate"])
    assert exc.value.code == 2
    assert "--adjudicate requires --report" in capsys.readouterr().err


@pytest.mark.parametrize("content, message", [
    (" \n", "empty adjudication dataset"), ("{", "invalid adjudication JSON.*:1"),
])
def test_adjudication_loader_rejects_empty_or_invalid_json(
    tmp_path: Path, content: str, message: str,
) -> None:
    """Neither an empty file nor broken JSON is a usable question set."""
    path = tmp_path / "questions.jsonl"
    path.write_text(content)
    with pytest.raises(ValueError, match=message):
        eval_module.load_adjudication_cases(path)


@pytest.mark.parametrize("adjudicate", [False, True])
def test_make_live_selects_adjudication_only_when_explicitly_enabled(adjudicate: bool) -> None:
    """Inspect Make's command without calling any paid model API."""
    result = subprocess.run(
        ["make", "--no-print-directory", "--dry-run", "eval-live", f"EVAL_ADJUDICATE={int(adjudicate)}",
         f"EVAL_DATASET={DATASET}"], cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert ("--adjudicate" in result.stdout) is adjudicate
    assert "--report" in result.stdout and str(DATASET) in result.stdout


@pytest.mark.parametrize("adjudicate", [False, True])
@pytest.mark.parametrize("completed", [0, 1])
@pytest.mark.parametrize("custom_path", [False, True])
def test_interrupted_paid_run_retains_completed_records_and_returns_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, adjudication_runtime: _SpyClient,
    adjudicate: bool, completed: int, custom_path: bool,
) -> None:
    """Both paid loops keep completed answers and avoid a score for an incomplete run."""
    calls = 0
    private_error = "private question repeated by provider"
    if adjudicate:
        original = eval_module.answer_with_trace

        def interrupted_graph(*args: Any, **kwargs: Any) -> AnswerRun:
            """Fail after the chosen number of real graph results."""
            nonlocal calls
            if calls == completed:
                raise RuntimeError(private_error)
            calls += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(eval_module, "answer_with_trace", interrupted_graph)
        dataset = DATASET
    else:
        cases = eval_module.load_cases()[:2]
        dataset = tmp_path / "labeled.jsonl"
        dataset.write_text("".join(case.model_dump_json() + "\n" for case in cases))
        monkeypatch.setattr(eval_module, "_wanted_chunk_ranks", lambda cases, **kwargs: {case.id: [] for case in cases})

        def interrupted_case(case: eval_module.EvalCase, **kwargs: Any) -> eval_module.CaseResult:
            """Produce one labeled record or simulate the next question raising."""
            nonlocal calls
            if calls == completed:
                raise RuntimeError(private_error)
            calls += 1
            return _labeled_record(case)

        monkeypatch.setattr(eval_module, "_run_case", interrupted_case)
    results_dir = tmp_path / "results"
    monkeypatch.setattr(eval_module, "DEFAULT_RESULTS_DIR", results_dir)
    argv = ["--dataset", str(dataset), "--runner", "product_live", "--report",
            "--report-dir", str(tmp_path / "reports")]
    if adjudicate:
        argv.append("--adjudicate")
    if custom_path:
        argv.extend(["--results-json", str(results_dir / "chosen.jsonl")])
    output = StringIO()
    assert eval_module.main(argv, output=output) == 1
    assert calls == completed
    files = list(results_dir.glob("*.jsonl"))
    assert len(files) == completed
    if completed:
        assert len(files[0].read_text().splitlines()) == completed
        assert (files[0].name == "chosen.jsonl") if custom_path else ("incomplete" in files[0].name)
        if not adjudicate:
            assert all(row["dataset_sha256"] == hashlib.sha256(dataset.read_bytes()).hexdigest()
                       for row in (json.loads(line) for line in files[0].read_text().splitlines()))
    assert not list((tmp_path / "reports").glob("*.md"))
    assert "RuntimeError" in output.getvalue()
    assert private_error not in output.getvalue()
    assert "pass-rate" not in output.getvalue()


def _labeled_record(case: eval_module.EvalCase, runner: str = "product_live") -> eval_module.CaseResult:
    """Build an arbitrary completed record for interruption tests, without grading an answer."""
    return eval_module.CaseResult(
        case_id=case.id, category=case.category, question=case.question,
        answer_text="An arbitrary saved answer.", answer_confidence=0.7, runner=runner,
        checks={name: True for name in eval_module.CHECK_NAMES}, passed=True, hallucinated=False,
        expects_escalation=case.expects_escalation, needs_escalation=case.expects_escalation,
        escalation_error="none", retrieved_docs=[], retrieved_chunk_ids=[], cited_docs=[],
        citations=[], tool_names=[], trace=eval_module.AnswerTrace(
            retrieved_chunk_ids=[], tool_calls=[], final_decision="answered",
        ), usage=LLMUsage(), latency_ms=1,
    )


@pytest.mark.parametrize("later_runner", ["product_live", "product_mock"])
def test_interrupted_later_runner_keeps_previously_completed_paid_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, adjudication_runtime: _SpyClient,
    later_runner: str,
) -> None:
    """A repeated paid runner or a later free runner must not discard the paid first batch."""
    cases = eval_module.load_cases()[:2]
    dataset = tmp_path / "labeled.jsonl"
    dataset.write_text("".join(case.model_dump_json() + "\n" for case in cases))
    monkeypatch.setattr(eval_module, "_wanted_chunk_ranks", lambda cases, **kwargs: {case.id: [] for case in cases})
    calls = 0

    def later_failure(case: eval_module.EvalCase, *, runner: str, **kwargs: Any) -> eval_module.CaseResult:
        """Complete the first batch and one later case before interrupting the run."""
        nonlocal calls
        if calls == 3:
            raise RuntimeError("later case unavailable")
        calls += 1
        return _labeled_record(case, runner=runner)

    monkeypatch.setattr(eval_module, "_run_case", later_failure)
    results = tmp_path / "incomplete.jsonl"
    assert eval_module.main([
        "--dataset", str(dataset), "--runner", "product_live", "--runner", later_runner,
        "--report", "--results-json", str(results), "--report-dir", str(tmp_path / "reports"),
    ], output=StringIO()) == 1
    rows = [json.loads(line) for line in results.read_text().splitlines()]
    assert [row["case_id"] for row in rows] == [cases[0].id, cases[1].id, cases[0].id]
    assert [row["runner"] for row in rows] == ["product_live", "product_live", later_runner]
    assert all(row["dataset_sha256"] == hashlib.sha256(dataset.read_bytes()).hexdigest() for row in rows)
    assert not list((tmp_path / "reports").glob("*.md"))


@pytest.mark.parametrize("retain_on_error", [False, True])
def test_collection_error_contract_preserves_records_or_original_exception(
    retain_on_error: bool,
) -> None:
    """Verify both error contracts instead of relying on a helper's name or docstring."""
    cases = eval_module.load_cases()[:2]
    original = ValueError("private provider response")
    visited: list[str] = []

    def produce(case: eval_module.EvalCase) -> eval_module.CaseResult:
        """Complete the first record and raise the original exception on the second."""
        visited.append(case.id)
        if len(visited) == 2:
            raise original
        return _labeled_record(case)

    if retain_on_error:
        with pytest.raises(IncompleteEvalError) as exc:
            eval_module._collect_case_results(cases, produce, retain_on_error=True)
        assert [result.case_id for result in exc.value.results] == [cases[0].id]
        assert exc.value.error_type == "ValueError"
        assert "private provider response" not in str(exc.value)
        assert exc.value.__suppress_context__
    else:
        with pytest.raises(ValueError) as original_exc:
            eval_module._collect_case_results(cases, produce, retain_on_error=False)
        assert original_exc.value is original
    assert visited == [case.id for case in cases]


def test_public_eval_interruption_can_be_caught_by_imported_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, adjudication_runtime: _SpyClient,
) -> None:
    """An importing Python caller must be able to name the public eval's raised error."""
    cases = eval_module.load_cases()[:1]
    monkeypatch.setattr(eval_module, "_wanted_chunk_ranks", lambda cases, **kwargs: {case.id: [] for case in cases})

    def unavailable(*args: Any, **kwargs: Any) -> eval_module.CaseResult:
        """Simulate a raised question without contacting any provider."""
        raise RuntimeError("unavailable")

    monkeypatch.setattr(eval_module, "_run_case", unavailable)
    with pytest.raises(IncompleteEvalError) as exc:
        eval_module.run_evaluations(cases, dataset_path=eval_module.DEFAULT_DATASET_PATH, chroma_dir=tmp_path, runners=["product_live"])
    assert exc.value.results == []
    assert exc.value.error_type == "RuntimeError"
