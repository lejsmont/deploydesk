"""Check the plain-language rules in Markdown and Python prose, and the terms in reader documents.

The category-word check reads the Markdown that `_checked_markdown()` returns, and the comments
and docstrings in `src/`, `tests/`, `improvement_loop/` and `prompt_loop/`. The terms check reads the reader
documents. Both read their lists from `AGENTS.md` § Plain language, which defines them.

Markdown counts as prose, except fenced blocks, backticked spans and link targets. The terms
check also reads Mermaid titles, descriptions, messages, participant labels and quoted labels,
because readers see them.

The category-word check skips sealed records, which AGENTS.md forbids rewriting: ADRs up to
`SEALED_ADR_THROUGH`, the finished task guides in `SEALED_MILESTONES`, and the named
`LEARNINGS.md` entry plus the entries dated before it.
"""

from __future__ import annotations

import ast
import io
import re
import sys
import tokenize
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from dev.review_tools.markdown import visible_lines

from tests._repo_files import repo_markdown

PROJECT_ROOT = Path(__file__).resolve().parents[1]
AGENTS_DOC = PROJECT_ROOT / "AGENTS.md"
RULE_HEADING = "## Plain language"

# why: AGENTS.md says nobody rewrites an ADR or an old log entry, so the check omits those records.
SEALED_ADR_THROUGH = 12
SEALED_LEARNINGS_FROM = "## 2026-07-30 — Persisted trace schemas must evolve additively"
# why: Finished task guides are a record of work already done, read the same way as an old ADR.
SEALED_MILESTONES = (
    "milestone-02-ring1-vertical-slice.md",
    "milestone-03-ring2-production-engineering.md",
    "milestone-04-ring3-orchestration-governance.md",
)
# why: The generated case view copies saved judge reasons, which must stay word-for-word readable.
GENERATED_CASE_VIEW = PROJECT_ROOT / "improvement_loop" / "data" / "loop" / "cases.md"

# why: Single-star italics only; the rule text also uses ** for bold, which must not match.
ITALIC_SPAN = re.compile(r"(?<!\*)\*(?!\*)([^*]+)(?<!\*)\*(?!\*)")
ADR_NUMBER = re.compile(r"^(\d{4})-")
LEARNINGS_ENTRY_HEADING = re.compile(r"^## (?P<date>\d{4}-\d{2}-\d{2})(?:\s.*)?$")
# why: The reader in dev/skills/write-for-readers.md doesn't know ring or task numbers, so comments name the behavior.
INTERNAL_MILESTONE_LABEL = re.compile(r"\bRing \d+\b|\bT\d+[a-z]?\b")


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


def _retired_terms() -> list[str]:
    """Read the terms table's forbidden column; fail if its header or entries are missing."""

    rows = [line for line in _rule_section().splitlines() if line.startswith("| ")]
    assert rows and rows[0].split("|")[3].strip() == "Don't write", (
        "AGENTS.md must retain the terms table's Don't write column"
    )
    terms = [term.strip() for row in rows[2:]
             for term in row.split("|")[3].split(",") if term.strip()]
    assert terms, "AGENTS.md must name retired terms"
    return terms


def _retired_term_hits(text: str, source: Path) -> list[str]:
    """Return file, line, and matched term for visible prose and quoted diagram labels.

    Match whole words without case differences, including the final word's plural spelling.
    Join wrapped lines so a phrase does not escape the check at a line break.
    """

    lines = list(visible_lines(text, mermaid_labels=True))
    prose = "\n".join(line for _, line in lines)
    hits: list[tuple[int, str]] = []
    for term in _retired_terms():
        parts = term.split()
        last = re.escape(parts[-1])
        plural = last[:-1] + "ies" if last.endswith("y") else last + ("es" if last.endswith(("s", "x", "ch", "sh")) else "s")
        parts[-1] = f"(?:{last}|{plural})"
        parts[:-1] = [re.escape(part) for part in parts[:-1]]
        pattern = re.compile(r"\b" + r"(?:[ \t]+|[ \t]*\n[ \t]*)".join(parts) + r"\b", re.IGNORECASE)
        for match in pattern.finditer(prose):
            number = prose.count("\n", 0, match.start()) + 1
            hits.append((number, " ".join(match.group().split())))
    return [f"{source.relative_to(PROJECT_ROOT)}:{line} — {term}"
            for line, term in sorted(hits)]


def _assert_no_retired_terms(text: str, source: Path) -> None:
    """Fail with every retired term's file and line so the writer can replace it."""

    hits = _retired_term_hits(text, source)
    assert not hits, "Use the terms from AGENTS.md:\n" + "\n".join(hits)


@pytest.mark.parametrize("relative", [
    "README.md", "docs/running.md", "docs/ARCHITECTURE.md", "docs/threat-model.md",
    "docs/prompt-loop.md", "docs/reference.md", "docs/improvement-loop.md",
    "docs/discovery-brief.md", "docs/walkthrough.md",
])
def test_reader_documents_use_the_terms_table(relative: str) -> None:
    """Require the reader documents to use the terms table; the recording outline is optional."""

    source = PROJECT_ROOT / relative
    if relative == "docs/walkthrough.md" and not source.exists():
        pytest.skip("The recording outline has not been written")
    _assert_no_retired_terms(source.read_text(encoding="utf-8"), source)


def test_retired_term_check_rejects_planted_error_then_accepts_replacement() -> None:
    """Show a planted plural fails, then its replacement passes the same assertion."""

    source = PROJECT_ROOT / "README.md"
    with pytest.raises(AssertionError, match="README.md:1 — Proposals"):
        _assert_no_retired_terms("Proposals need a person's decision.", source)
    _assert_no_retired_terms("Ticket requests need a person's decision.", source)


def test_retired_terms_follow_table_edits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Read a changed column instead of relying on a copied source-code list."""

    monkeypatch.setattr(sys.modules[__name__], "_rule_section",
                        lambda: "| Term | What it means | Don't write | Code name |\n"
                        "| --- | --- | --- | --- |\n| question | text | obsolete word | |")
    assert _retired_terms() == ["obsolete word"]


@pytest.mark.parametrize("section", [
    "No table.",
    "| Term | What it means | Old column | Code name |",
    "| Term | What it means | Don't write | Code name |\n| --- | --- | --- | --- |",
])
def test_retired_term_check_requires_its_table(section: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing headers or entries must fail instead of silently checking an empty list."""

    monkeypatch.setattr(sys.modules[__name__], "_rule_section", lambda: section)
    with pytest.raises(AssertionError, match="AGENTS.md must"):
        _retired_terms()


def test_retired_term_check_preserves_labels_and_skips_code_and_paths() -> None:
    """Check visible link and diagram labels while skipping names, destinations, and code."""

    source = PROJECT_ROOT / "README.md"
    text = (
        "[Proposals](data/proposals/) and [questions][source].\n"
        "[source]: datasets.jsonl\n"
        "`proposal` ``a `proposal` span`` and data/proposals/ and datasets.jsonl\n"
        "~~~~python\nproposals\n~~~~\n"
        '```mermaid\n A["Saved actions and proposals; proposal.py proposal_id /proposals/"]\n```\n'
        "The agentic method uses a question set.\n"
        "Expected\nanswers describe the target.\n"
        "`a multiline\nproposal`\n"
    )
    assert _retired_term_hits(text, source) == [
        "README.md:1 — Proposals", "README.md:8 — Saved actions",
        "README.md:8 — proposals", "README.md:11 — Expected answers",
    ]


def test_retired_term_check_reads_emphasis_and_html_line_breaks() -> None:
    """Formatting must not hide a visible term or expose text in an HTML comment."""

    text = ('**Saved** actions and _expected_ answers.\n'
            '<!-- proposals\nmore proposals -->\n'
            '```mermaid\nA["Ticket request<br/>Escalations"]\n'
            '%% "proposal" is a hidden comment\n```\n'
            'proposals.xlsx and proposals.config and C:\\proposals\\record\n')
    assert _retired_term_hits(text, PROJECT_ROOT / "README.md") == [
        "README.md:1 — Saved actions", "README.md:1 — expected answers",
        "README.md:5 — Escalations",
    ]


@pytest.mark.parametrize("label", [
    "title: Proposals", "accDescr: Proposals", "A->>B: Proposals", "A-->>B: Proposals",
    "Note over A,B: Proposals", "Note right of A: Proposals",
    "participant A as Proposals", "actor A as Proposals",
])
def test_mermaid_unquoted_text_rejects_planted_term_then_accepts_replacement(label: str) -> None:
    """Every visible diagram text form must reject a retired term and accept its replacement."""

    source = PROJECT_ROOT / "README.md"
    with pytest.raises(AssertionError, match="README.md:2 — Proposals"):
        _assert_no_retired_terms(f"```mermaid\n{label}\n```", source)
    _assert_no_retired_terms(f"```mermaid\n{label.replace('Proposals', 'Ticket requests')}\n```", source)


def test_mermaid_unquoted_text_skips_ids_comments_and_code_names() -> None:
    """Inspect only readable text, without turning a diagram id or code name into a term hit."""

    text = (
        "```mermaid\n---\ntitle: Ticket requests\n---\nsequenceDiagram\n"
        "participant Proposal as Billing specialist\n"
        "actor Escalation as Support agent\n"
        "Proposal->>Escalation: proposal.py proposal_id /proposals/\n"
        "Note over Proposal: proposal.py proposal_id /proposals/\n"
        "accDescr: proposal.py proposal_id /proposals/\n"
        '%% participant A as Proposals and "Proposals"\n'
        'A->>B: Discuss "ticket requests".\n```'
    )
    _assert_no_retired_terms(text, PROJECT_ROOT / "README.md")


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
        Repository-root docs and Markdown under `docs/`, `dev/`, and both loop packages, minus sealed records.
    """

    owned = ("docs", "dev", "improvement_loop", "prompt_loop")
    paths = [
        path
        for path in repo_markdown()
        if path.parent == PROJECT_ROOT or path.relative_to(PROJECT_ROOT).parts[0] in owned
    ]
    for path in paths:
        number = ADR_NUMBER.match(path.name)
        # why: 0000 is the live template every new ADR is copied from, so it is never sealed.
        if path.parent.name == "adr" and number and 1 <= int(number.group(1)) <= SEALED_ADR_THROUGH:
            continue
        if path.name in SEALED_MILESTONES:
            continue
        yield path


def test_the_word_list_skips_installed_packages() -> None:
    """Assert an installed tool's own documents stay out of our word list."""

    checked = {path.as_posix() for path in _checked_markdown()}
    assert not [p for p in checked if "node_modules" in p], (
        "an installed package's documents are being checked against our word list"
    )
    assert not [p for p in checked if "/mermaid-c4/" in p], (
        "vendored documents are being checked against our word list"
    )


def _readable_text(path: Path) -> str:
    """Return the part of a Markdown file that this check reads.

    Args:
        path: Markdown file.

    Returns:
        The whole file, except that `LEARNINGS.md` hides the named sealed entry and older entries,
        `cases.md` hides saved judge reasons, and `AGENTS.md` drops the word list itself — the list
        defines the rule, so it cannot break it.
    """

    text = path.read_text(encoding="utf-8")
    if path == PROJECT_ROOT / "LEARNINGS.md":
        return _readable_learnings_text(text)
    if path == GENERATED_CASE_VIEW:
        return _readable_case_view(text)
    if path == AGENTS_DOC:
        listed = ITALIC_SPAN.search(_rule_section())
        assert listed is not None
        return text.replace(listed.group(0), " ")
    return text


def _readable_case_view(text: str) -> str:
    """Hide only saved judge-reason lines from the prose check.

    Args:
        text: Whole generated ``cases.md`` text.

    Returns:
        Case-view text with each saved judge reason replaced by a blank line.
    """

    return "".join(
        "\n" if line.startswith("- Judge reason (") else line
        for line in text.splitlines(keepends=True)
    )


def _readable_learnings_text(text: str) -> str:
    """Hide the sealed learning entry and entries written before its date.

    Args:
        text: Whole ``LEARNINGS.md`` text.

    Returns:
        Text with sealed entries replaced by blank lines to keep report line numbers accurate.

    Raises:
        AssertionError: If an entry heading lacks an ISO date or the named seal is absent.
    """

    lines = text.splitlines(keepends=True)
    heading_indexes = [index for index, line in enumerate(lines) if line.startswith("## ")]
    entries: list[tuple[str, date, int, str]] = []
    for position, start in enumerate(heading_indexes):
        end = heading_indexes[position + 1] if position + 1 < len(heading_indexes) else len(lines)
        heading = lines[start].rstrip("\n")
        match = LEARNINGS_ENTRY_HEADING.fullmatch(heading)
        assert match is not None, f"LEARNINGS.md:{start + 1} has an entry heading without a date"
        try:
            entry_date = date.fromisoformat(match.group("date"))
        except ValueError as exc:
            raise AssertionError(
                f"LEARNINGS.md:{start + 1} has an invalid entry date: {match.group('date')}"
            ) from exc
        entries.append((heading, entry_date, start, "".join(lines[start:end])))

    sealed_entries = [entry for entry in entries if entry[0] == SEALED_LEARNINGS_FROM]
    assert len(sealed_entries) == 1, f"LEARNINGS.md has no unique '{SEALED_LEARNINGS_FROM}' entry"
    sealed_date = sealed_entries[0][1]
    first_heading = heading_indexes[0] if heading_indexes else len(lines)
    rendered = ["".join(lines[:first_heading])]
    for heading, entry_date, _start, entry_text in entries:
        if heading == SEALED_LEARNINGS_FROM or entry_date < sealed_date:
            rendered.append("\n" * entry_text.count("\n"))
        else:
            rendered.append(entry_text)
    return "".join(rendered)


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


def test_learnings_entries_require_a_date_in_every_heading() -> None:
    """Assert an undated learning entry cannot silently escape the prose check."""

    text = "\n".join(
        [
            "# LEARNINGS — code",
            "## not-a-date — invalid entry",
            "Context: A test fixture.",
            "## 2026-07-30 — Persisted trace schemas must evolve additively",
            "Context: The sealed entry.",
        ]
    )

    with pytest.raises(AssertionError, match=r"LEARNINGS.md:2 has an entry heading without a date"):
        _readable_learnings_text(text)


def test_learnings_seal_uses_dates_not_file_position() -> None:
    """Assert older appended entries stay sealed while newer entries remain checked."""

    text = "\n".join(
        [
            "# LEARNINGS — code",
            "## 2026-07-30 — Newer same-day entry",
            "Context: same_day_marker",
            SEALED_LEARNINGS_FROM,
            "Context: seal_marker",
            "## 2026-07-25 — Older appended entry",
            "Context: older_marker",
            "## 2026-08-03 — New appended entry",
            "Context: newer_marker",
        ]
    )

    readable = _readable_learnings_text(text)

    assert "same_day_marker" in readable
    assert "newer_marker" in readable
    assert "seal_marker" not in readable
    assert "older_marker" not in readable


def test_case_view_prose_check_hides_saved_judge_reasons_only() -> None:
    """Assert raw judge text cannot disable the check for a case-view evidence line."""

    readable = _readable_case_view(
        "- Judge reason (2026-08-23T18:05:46Z): saved model text\n"
        "- Evidence: retrieved_text_supports_answer: unsupported\n"
    )

    assert "saved model text" not in readable
    assert "retrieved_text_supports_answer" in readable


def test_every_file_names_the_concrete_thing() -> None:
    """Assert no comment, docstring, or Markdown line uses a word AGENTS.md rules out."""

    found: list[str] = []
    for folder in ("src", "tests", "improvement_loop", "prompt_loop"):
        for path in sorted((PROJECT_ROOT / folder).rglob("*.py")):
            for line, prose in _python_prose(path):
                found.extend(_offences(prose, line, path))
    for path in _checked_markdown():
        for line, prose in _markdown_prose(_readable_text(path)):
            found.extend(_offences(prose, line, path))

    assert not found, "Say the concrete thing instead:\n" + "\n".join(found)


def test_python_prose_names_behavior_without_milestone_numbers() -> None:
    """Keep internal ring and task labels out of Python comments and docstrings."""

    found: list[str] = []
    for folder in ("src", "tests", "improvement_loop", "prompt_loop"):
        for path in sorted((PROJECT_ROOT / folder).rglob("*.py")):
            for line, prose in _python_prose(path):
                for offset, text in enumerate(prose.splitlines()):
                    if INTERNAL_MILESTONE_LABEL.search(text):
                        found.append(f"{path.relative_to(PROJECT_ROOT)}:{line + offset} — {text.strip()}")

    assert not found, "Name the behavior instead:\n" + "\n".join(found)


def test_source_strings_name_behavior_without_milestone_numbers() -> None:
    """Keep internal ring and task labels out of strings printed or saved by source code."""

    found: list[str] = []
    for path in sorted((PROJECT_ROOT / "src").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        docstrings = {
            id(node.body[0].value)
            for node in ast.walk(tree)
            if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
            and node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        }
        for node in ast.walk(tree):
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            if id(node) in docstrings:
                continue
            for offset, literal_line in enumerate(node.value.splitlines()):
                if INTERNAL_MILESTONE_LABEL.search(literal_line):
                    found.append(
                        f"{path.relative_to(PROJECT_ROOT)}:{node.lineno + offset} — "
                        f"{literal_line.strip()}"
                    )

    assert not found, "Name the behavior instead:\n" + "\n".join(found)
