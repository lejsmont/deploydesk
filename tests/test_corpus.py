"""Tests that pin the synthetic Ring 1 billing-support corpus contract."""

import re
from pathlib import Path

from deploydesk.ingest import MAX_CHUNK_WORDS, chunk_document

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = PROJECT_ROOT / "data" / "corpus"
DISCOVERY_BRIEF = PROJECT_ROOT / "data" / "discovery-brief.md"
DATA_SOURCES = PROJECT_ROOT / "data" / "data-sources.md"
EVAL_RETRIEVAL_K = 8
MIN_VALID_CORPUS_CHUNKS = 30
T0_NEAR_MISS_DOCS = {
    "refunds-policy-2024-archived.md",
    "concierge-support-plan.md",
    "service-credit-redemption.md",
}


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
    assert T0_NEAR_MISS_DOCS <= {doc.name for doc in docs}


def test_corpus_docs_include_headings_and_policy_body() -> None:
    """Assert each corpus document has a heading and usable body text."""

    docs = sorted(CORPUS_DIR.glob("*.md"))

    assert docs, "corpus should include markdown docs to validate"
    for doc in docs:
        text = doc.read_text(encoding="utf-8")

        assert text.startswith("# "), f"{doc.name} should start with a heading"
        assert len(text.split()) >= 80, f"{doc.name} should contain usable policy detail"


def test_corpus_chunk_count_exceeds_eval_retrieval_window() -> None:
    """Assert retrieval metrics select from a non-trivial corpus."""

    docs = sorted(CORPUS_DIR.glob("*.md"))
    chunks_by_doc: dict[str, int] = {}
    chunks = [
        chunk
        for doc in docs
        for chunk in chunk_document(doc.name, doc.read_text(encoding="utf-8"), MAX_CHUNK_WORDS)
    ]
    for chunk in chunks:
        chunks_by_doc[chunk["doc_id"]] = chunks_by_doc.get(chunk["doc_id"], 0) + 1

    assert len(chunks) >= MIN_VALID_CORPUS_CHUNKS
    assert len(chunks) >= EVAL_RETRIEVAL_K * 3
    assert len(chunks) > EVAL_RETRIEVAL_K
    assert all(count >= 2 for count in chunks_by_doc.values())
    assert all(
        len(chunk["text"].split()) <= MAX_CHUNK_WORDS or "\n\n" not in chunk["text"]
        for chunk in chunks
    )


def test_corpus_source_log_declares_synthetic_public_data() -> None:
    """Assert the log of where each corpus document came from stays current and public-safe."""

    text = DATA_SOURCES.read_text(encoding="utf-8").lower()

    assert "synthetic" in text
    assert "fictional" in text
    assert "no proprietary" in text
    assert "private vendor documentation" in text
    assert "escalation" in text
    assert "near-miss" in text
    assert "superseded" in text


def test_corpus_marks_archived_policy_as_superseded_by_the_current_policy() -> None:
    """Assert historical policy traps cannot be confused with active policy.

    The corpus deliberately includes a retired refund policy so retrieval must tell the
    two apart, which means both documents have to say which version is in force.
    """

    current_policy = (CORPUS_DIR / "refunds-policy.md").read_text(encoding="utf-8").lower()
    archived_policy = (CORPUS_DIR / "refunds-policy-2024-archived.md").read_text(
        encoding="utf-8"
    ).lower()

    assert "supersedes the archived 2024 refund policy" in current_policy
    assert "superseded" in archived_policy
    assert "do not apply it to active customer requests" in archived_policy
    assert re.search(
        r"<!--[ \t]*replaced_by[ \t]*:[ \t]*[^\s>]+[ \t]*-->",
        archived_policy,
    )


def test_corpus_docs_exclude_editorial_metadata() -> None:
    """Assert corpus documents never reveal who wrote them or how they are graded.

    Where a document came from belongs in ``data-sources.md``. A policy may state its product
    scope or superseded status, but must not disclose editorial framing to a
    model that retrieves it.
    """

    prohibited_terms = ("evaluation", "distractor", "fictional", "near-miss", "retrieval trap")
    for doc_path in sorted(CORPUS_DIR.glob("*.md")):
        text = doc_path.read_text(encoding="utf-8").lower()

        assert not any(term in text for term in prohibited_terms), doc_path.name
        assert not re.search(r"^\*\*status:", text, flags=re.MULTILINE), doc_path.name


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
