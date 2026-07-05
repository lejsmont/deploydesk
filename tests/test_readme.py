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
