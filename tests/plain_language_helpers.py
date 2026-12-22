"""Read the category words listed in AGENTS.md, and build the patterns that find them."""

from __future__ import annotations

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

AGENTS_DOC = PROJECT_ROOT / "AGENTS.md"

RULE_HEADING = "## Plain language"

# why: Finished task guides are a record of work already done, read the same way as an old ADR.
SEALED_MILESTONES = (
    "milestone-02-ring1-vertical-slice.md",
    "milestone-03-ring2-production-engineering.md",
    "milestone-04-ring3-orchestration-governance.md",
)

# why: Single-star italics only; the rule text also uses ** for bold, which must not match.
ITALIC_SPAN = re.compile(r"(?<!\*)\*(?!\*)([^*]+)(?<!\*)\*(?!\*)")

def _rule_section() -> str:
    """Return the text of AGENTS.md § Plain language.

    Returns:
        Everything from the rule heading up to the next top-level heading.

    Raises:
        AssertionError: If the heading is gone, so a reworded AGENTS.md cannot quietly
            switch this check off.
    """

    text = AGENTS_DOC.read_text(encoding="utf-8")
    start = text.find(f"\n{RULE_HEADING}")
    assert start >= 0, f"AGENTS.md no longer has a '{RULE_HEADING}' heading for this test to read"
    end = text.find("\n## ", start + 1)
    return text[start : end if end >= 0 else len(text)]

def _listed_words() -> list[str]:
    """Return the words AGENTS.md § Plain language rules out.

    Returns:
        The comma-separated entries of the single italic run in that section.

    Raises:
        AssertionError: If that section does not hold exactly one italic run.
    """

    spans = ITALIC_SPAN.findall(_rule_section())
    assert len(spans) == 1, (
        f"AGENTS.md {RULE_HEADING} must hold exactly one italic word list; found {len(spans)}"
    )
    return [word.strip(" .\n") for word in spans[0].replace("\n", " ").split(",") if word.strip()]

def _word_pattern(word: str) -> re.Pattern[str]:
    """Build the search pattern for one listed word.

    Args:
        word: A single entry from the AGENTS.md list.

    Returns:
        A case-insensitive pattern that also catches the hyphenated spelling, the entry sitting
        inside a longer word, and the usual English ending on any word of a multi-word entry.

        It is a word matcher, not a stemmer, so an ending that rewrites the stem still escapes
        it. Reviewers, not this pattern, are the backstop for those.
    """

    parts = [_inflected(part) for part in re.split(r"[\s\-]+", word.strip())]
    return re.compile(r"[\s\-]+".join(parts), re.IGNORECASE)

def _inflected(part: str) -> str:
    """Return the pattern for one word of a listed entry, allowing its common endings.

    Args:
        part: A single word, already split off a multi-word entry.

    Returns:
        Pattern source matching that word plus an optional English ending.
    """

    stem = re.escape(part)
    if stem.endswith("y"):
        stem = f"{stem[:-1]}(?:y|ies)"
    return rf"{stem}(?:s|es|ly|ally|ness)?"

_PATTERNS = [(word, _word_pattern(word)) for word in _listed_words()]
