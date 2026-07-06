"""Tests for the project README's Ring 1 exit-criteria summary."""

from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
README = PROJECT_ROOT / "README.md"


def test_readme_documents_ring1_metrics_and_failure_modes() -> None:
    """Assert the README keeps the Month 2 eval numbers visible."""

    text = README.read_text(encoding="utf-8")

    assert "## Ring 1 Eval Summary" in text
    assert (
        "| product_mock | 29 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | "
        "1.00 | 1.00 | 1.00 | 0.00 | $0.00 |"
    ) in text
    assert (
        "| baseline_extract | 29 | 0.66 | 1.00 | 1.00 | 0.93 | 0.83 | "
        "0.83 | 0.90 | 0.69 | 0.14 | $0.00 |"
    ) in text
    assert "2 of 10 answerable cases" in text
    assert "5 of 5 expected read-only tool calls" in text
    assert "4 of 13 expected" in text
    assert "Chroma local" in text
    assert "framework-free" in text


def test_readme_documents_cli_commands_for_agentic_flow() -> None:
    """Assert the README shows the supported CLI entrypoints."""

    text = README.read_text(encoding="utf-8")

    assert "## CLI Commands" in text
    assert 'python -m src.eval --runner product_mock' in text
    assert 'python -m src.eval --report' in text
    assert 'python -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline' in text
    assert (
        'python -m src.cli "What plan and renewal date does cus_acme have for this workspace?"'
        in text
    )
    assert "DEPLOYDESK_LLM_MODEL" in text
    assert "ANTHROPIC_API_KEY" in text
