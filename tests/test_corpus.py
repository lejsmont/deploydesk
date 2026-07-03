"""Tests that pin the synthetic Ring 1 billing-support corpus contract."""

import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = PROJECT_ROOT / "data" / "corpus"
DISCOVERY_BRIEF = PROJECT_ROOT / "data" / "discovery-brief.md"


def test_corpus_contains_enough_markdown_policy_docs() -> None:
    """Assert the corpus includes the minimum expected policy documents."""

    docs = sorted(CORPUS_DIR.glob("*.md"))

    assert len(docs) >= 6
    assert {doc.name for doc in docs} >= {
        "refunds-policy.md",
        "proration.md",
        "cancellation.md",
        "invoices.md",
    }


def test_corpus_docs_include_headings_and_policy_body() -> None:
    """Assert each corpus document has a heading and usable body text."""

    docs = sorted(CORPUS_DIR.glob("*.md"))

    assert docs, "corpus should include markdown docs to validate"
    for doc in docs:
        text = doc.read_text(encoding="utf-8")

        assert text.startswith("# "), f"{doc.name} should start with a heading"
        assert len(text.split()) >= 80, f"{doc.name} should contain usable policy detail"


def test_discovery_brief_pins_read_only_scope_and_escalation() -> None:
    """Assert the discovery brief preserves Ring 1 scope and escalation triggers."""

    text = DISCOVERY_BRIEF.read_text(encoding="utf-8").lower()
    words = set(re.findall(r"[a-z-]+", text))

    assert "read-only" in text
    assert "refund" in text, "brief should prohibit refund handling in Ring 1"
    assert {"create", "update", "delete"} <= words
    assert "escalat" in text, "brief should define when to escalate"
    assert any(
        trigger in text
        for trigger in (
            "state-changing",
            "account-specific",
            "signed order",
            "fraud",
            "legal",
            "tax",
        )
    ), "brief should include concrete escalation triggers"
