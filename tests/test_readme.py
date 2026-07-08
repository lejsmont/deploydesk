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
        "| product_mock | 44 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | "
        "1.00 | 1.00 | 1.00 | 0.00 | $0.00 |"
    ) in text
    assert (
        "| baseline_extract | 44 | 0.64 | 1.00 | 1.00 | 0.95 | 0.82 | "
        "0.77 | 0.90 | 0.50 | 0.20 | $0.00 |"
    ) in text
    assert "2 expanded-corpus cases" in text
    assert "8 of 8 expected read-only tool calls" in text
    assert "9 of 18 expected" in text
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
