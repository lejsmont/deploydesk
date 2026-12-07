"""Tests that pin the synthetic billing-support corpus and read-only scope."""

import re
import shutil
from pathlib import Path

import pytest

from deploydesk.ingest import MAX_CHUNK_WORDS, REPLACEMENT_FIELD_PATTERN, chunk_document
from tests.retrievable_text import assert_no_editorial_metadata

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
DO_NOT_APPLY = "Do not apply it to active customer requests"
CURRENT_VERSION_SECTION = re.compile(
    r"^## Current version[ \t]*\n(.*?)(?=^#{1,2}[ \t]|\Z)", re.MULTILINE | re.DOTALL
)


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


def _assert_archived_pairs(data_dir: Path) -> int:
    docs = {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted((data_dir / "corpus").glob("*.md"))
    }
    pair_count = 0
    for name, text in docs.items():
        for link in REPLACEMENT_FIELD_PATTERN.finditer(text):
            pair_count += 1
            archived_prose = " ".join(text.lower().split())
            assert "was superseded" in archived_prose, f"{name} must say it was superseded"
            assert DO_NOT_APPLY.lower() in archived_prose, f"{name} must say '{DO_NOT_APPLY}'"

            target = link.group("replaced_by")
            assert target in docs, f"{name} names a missing replacement: {target}"
            section = CURRENT_VERSION_SECTION.search(docs[target])
            assert section is not None, f"{target} needs a Current version section"
            current_prose = " ".join(section[1].lower().split())
            assert "supersedes the archived" in current_prose, (
                f"{target} must say it supersedes the archived policy in Current version"
            )
    return pair_count


def test_corpus_archived_documents_and_replacements_explain_which_policy_applies() -> None:
    """Each archived document with a replacement link, and the document it names, say which applies.

    The real corpus must hold at least one such pair, so the rule can't pass on none.
    """

    assert _assert_archived_pairs(CORPUS_DIR.parent) > 0


@pytest.mark.parametrize(
    ("filename", "before", "after", "message"),
    [
        (
            "refunds-policy-2024-archived.md", DO_NOT_APPLY + ".", "", DO_NOT_APPLY,
        ),
        (
            "refunds-policy-2024-archived.md", "was superseded", "was replaced",
            "must say it was superseded",
        ),
        (
            "refunds-policy-2024-archived.md", "replaced_by: refunds-policy.md",
            "replaced_by: absent-policy.md", "names a missing replacement",
        ),
        (
            "refunds-policy.md", "## Current version", "## Policy history",
            "needs a Current version section",
        ),
        (
            "refunds-policy.md", "## Current version", "## Current version\n\n## Policy history",
            "must say it supersedes the archived policy in Current version",
        ),
    ],
    ids=["no-warning", "no-superseded", "missing-replacement", "missing-section", "wrong-section"],
)
def test_archived_pairs_reject_missing_replacement_or_required_wording(
    tmp_path: Path, filename: str, before: str, after: str, message: str,
) -> None:
    """A linked pair must say which policy applies and put that wording in the right place."""

    data_dir = tmp_path / "data"
    corpus_dir = shutil.copytree(CORPUS_DIR, data_dir / "corpus")
    path = corpus_dir / filename
    original = path.read_text(encoding="utf-8")
    assert before in original
    path.write_text(original.replace(before, after), encoding="utf-8")
    with pytest.raises(AssertionError, match=message) as error:
        _assert_archived_pairs(data_dir)
    assert filename in str(error.value)

    path.write_text(original, encoding="utf-8")
    assert _assert_archived_pairs(data_dir) > 0


def test_corpus_docs_exclude_editorial_metadata() -> None:
    """Assert corpus documents never reveal who wrote them or how they are graded.

    Where a document came from belongs in ``data-sources.md``. A policy may state its product
    scope or superseded status, but must not disclose editorial framing to a
    model that retrieves it.
    """

    for doc_path in sorted(CORPUS_DIR.glob("*.md")):
        text = doc_path.read_text(encoding="utf-8").lower()

        assert_no_editorial_metadata(text, label=doc_path.name)


def test_discovery_brief_pins_read_only_scope_and_escalation() -> None:
    """Keep the discovery brief's read-only scope and examples of questions a billing specialist must answer."""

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
