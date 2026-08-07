"""Regression tests for the project README's runnable architecture documentation.

The README is organized by task — run it, then test it — with each option written to
be followed end to end (`dev/skills/write-readme.md`). These tests therefore assert
**facts and commands**, not prose: headings are pinned only where the skill mandates
the structure, so wording can improve without breaking the suite.
"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
README = PROJECT_ROOT / "README.md"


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


def test_readme_documents_published_eval_metrics_and_failure_modes() -> None:
    """Assert the README keeps mock, live, and fallback results honest and visible."""

    text = README.read_text(encoding="utf-8")

    assert "## Test-case scores" in text
    assert "evals/reports/2026-07-22.md" in text
    assert "evals/reports/2026-07-25-live.md" in text
    assert "| hallucination | total cost |" in text
    assert (
        "| product_mock | 53 | 0.98 | 0.98 | 1.00 | 1.00 | 1.00 | "
        "1.00 | 1.00 | 1.00 | 0.00 | $0.00 |"
    ) in text
    assert (
        "| product_live | 53 | 0.81 | 0.98 | 1.00 | 0.98 | 1.00 | "
        "0.83 | 0.80 | 0.76 | 0.09 | $0.1430 |"
    ) in text
    assert (
        "| baseline_extract | 53 | 0.58 | 0.98 | 1.00 | 0.91 | 0.81 | "
        "0.79 | 1.00 | 0.48 | 0.21 | $0.00 |"
    ) in text
    assert "t0_current_refund_over_archived" in text
    assert "superseded 2024 refund policy" in text
    assert "all 10\n  account look-ups" in text
    assert "(0.48)" in text
    assert "21% of the time" in text
    assert "five expected handoffs" in text
    assert "four times it was not needed" in text
    assert "did not recover" in text
    assert "one citation-support check failure" in text
    assert "does not retain the answer" in text


def test_readme_explains_the_agent_action_budget_and_retry() -> None:
    """Assert the answer-or-abstain behavior stays visible without internal jargon.

    The README owns behavior; `docs/ARCHITECTURE.md` owns the graph topology and the
    identifiers, so these assert the described behavior plus the ADR links.
    """

    text = README.read_text(encoding="utf-8")

    assert "at most three look-ups per\nquestion" in text
    assert "two repair attempts" in text
    assert "declines to answer rather than shipping a guess" in text
    assert "ADR-0009" in text
    assert "ADR-0011" in text


def test_readme_documents_cli_commands_for_agentic_flow() -> None:
    """Assert the README shows the supported CLI entrypoints."""

    text = README.read_text(encoding="utf-8")

    assert "# What the commands do" in text
    assert "python3 -m src.eval --runner product_mock" in text
    assert "python3 -m src.eval --report" in text
    assert "## Test option 4 — Quality scores with a real model" in text
    assert "make eval-live" in text
    assert "LIVE_EVAL_INPUT_USD_PER_MTOK" in text
    assert "LIVE_EVAL_OUTPUT_USD_PER_MTOK" in text
    assert "python3 -m src.judge --results evals/results/YYYY-MM-DD-live.jsonl" in text
    assert "2026-07-31-live.jsonl` was made before questions were saved" in text
    assert "export DEPLOYDESK_LLM_MODEL=<product-anthropic-model-id>" in text
    assert "JUDGE_MODEL" in text
    assert "JUDGE_INPUT_USD_PER_MTOK" in text
    assert "JUDGE_OUTPUT_USD_PER_MTOK" in text
    assert "YYYY-MM-DD-live.md" in text
    assert "6 of 25 (24%)" in text
    assert "1 of 25 (4%)" in text
    assert "oos_payroll_tax" in text
    assert "tool_invoice_status" in text
    assert "python3 -m src.judge --results evals/results/2026-08-01-live.jsonl" in text
    assert "--labels evals/labels/judge-validation-2026-08-01.jsonl" in text
    assert "--refresh-judge-hash" in text
    assert "The checked-in labels contain all retrieved-text and tool decisions." in text
    assert "the after-rates\nwait for the revised prompt's human-run judge pass" in text
    assert "commit the completed labels, metadata, and\nreport before rerunning" in text
    assert "comparison cannot run until those columns are filled" not in text
    assert "python3 -m src.validate sample" in text
    assert "evals/labels/judge-validation-YYYY-MM-DD.meta.json" in text
    assert "evals/labels/judge-validation-YYYY-MM-DD.jsonl" in text
    assert "YYYY-MM-DD-label-worksheet.md" in text
    assert "--judge evals/results/YYYY-MM-DD-judge.jsonl" in text
    assert "every\nfailed case and every case with at least one recorded tool call" in text
    assert "draws from\nthe other passing cases until it reaches 25" in text
    assert "`needs_escalation` values and notes for cases that stay selected" in text
    assert "change which cases are in the 25-case rate sample" in text
    assert "--fixtures-dir data/fixtures" in text
    assert (
        "For the 2026-08-01 earlier cited-text prompt, it reports 5 of 25 escalation\n"
        "disagreements (20%) from `claude-sonnet-5`. A T3c report also publishes"
        in text
    )
    assert (
        "5-of-25 escalation figure from that earlier cited-text prompt, already recorded\n"
        "in `evals/reports/2026-08-01-judge.md`, remains the earlier published result"
        in text
    )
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


def test_readme_documents_live_eval_dataset_scale_and_dependencies() -> None:
    """Assert a human can size and set up the billable run before spending anything.

    A billable command must state what it will run and how to satisfy its
    dependencies in the same place, or the reader discovers the cost by paying it.
    """

    text = README.read_text(encoding="utf-8")

    live_section = text.split("## Test option 4 — Quality scores with a real model", maxsplit=1)[1]
    live_section = live_section.split("## Test option 5", maxsplit=1)[0]
    assert "53 test cases" in live_section
    assert "evals/datasets/ring1_cases.jsonl" in live_section
    assert "EMBEDDINGS=local python3 -m src.ingest" in live_section
    assert "du -sh .fastembed" in live_section
    assert "different model id" in live_section
    assert "does not run the agent again" in live_section


def test_readme_documents_hash_and_local_embedding_modes() -> None:
    """Assert operators can warm and select the semantic embedding provider safely."""

    text = README.read_text(encoding="utf-8")

    assert "## The two search modes" in text
    assert "**`hash`** (default)" in text
    assert "EMBEDDINGS=local python3 -m src.ingest" in text
    assert "Loading documents is the only thing allowed to download the model" in text
    assert "you get a clear error" in text
    assert "ADR-0008" in text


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
    """Assert Cloud Run population credentials and measured results stay visible."""

    text = README.read_text(encoding="utf-8")

    cloud_run_section = text.split("## Option 4 — Run it on Google Cloud Run", maxsplit=1)[1]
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
    assert "| search parity | same top 8 results |" in text
    assert "| median response time | 3.66 s |" in text
    assert "| cost per question | ~$0.0062 |" in text
