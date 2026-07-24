"""Regression tests for the project README's runnable architecture documentation."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
README = PROJECT_ROOT / "README.md"


def test_readme_documents_ring1_metrics_and_failure_modes() -> None:
    """Assert the README keeps the discriminating deterministic baseline visible."""

    text = README.read_text(encoding="utf-8")

    assert "## Ring 1 Eval Summary" in text
    assert "evals/reports/2026-07-22.md" in text
    assert (
        "| product_mock | 53 | 0.98 | 0.98 | 1.00 | 1.00 | 1.00 | "
        "1.00 | 1.00 | 1.00 | 0.00 | $0.00 |"
    ) in text
    assert (
        "| baseline_extract | 53 | 0.58 | 0.98 | 1.00 | 0.91 | 0.81 | "
        "0.79 | 1.00 | 0.48 | 0.21 | $0.00 |"
    ) in text
    assert "t0_current_refund_over_archived" in text
    assert "superseded 2024 refund policy" in text
    assert "corpus-, tool-, and" in text
    assert "10 of 10 expected read-only tool calls" in text
    assert "recall is 0.48" in text
    assert "retains Chroma" in text
    assert "LangGraph" in text
    assert "gate → plan → act → observe → generate → validate" in " ".join(text.split())
    assert "ADR-0009" in text
    assert "Deficiency" in text
    assert "max_parse_attempts" in text
    assert "ADR-0011" in text


def test_readme_documents_cli_commands_for_agentic_flow() -> None:
    """Assert the README shows the supported CLI entrypoints."""

    text = README.read_text(encoding="utf-8")

    assert "## CLI Commands" in text
    assert 'python -m src.eval --runner product_mock' in text
    assert 'python -m src.eval --report' in text
    assert "### Live-model eval (human-run, billable)" in text
    assert "make eval-live" in text
    assert "LIVE_EVAL_INPUT_USD_PER_MTOK" in text
    assert "LIVE_EVAL_OUTPUT_USD_PER_MTOK" in text
    assert "YYYY-MM-DD-live.md" in text
    assert 'python -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline' in text
    assert (
        'python -m src.cli "What plan and renewal date does cus_acme have for this workspace?"'
        in text
    )
    assert "DEPLOYDESK_LLM_MODEL" in text
    assert "LLM_API_KEY" in text
    assert "python -m src.governance" in text
    assert "python -m src.cli --approve <proposal-id> --actor billing-ops" in text
    assert "python -m src.cli --reject <proposal-id> --actor billing-ops" in text


def test_readme_documents_hash_and_local_embedding_modes() -> None:
    """Assert operators can warm and select the semantic embedding provider safely."""

    text = README.read_text(encoding="utf-8")

    assert "## Embedding modes" in text
    assert "`EMBEDDINGS=hash`" in text
    assert "EMBEDDINGS=local python -m src.ingest" in text
    assert "query-time local loading is cache-only" in text
    assert "ADR-0008" in text


def test_readme_documents_ring2_pgvector_http_run_path() -> None:
    """Assert a new engineer can follow the documented served-store API path.

    The guide must name the standalone ingest command because evaluation is not
    a deployment population mechanism.
    """

    text = README.read_text(encoding="utf-8")

    assert "Ring 2" in text.split("## Local pgvector HTTP run", maxsplit=1)[0]
    assert "## Local pgvector HTTP run" in text
    assert "docker compose up -d db" in text
    local_database_url = "postgresql://deploydesk:deploydesk@localhost:5432/deploydesk"
    assert f"DATABASE_URL={local_database_url} python -m src.governance" in text
    assert f"VECTOR_STORE=pgvector DATABASE_URL={local_database_url} python -m src.ingest" in text
    assert f"VECTOR_STORE=pgvector DATABASE_URL={local_database_url} uvicorn src.app:app --reload" in text
    assert 'curl --fail http://localhost:8000/health' in text


def test_readme_documents_ring3_query_auth_and_rate_limit() -> None:
    """Assert HTTP callers receive the key and limiter contract with the route guide."""

    text = README.read_text(encoding="utf-8")

    assert "X-API-Key" in text
    assert "API_KEY" in text
    assert "RATE_LIMIT_REQUESTS" in text
    assert "RATE_LIMIT_WINDOW_SECONDS" in text
    assert "single Cloud Run instance" in text


def test_readme_documents_cloud_sql_production_population_and_ring2_results() -> None:
    """Assert Cloud Run population credentials and migration results stay visible."""

    text = README.read_text(encoding="utf-8")

    cloud_run_section = text.split("## Cloud Run Deployment (human-run)", maxsplit=1)[1]
    assert "### Production population before first query" in cloud_run_section
    assert "cloud-sql-proxy deploydesk:europe-central2:deploydesk-pg" in cloud_run_section
    assert "postgres:<password>" in cloud_run_section
    assert "postgresql://deploydesk:deploydesk@localhost" not in cloud_run_section.split(
        "### Production population before first query", maxsplit=1
    )[1].split("###", maxsplit=1)[0]
    assert "VECTOR_STORE=pgvector DATABASE_URL='postgresql://postgres:<password>@127.0.0.1:5432/deploydesk'" in cloud_run_section
    assert "DATABASE_URL='postgresql://postgres:<password>@127.0.0.1:5432/deploydesk' python -m src.governance" in cloud_run_section
    assert "python -m src.ingest" in cloud_run_section
    assert "| retrieval parity | same top-8 chunk ids |" in text
    assert "| p50 latency | 3.66 s |" in text
    assert "| cost/run | ~$0.0062 |" in text
