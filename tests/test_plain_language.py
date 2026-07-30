"""Check that every file names the concrete thing instead of a category word.

The word list lives in `AGENTS.md` § Plain language and is read from there, so that heading is
the only place the words are defined and the two can never drift apart. Markdown is checked as
prose only: fenced blocks, backticked spans, and link targets are code, not writing.

Two records are sealed rather than exempt, because AGENTS.md forbids rewriting either one:
ADRs up to `SEALED_ADR_THROUGH`, and `LEARNINGS.md` from `SEALED_LEARNINGS_FROM` downwards.
"""

from __future__ import annotations

import ast
import io
import re
import tokenize
from collections.abc import Iterator
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
AGENTS_DOC = PROJECT_ROOT / "AGENTS.md"
RULE_HEADING = "## Plain language"

# why: AGENTS.md says nobody rewrites an ADR or an old log entry, so the check starts after them.
SEALED_ADR_THROUGH = 12
SEALED_LEARNINGS_FROM = "## 2026-07-30 — Persisted trace schemas must evolve additively"
# why: Finished task guides are a record of work already done, read the same way as an old ADR.
SEALED_MILESTONES = (
    "milestone-02-ring1-vertical-slice.md",
    "milestone-03-ring2-production-engineering.md",
    "milestone-04-ring3-orchestration-governance.md",
)

# why: Single-star italics only; the rule text also uses ** for bold, which must not match.
ITALIC_SPAN = re.compile(r"(?<!\*)\*(?!\*)([^*]+)(?<!\*)\*(?!\*)")
ADR_NUMBER = re.compile(r"^(\d{4})-")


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


def _offences(text: str, line: int, source: Path) -> list[str]:
    """Return one report line per listed word found in a piece of prose.

    Args:
        text: Prose with code already removed.
        line: Line number to report against.
        source: File the prose came from.

    Returns:
        Report lines shaped ``path:line — word``, empty when the prose is clean.
    """

    relative = source.relative_to(PROJECT_ROOT)
    return [
        f"{relative}:{line} — {word}"
        for word, pattern in _PATTERNS
        if pattern.search(text)
    ]


def _python_prose(path: Path) -> Iterator[tuple[int, str]]:
    """Yield every comment and docstring in one Python file.

    Args:
        path: Python file to read.

    Yields:
        Line number and prose. Identifiers and ordinary strings are skipped: they are code.
    """

    source = path.read_text(encoding="utf-8")
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT:
            yield token.start[0], token.string
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            docstring = ast.get_docstring(node)
            if docstring:
                yield getattr(node, "lineno", 1), docstring


def _markdown_prose(text: str) -> Iterator[tuple[int, str]]:
    """Yield the prose lines of a Markdown file.

    Args:
        text: Whole file.

    Yields:
        Line number and the line with fenced blocks, backticked spans, and link targets
        removed, because those carry filenames and identifiers rather than writing.
    """

    inside_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith("```"):
            inside_fence = not inside_fence
            continue
        if inside_fence:
            continue
        without_code = re.sub(r"`[^`]*`", " ", line)
        yield number, re.sub(r"\]\([^)]*\)", "] ", without_code)


def _checked_markdown() -> Iterator[Path]:
    """Yield every Markdown file this check covers.

    Yields:
        Repository-root docs plus everything under `docs/` and `dev/`, minus the sealed ADRs
        and the finished task guides.
    """

    paths = [*sorted(PROJECT_ROOT.glob("*.md"))]
    for folder in ("docs", "dev"):
        paths.extend(sorted((PROJECT_ROOT / folder).rglob("*.md")))
    for path in paths:
        number = ADR_NUMBER.match(path.name)
        # why: 0000 is the live template every new ADR is copied from, so it is never sealed.
        if path.parent.name == "adr" and number and 1 <= int(number.group(1)) <= SEALED_ADR_THROUGH:
            continue
        if path.name in SEALED_MILESTONES:
            continue
        yield path


def _readable_text(path: Path) -> str:
    """Return the part of a Markdown file that this check reads.

    Args:
        path: Markdown file.

    Returns:
        The whole file, except that `LEARNINGS.md` stops at the sealed entry and `AGENTS.md`
        drops the word list itself — the list defines the rule, so it cannot break it.
    """

    text = path.read_text(encoding="utf-8")
    if path == PROJECT_ROOT / "LEARNINGS.md":
        sealed = text.find(SEALED_LEARNINGS_FROM)
        return text[:sealed] if sealed >= 0 else text
    if path == AGENTS_DOC:
        listed = ITALIC_SPAN.search(_rule_section())
        assert listed is not None
        return text.replace(listed.group(0), " ")
    return text


_PATTERNS = [(word, _word_pattern(word)) for word in _listed_words()]


def test_agents_md_still_defines_the_word_list() -> None:
    """Assert the list this check depends on is present and holds real entries."""

    words = _listed_words()

    assert len(words) >= 10
    assert "predicate" in words
    assert all(word == word.lower() for word in words)


def test_learnings_seal_still_points_at_a_real_entry() -> None:
    """Assert the sealed log entry exists, so the cut never silently skips the whole file."""

    text = (PROJECT_ROOT / "LEARNINGS.md").read_text(encoding="utf-8")

    assert SEALED_LEARNINGS_FROM in text


def test_every_file_names_the_concrete_thing() -> None:
    """Assert no comment, docstring, or Markdown line uses a word AGENTS.md rules out."""

    found: list[str] = []
    for folder in ("src", "tests"):
        for path in sorted((PROJECT_ROOT / folder).rglob("*.py")):
            for line, prose in _python_prose(path):
                found.extend(_offences(prose, line, path))
    for path in _checked_markdown():
        for line, prose in _markdown_prose(_readable_text(path)):
            found.extend(_offences(prose, line, path))

    assert not found, "Say the concrete thing instead:\n" + "\n".join(found)
