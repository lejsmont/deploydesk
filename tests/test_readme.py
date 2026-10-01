"""Regression tests for the project README's runnable architecture documentation.

The README is organized by task — run it, then test it — with each option written to
be followed end to end (`dev/skills/write-readme.md`). These tests therefore assert
**facts and commands**, not prose: headings are pinned only where the skill mandates
the structure, so wording can improve without breaking the suite.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
README = PROJECT_ROOT / "README.md"
CASES = PROJECT_ROOT / "evals" / "datasets" / "ring1_cases.jsonl"
_PERCENTAGE_PATTERN = re.compile(r"\b\d+(?:\.\d+)?%")
_LOOP_COVERAGE_FLOOR_PATTERN = re.compile(
    r"`make improvement-check`.*?\bat least (?P<percentage>99%)"
)
_ISO_DATE_PATTERN = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_VENDOR_MODEL_PATTERN = re.compile(r"\b[A-Za-z][A-Za-z0-9.-]*\s+`[^`\s]+`")
_DATED_EVAL_ARTIFACT_PATTERN = re.compile(
    r"evals/(?:reports|results)/[^\s`|)]*\d{4}-\d{2}-\d{2}[^\s`|)]*"
)
_DOLLAR_AMOUNT_PATTERN = re.compile(r"\$\d+(?:\.\d+)?")
_DECIMAL_NUMBER_PATTERN = re.compile(r"(?<![\w.-])\d+\.\d+(?![\w.-])")
_MEASURED_DURATION_PATTERN = re.compile(r"\b\d+\.\d+\s*(?:ms|s)\b")
_COUNTED_RATE_PATTERN = re.compile(r"\b\d+\s+of\s+\d+\b")
_FIXED_CASE_COUNT_PATTERN = re.compile(r"\b\d+\s+(?:test\s+)?cases\b")


def _eval_case_ids() -> tuple[str, ...]:
    """Return the current eval case ids in stable error-message order."""

    return tuple(
        sorted(
            json.loads(line)["id"]
            for line in CASES.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    )


def _readme_run_result_findings(text: str) -> list[str]:
    """Return run-specific README findings with their line numbers."""

    findings: list[str] = []
    case_ids = _eval_case_ids()
    in_saved_evidence = False
    for line_number, line in enumerate(text.splitlines(), start=1):
        if line.startswith("## "):
            # why: The README permits historical measurements only under its Recorded measurements heading.
            in_saved_evidence = line == "## Recorded measurements"
        for case_id in case_ids:
            if case_id in line:
                findings.append(f"line {line_number}: eval case id `{case_id}`")

        if in_saved_evidence:
            continue
        for match in _DATED_EVAL_ARTIFACT_PATTERN.finditer(line):
            findings.append(f"line {line_number}: dated eval artifact `{match.group()}`")
        coverage_floor = _LOOP_COVERAGE_FLOOR_PATTERN.search(line)
        for match in _PERCENTAGE_PATTERN.finditer(line):
            # why: The gate's 99% is a setting; measured run rates belong in evals/reports/.
            if coverage_floor and match.span() == coverage_floor.span("percentage"):
                continue
            findings.append(f"line {line_number}: percentage `{match.group()}`")
        for match in _ISO_DATE_PATTERN.finditer(line):
            findings.append(f"line {line_number}: date `{match.group()}`")
        for match in _DOLLAR_AMOUNT_PATTERN.finditer(line):
            findings.append(f"line {line_number}: dollar amount `{match.group()}`")
        for match in _MEASURED_DURATION_PATTERN.finditer(line):
            findings.append(f"line {line_number}: measured duration `{match.group()}`")
        for match in _COUNTED_RATE_PATTERN.finditer(line):
            findings.append(f"line {line_number}: counted rate `{match.group()}`")
        for match in _FIXED_CASE_COUNT_PATTERN.finditer(line):
            findings.append(f"line {line_number}: fixed case count `{match.group()}`")

        decimal_numbers = _DECIMAL_NUMBER_PATTERN.findall(line)
        if line.lstrip().startswith("|") and len(decimal_numbers) >= 2:
            findings.append(
                f"line {line_number}: numeric result table row with "
                f"{', '.join(decimal_numbers)}"
            )
    return findings


def _assert_readme_carries_no_run_result(text: str) -> None:
    """Assert README text contains no result from one particular run."""

    findings = _readme_run_result_findings(text)
    assert not findings, "README carries run-specific results:\n" + "\n".join(findings)


def test_readme_leads_with_run_and_test_sections() -> None:
    """Assert the task-first structure the README skill requires stays intact.

    Ordering is asserted because a reader who cannot find "how do I run this"
    above the reference material is the failure this structure exists to prevent.
    """

    text = README.read_text(encoding="utf-8")

    run_index = text.index("# How to run it")
    test_index = text.index("# How to test it")
    assert run_index < test_index
    assert test_index < text.index("# Settings reference")
    # why: Each option must state its own prerequisites; that promise is what makes
    # an option followable without reading the rest of the document.
    assert text.count("**You need:**") >= 8


def test_readme_says_what_each_scored_run_proves_and_where_it_falls_short() -> None:
    """Assert the README explains the runners and the gaps without quoting a run.

    The scores themselves live in ``evals/reports/`` and are read in ``LEARNINGS.md``.
    What the README still owes a reader is which runner proves what — the stand-in
    model proves the machinery, not answer quality — and where the system is known
    to be weak, so neither is lost when the numbers move out.
    """

    text = README.read_text(encoding="utf-8")

    assert "## Where it currently falls short" in text
    assert "evals/reports/" in text
    for runner in ("product_mock", "product_live", "baseline_extract"):
        assert f"**`{runner}`**" in text
    assert "not** a claim about how good a real model's answers are" in text
    assert "the row the automated gate checks" in text
    assert "never the gate" in text
    # why: These five gaps are the honest part of the page; losing one to an edit
    # would leave a scoreboard with no failure modes beside it.
    assert "Retrieval improved in one narrow setup" in text
    assert "Hash-mode summaries performed" in text
    assert "default hash load stays plain" in text
    assert "Answer review stays off by default" in text
    gaps = text.split("## Where it currently falls short", 1)[1]
    assert "No improvement case has closed end to end" in gaps
    assert "no missed handoffs" not in gaps
    assert "Code checks still cannot read cited text" in text
    assert "simple fallback breaks on multi-document questions" in text


def test_readme_explains_the_agent_action_budget_and_retry() -> None:
    """Assert the answer-or-abstain behavior stays visible without internal jargon.

    The README owns behavior; `docs/ARCHITECTURE.md` owns the graph topology and the
    identifiers, so these assert the described behavior plus the ADR links.
    """

    text = README.read_text(encoding="utf-8")

    assert "at most three look-ups per\nquestion" in text
    assert "one repair call after the initial reply" in text
    assert "cut-off reply spends that same call with more reply room" in text
    assert "declines to answer rather than shipping a guess" in text
    assert "ADR-0009" in text
    assert "ADR-0011" in text


def test_readme_documents_cli_commands_for_agentic_flow() -> None:
    """Assert the README shows the supported CLI entrypoints."""

    text = README.read_text(encoding="utf-8")

    assert "# What the commands do" in text
    assert "python3 -m src.eval --runner product_mock" in text
    assert "python3 -m src.eval --report" in text
    assert "python3 -m src.summarize_chunks --count" in text
    assert "python3 -m src.summarize_chunks --confirm-paid-api" in text
    assert "python3 -m src.ingest --no-chunk-summaries" in text
    assert "python3 -m src.ingest --chunk-summaries <path>" in text
    assert "python3 -m src.eval --use-loaded-index --report" in text
    assert "one call per current chunk" in text
    assert "saves a sibling `.partial` file" in text
    assert "full-corpus hash before skipping calls already" in text
    assert "both Chroma and PostgreSQL use the adopted summary file" in text
    assert "either record before it scores the store" in text
    assert re.search(r"exact\s+retrieved text seen by the answerer", text)
    assert "report name the file and its SHA-256" in text
    assert "The checked-in file says `claude-haiku-4-5-20251001` wrote these lines." in text
    assert "one small synthetic corpus" in text
    assert "one embedding model" in text
    assert "one model on one day" in text
    assert re.search(r"Different\s+summary lines can produce different rankings", text)
    assert "PostgreSQL keeps one row in its database" in text
    summary_section = text.split("## Using one-line chunk summaries", maxsplit=1)[1]
    summary_section = summary_section.split("# What the commands do", maxsplit=1)[0]
    assert "No model-provider API key is needed to load or score" in summary_section
    assert "Steps 1 through 3 below also need" in summary_section
    assert "## Test option 4 — Quality scores with a real model" in text
    assert "make eval-live" in text
    assert "LIVE_EVAL_INPUT_USD_PER_MTOK" in text
    assert "LIVE_EVAL_OUTPUT_USD_PER_MTOK" in text
    assert "python3 -m src.judge --results evals/results/YYYY-MM-DDTHHMMSS.ffffffZ-live.jsonl" in text
    assert "export JUDGE_PROVIDER=openai" in text
    assert "export JUDGE_API_KEY=<judge-provider-api-key>" in text
    assert "export JUDGE_BASE_URL=<judge-openai-compatible-base-url>" in text
    assert "JUDGE_MODEL" in text
    assert "JUDGE_INPUT_USD_PER_MTOK" in text
    assert "JUDGE_OUTPUT_USD_PER_MTOK" in text
    assert "YYYY-MM-DDTHHMMSS.ffffffZ-live.md" in text
    assert "--refresh-judge-hash" in text
    assert "comparison cannot run until those columns are filled" not in text
    # why: A raw case failure does not invalidate a complete human-label comparison, while a
    # failed tail can make both the overall coverage and the labelled sample incomplete.
    assert 'the "Human-label rate sample coverage" line must show the same count' in text
    assert 'read the "Result status" completion pattern' in text
    assert "Re-run a failed-tail pass" in text
    assert "writes a `-2` suffix" in text
    assert "python3 -m src.validate sample" in text
    assert "python3 -m improvement_loop.diagnose" in text
    assert "python3 -m improvement_loop.improve scan" in text
    assert "python3 -m improvement_loop.improve decide" in text
    assert "python3 -m improvement_loop.improve plan" in text
    assert "python3 -m improvement_loop.improve approve-plan" in text
    assert "python3 -m improvement_loop.improve brief" in text
    assert "python3 -m improvement_loop.improve ingest" in text
    assert "python3 -m improvement_loop.improve view" in text
    assert "dev/prompts/codex/dd-plan.md" in text
    assert "dev/prompts/codex/dd-implement.md" in text
    assert "${CODEX_HOME:-$HOME/.codex}/prompts" in text
    assert "If this Codex version has no custom prompts" in text
    assert "git diff master" in text
    assert "--implementer-prompt \"<text>\"" in text
    assert "--expected-effect increase\\|decrease" in text
    assert "improvement_loop/data/loop/events.jsonl" in text
    assert "IMPROVEMENT_LOOP_DIR" in text
    assert "evals/labels/judge-validation-YYYY-MM-DD.meta.json" in text
    assert "evals/labels/judge-validation-YYYY-MM-DD.jsonl" in text
    assert "YYYY-MM-DD-label-worksheet.md" in text


def test_readme_says_improve_scan_needs_a_single_runner_result_file() -> None:
    """Assert the scan example cannot be mistaken for diagnose's multi-runner command."""

    text = README.read_text(encoding="utf-8")
    scan_section = text[
        text.index("Make a review worksheet") : text.index("python3 -m improvement_loop.improve decide")
    ]

    assert "YYYY-MM-DD-live.jsonl" in scan_section
    assert "YYYY-MM-DDTHHMMSS.ffffffZ-live.jsonl" not in scan_section
    assert "requires a single-runner\nresult file" in scan_section
    assert "--judge evals/results/YYYY-MM-DD-judge.jsonl" in text
    assert "every\nfailed case and every case with at least one recorded tool call" in text
    assert "draws from\nthe other passing cases until it reaches 25" in text
    assert "`needs_escalation` values and notes for cases that stay selected" in text
    assert "change which cases are in the 25-case rate sample" in text
    assert "--fixtures-dir data/fixtures" in text
    assert 'python3 -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline' in text
    assert (
        'python3 -m src.cli "What plan and renewal date does cus_acme have for this workspace?"'
        in text
    )
    assert "DEPLOYDESK_LLM_MODEL" in text
    assert "LLM_API_KEY" in text
    assert "python3 -m src.governance" in text
    assert "python3 -m src.cli --approve <id> --actor billing-ops" in text
    assert "python3 -m src.cli --reject <id> --actor billing-ops" in text


def test_readme_lists_every_runtime_model_setting_and_marks_optional_ones() -> None:
    """Assert the settings table covers the provider choices for both model callers."""

    text = README.read_text(encoding="utf-8")

    for setting_name in (
        "LLM_PROVIDER",
        "LLM_BASE_URL",
        "LLM_MAX_OUTPUT_TOKENS",
        "LLM_OUTPUT_TOKEN_PARAMETER",
        "LLM_EXTRA_PARAMS",
        "JUDGE_PROVIDER",
        "JUDGE_API_KEY",
        "JUDGE_BASE_URL",
        "JUDGE_MAX_OUTPUT_TOKENS",
        "JUDGE_OUTPUT_TOKEN_PARAMETER",
        "JUDGE_EXTRA_PARAMS",
        "IMPROVEMENT_LOOP_DIR",
    ):
        assert f"`{setting_name}`" in text
    for setting_name in (
        "LLM_PROVIDER",
        "LLM_BASE_URL",
        "LLM_MAX_OUTPUT_TOKENS",
        "LLM_OUTPUT_TOKEN_PARAMETER",
        "LLM_EXTRA_PARAMS",
        "JUDGE_PROVIDER",
        "JUDGE_API_KEY",
        "JUDGE_BASE_URL",
        "JUDGE_MAX_OUTPUT_TOKENS",
        "JUDGE_OUTPUT_TOKEN_PARAMETER",
        "JUDGE_EXTRA_PARAMS",
        "IMPROVEMENT_LOOP_DIR",
    ):
        assert f"| `{setting_name}` | optional" in text


def test_readme_carries_no_result_from_any_particular_run() -> None:
    """Assert the README stays correct when cases, corpus, or fixtures change.

    Results belong in ``evals/reports/`` and are explained in ``LEARNINGS.md``
    (`dev/skills/write-readme.md`). A README that names a case id, a measured rate,
    or a dated file goes stale the moment someone edits the dataset, and a reader
    following it cannot tell which parts still apply.
    """

    text = README.read_text(encoding="utf-8")

    _assert_readme_carries_no_run_result(text)
    assert "LEARNINGS.md" in text


@pytest.mark.parametrize(
    ("example", "expected_finding"),
    [
        (
            "Escalation disagreement: 4 of 25 disagree (16%).",
            "percentage `16%`",
        ),
        ("`make improvement-check` reached 99% coverage.", "percentage `99%`"),
        ("Escalation disagreement was 6 of 25.", "counted rate `6 of 25`"),
        ("The suite runs 53 test cases.", "fixed case count `53 test cases`"),
        ("The suite runs 53 cases.", "fixed case count `53 cases`"),
        (
            "| product_live | 53 | 0.81 | 0.98 | $0.1430 |",
            "numeric result table row with 0.81, 0.98, 0.1430",
        ),
        ("Median response time was 3.66 s.", "measured duration `3.66 s`"),
        ("The 2026-08-07 judge report", "date `2026-08-07`"),
        ("verified locally on 2026-07-10", "date `2026-07-10`"),
        (
            "Report: evals/reports/2026-08-07-judge.md",
            "dated eval artifact `evals/reports/2026-08-07-judge.md`",
        ),
        ("The run cost $0.1430.", "dollar amount `$0.1430`"),
        (f"The failing case was {_eval_case_ids()[0]}.", "eval case id"),
    ],
    ids=[
        "rate-with-words",
        "measured-loop-coverage",
        "counted-rate-without-percentage",
        "fixed-test-case-count",
        "fixed-case-count",
        "numeric-score-table",
        "measured-latency",
        "judge-report-date",
        "verification-date",
        "dated-eval-path",
        "dollar-amount",
        "eval-case-id",
    ],
)
def test_readme_result_guard_rejects_run_specific_examples(
    example: str,
    expected_finding: str,
) -> None:
    """Assert each known stale-result shape fails with its location and value."""

    current_readme = README.read_text(encoding="utf-8")
    injected_line = len(current_readme.splitlines()) + 1
    with pytest.raises(AssertionError) as error:
        _assert_readme_carries_no_run_result(f"{current_readme.rstrip()}\n{example}\n")

    message = str(error.value)
    assert f"line {injected_line}" in message
    assert expected_finding in message


def test_readme_result_guard_allows_date_placeholders() -> None:
    """Assert reusable dated output paths remain valid README instructions."""

    _assert_readme_carries_no_run_result(
        "Reports go to evals/reports/YYYY-MM-DD-judge.md."
    )


def test_readme_result_guard_allows_configured_loop_coverage_floor() -> None:
    """Permit the named gate's configured coverage floor in README instructions."""

    _assert_readme_carries_no_run_result(
        "`make improvement-check` requires at least 99% loop source coverage.\n"
        "| `make improvement-check` | Tests with at least 99% source coverage |"
    )


def test_readme_documents_live_eval_dataset_scale_and_dependencies() -> None:
    """Assert a human can size and set up the billable run before spending anything.

    A billable command must state what it will run and how to satisfy its
    dependencies in the same place, or the reader discovers the cost by paying it.
    """

    text = README.read_text(encoding="utf-8")

    live_section = text.split("## Test option 4 — Quality scores with a real model", maxsplit=1)[1]
    live_section = live_section.split("## Test option 5", maxsplit=1)[0]
    assert "evals/datasets/ring1_cases.jsonl" in live_section
    assert "wc -l < evals/datasets/ring1_cases.jsonl" in live_section
    assert not _FIXED_CASE_COUNT_PATTERN.search(live_section)
    assert "EMBEDDINGS=local python3 -m src.ingest" in live_section
    assert "du -sh .fastembed" in live_section
    assert "different model id" in live_section
    assert "does not run the agent\nagain" in live_section
    assert "it does not run a tool" in live_section


def test_readme_documents_hash_and_local_embedding_modes() -> None:
    """Assert operators can warm and select the semantic embedding provider safely."""

    text = README.read_text(encoding="utf-8")

    assert "## The two search modes" in text
    assert "**`hash`** (default)" in text
    assert "EMBEDDINGS=local python3 -m src.ingest" in text
    assert "Loading documents is the only thing allowed to download the model" in text
    assert "you get a clear error" in text
    assert "ADR-0008" in text
    embedding_section = text.split("## The two search modes", maxsplit=1)[1]
    embedding_section = embedding_section.split(
        "## Using one-line chunk summaries", maxsplit=1
    )[0]
    assert "checked-in model-written summary" in embedding_section
    assert "--no-chunk-summaries" in embedding_section


def test_readme_documents_pgvector_http_run_path() -> None:
    """Assert a new engineer can follow the documented served-store API path.

    The guide must name the standalone ingest command because evaluation is not
    a deployment population mechanism.
    """

    text = README.read_text(encoding="utf-8")

    assert "### 2b. With Postgres (the same setup the cloud version uses)" in text
    assert "docker compose up -d db" in text
    local_database_url = "postgresql://deploydesk:deploydesk@localhost:5432/deploydesk"
    assert f"DATABASE_URL={local_database_url} python3 -m src.governance" in text
    assert f"VECTOR_STORE=pgvector DATABASE_URL={local_database_url} python3 -m src.ingest" in text
    assert (
        f"VECTOR_STORE=pgvector DATABASE_URL={local_database_url} uvicorn src.app:app --reload"
        in text
    )
    assert "curl --fail http://localhost:8000/health" in text
    assert "Please issue a refund for the last invoice on cus_acme." in text
    assert "POST http://localhost:8000/proposals/<id>/approve" in text
    assert "POST http://localhost:8000/proposals/<id>/reject" in text
    assert "curl --fail http://localhost:8000/proposals/<id>" in text
    assert "python3 -m src.cli --approve <id> --actor billing-ops" in text
    assert "python3 -m src.cli --reject <id> --actor billing-ops" in text


def test_readme_documents_pgvector_test_model_download() -> None:
    """Assert the PostgreSQL test guide names its first-run model download."""

    text = README.read_text(encoding="utf-8")
    postgres_test_section = text.split("## Test option 2 — Postgres integration tests", maxsplit=1)[1]
    postgres_test_section = postgres_test_section.split("## Test option 3", maxsplit=1)[0]

    assert "internet access on the first run" in postgres_test_section
    assert "BAAI/bge-small-en-v1.5" in postgres_test_section
    assert "about 65 MB" in postgres_test_section
    assert "/tmp/deploydesk-pgvector-reports/" in postgres_test_section
    assert "PGVECTOR_REPORT_DIR" in postgres_test_section
    assert "make stop-pgvector" in postgres_test_section


def test_readme_gives_summary_loads_a_local_postgresql_route() -> None:
    """Assert the summary-load guide names how to start its local PostgreSQL database."""

    text = README.read_text(encoding="utf-8")
    summary_section = text.split("## Using one-line chunk summaries", maxsplit=1)[1]
    summary_section = summary_section.split("# What the commands do", maxsplit=1)[0]

    assert "#2b-with-postgres-the-same-setup-the-cloud-version-uses" in summary_section
    assert "postgresql://deploydesk:deploydesk@localhost:5432/deploydesk" in summary_section


def test_readme_documents_runnable_abstention_with_trace() -> None:
    """Assert readers can deliberately observe a typed no-evidence abstention."""

    text = README.read_text(encoding="utf-8")
    hand_check_section = text.split("## Test option 5 — Try it by hand", maxsplit=1)[1]
    hand_check_section = hand_check_section.split("# Settings reference", maxsplit=1)[0]

    assert "Does DeployDesk sign HIPAA business associate agreements?" in hand_check_section
    assert "python3 -m src.cli" in hand_check_section
    assert "--k 0" in hand_check_section
    assert "decision=abstained" in hand_check_section
    assert "deficiency=missing_evidence" in hand_check_section
    assert (
        "**This makes at least three paid model calls — a few more if the model returns\n"
        "malformed output.**"
    ) in hand_check_section
    assert "ordinary out-of-scope question reaches a person" in hand_check_section
    assert "decision=escalated" in hand_check_section


def test_readme_documents_query_auth_and_rate_limit() -> None:
    """Assert HTTP callers receive the key and limiter contract with the route guide."""

    text = README.read_text(encoding="utf-8")

    assert "X-API-Key" in text
    assert "API_KEY" in text
    assert "RATE_LIMIT_REQUESTS" in text
    assert "RATE_LIMIT_WINDOW_SECONDS" in text
    # why: The limiter's per-instance scope is the documented deployment constraint;
    # losing it invites raising --max-instances and silently multiplying the budget.
    assert "single instance" in text
    assert "--max-instances" in text


def test_readme_documents_cloud_sql_production_population_and_deployed_results() -> None:
    """Assert Cloud Run population credentials and the way to measure the service stay visible."""

    text = README.read_text(encoding="utf-8")

    cloud_run_section = text.split("## Option 4 — Run it on Google Cloud Run", maxsplit=1)[1]
    cloud_run_section = cloud_run_section.split("## Option 5 — Connect a local MCP client", maxsplit=1)[0]
    assert "cloud-sql-proxy deploydesk:europe-central2:deploydesk-pg" in cloud_run_section
    assert "postgres:<password>" in cloud_run_section
    # why: Compose throwaway credentials must never be shown as the production
    # connection string; a copy-paste from here would target the wrong database.
    assert "postgresql://deploydesk:deploydesk@localhost" not in cloud_run_section
    assert (
        "VECTOR_STORE=pgvector DATABASE_URL="
        "'postgresql://postgres:<password>@127.0.0.1:5432/deploydesk'"
    ) in cloud_run_section
    assert (
        "DATABASE_URL='postgresql://postgres:<password>@127.0.0.1:5432/deploydesk' "
        "python3 -m src.governance"
    ) in cloud_run_section
    assert "python3 -m src.ingest" in cloud_run_section
    # why: The measured latency and cost moved to LEARNINGS.md, so what the README owes
    # a reader is the procedure that reproduces them against their own deployment.
    assert "## Measuring the deployed service yourself" in text
    assert "curl --write-out '%{time_total}'" in text
    assert "throw the first one away because it pays the" in text
    assert "make test-pgvector" in text


def test_readme_close_evidence_matches_saved_reports() -> None:
    """Keep the published sample counts and deployment figures tied to saved evidence."""
    text = README.read_text(encoding="utf-8")
    judge = (PROJECT_ROOT / "evals/reports/2026-08-07-judge.md").read_text()
    deployed = (PROJECT_ROOT / "evals/reports/2026-09-07-deployed.md").read_text()
    for count, rate in (("4 of 25", "16%"), ("3 of 25", "12%"), ("1 of 25", "4%")):
        assert count in text and count in judge
        assert rate in text and rate in judge
    for value in ("3.466 s", "$0.0093", "claude-sonnet-5"):
        assert value in text and value in deployed
    assert "has not yet closed a case end to end" in text
    assert "dev/milestones/milestone-07-close-the-loop.md" in text
    assert "earlier model's rates do not validate this model" in text


def test_readme_publishes_the_answer_reviewer_decision_and_tradeoffs() -> None:
    """Tie the optional reviewer behavior and default to its saved comparison."""

    text = README.read_text(encoding="utf-8")
    unwrapped = " ".join(text.split())
    report_path = "evals/reports/2026-09-20-t12-reviewer-comparison.md"
    report = (PROJECT_ROOT / report_path).read_text(encoding="utf-8")
    evidence = text.split("## Recorded measurements", 1)[1].split("\n## ", 1)[0]
    row = next(line for line in evidence.splitlines() if report_path in line)

    assert "A second model can read a checked answer" in unwrapped
    assert "accept it, ask for one revision, or ask for more evidence" in unwrapped
    assert "If that model is unavailable, the checked answer still returns" in unwrapped
    assert "At most two review calls" in unwrapped
    for readme_value, report_value in (
        ("2026-09-20", "2026-09-20"),
        ("Anthropic `claude-sonnet-5`", "Anthropic `claude-sonnet-5`"),
        ("Anthropic `claude-opus-5`", "Anthropic `claude-opus-5`"),
        ("50/53", "50/53"),
        ("48/53", "48/53"),
        ("3,286.030 ms", "3,286.030"),
        ("16,027.800 ms", "16,027.800"),
        ("$0.008563", "$0.008563"),
        ("$0.062926", "$0.062926"),
        ("1/5", "1/5"),
    ):
        assert readme_value in row and report_value in report
    assert "keeps review off by default" in row
    assert "Worktree: modified" in row and "modified in all four reports" in report
    assert "three drafts, three repairs, two reviews" in row


def test_readme_recorded_measurements_name_the_date_vendor_and_model() -> None:
    """Keep every published figure attached to the model run that produced it."""

    text = README.read_text(encoding="utf-8")
    evidence = text.split("## Recorded measurements", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in evidence.splitlines() if line.startswith("| ")][2:]

    assert rows
    for row in rows:
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        assert _ISO_DATE_PATTERN.search(cells[0]), row
        assert _VENDOR_MODEL_PATTERN.search(cells[1]), row

    assert _VENDOR_MODEL_PATTERN.search("OpenAI-compatible `gpt-4.1`")


def test_readme_result_exception_ends_at_the_next_section() -> None:
    """A saved-evidence section must not hide results in later instructions."""
    text = "## Recorded measurements\n16%\n## Instructions\n20%\n"
    findings = _readme_run_result_findings(text)
    assert findings == ["line 4: percentage `20%`"]


def test_readme_saved_evidence_still_rejects_case_ids() -> None:
    """Allow historical rates without allowing dataset case ids into the README."""
    case_id = _eval_case_ids()[0]
    heading = "## Recorded measurements"
    findings = _readme_run_result_findings(f"{heading}\n16% {case_id}\n")
    assert findings == [f"line 2: eval case id `{case_id}`"]


def test_readme_lookup_failures_belong_to_request_behavior() -> None:
    """Keep account failures beside the request workflow, separate from code fixes."""
    text = README.read_text()
    request = text.split("# How the agent decides what to do\n", 1)[1].split("# Security", 1)[0]
    loop = text.split("## The self-improvement loop\n", 1)[1].split("## Test option 5", 1)[0]
    assert "If an account lookup times out" in request
    assert "If an account lookup times out" not in loop


def test_readme_handoff_measurement_names_the_saved_run_and_recall() -> None:
    """Tie the no-missed-handoff claim to the cited run's model and recall column."""
    text = README.read_text()
    evidence = text.split("## Recorded measurements", 1)[1].split("\n## ", 1)[0]
    row = next(line for line in evidence.splitlines() if "no missed handoffs" in line)
    report_path = "evals/reports/2026-08-25T194527.720266Z-live.md"
    report = (PROJECT_ROOT / report_path).read_text()
    assert report_path in row
    assert "2026-08-25" in row
    assert "Anthropic `claude-sonnet-5`" in row
    assert 'provider `anthropic`, model `claude-sonnet-5`' in report
    metrics = report.split("## Metrics\n", 1)[1].split("\n## ", 1)[0]
    lines = metrics.strip().splitlines()
    columns = [cell.strip() for cell in lines[0].strip("|").split("|")]
    values = next(line for line in lines if line.startswith("| product_live |"))
    scores = dict(zip(columns, (cell.strip() for cell in values.strip("|").split("|")), strict=True))
    assert scores["esc recall"] == "1.00"
    assert "escalation recall 1.00" in row
