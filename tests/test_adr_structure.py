"""Check ADR sections, process diagrams, and numbered scenes.

The section names live in `docs/adr/0000-adr-template.md`, so that file is the only place they
are defined for new records. Earlier records keep their original checks unless they include
a before-and-after section, because AGENTS.md says nobody rewrites a committed ADR.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from dev.review_tools.markdown import INLINE_CODE

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ADR_DIR = PROJECT_ROOT / "docs" / "adr"
TEMPLATE = ADR_DIR / "0000-adr-template.md"
ADR_NAME = re.compile(r"^(\d{4})-")
NUMBERED_STEP = re.compile(r"^\s*\d+\. \S")
WORKED_EXAMPLES = "Worked examples"
BEFORE_AND_AFTER = "Before and after"
WORKED_EXAMPLE = "Worked example"
# why: ADRs 0031–0048 keep the sections required when they were written; the template now differs.
LEGACY_SECTIONS = ["Context", "Decision", WORKED_EXAMPLES, "Alternatives considered", "Consequences"]
# why: ADRs 0001-0030 were written before worked examples were required, and AGENTS.md forbids
# rewriting a committed decision record. Raise this only alongside a new rule, never to excuse one.
EXAMPLES_REQUIRED_FROM = 31
# why: ADR-0049 starts the one-case format; earlier records can adopt it through an explicit section.
NEW_FORMAT_FROM = 49
# why: Earlier records stay as written. Recount their Decision sections before moving the threshold.
DECISION_WORD_LIMIT_FROM = 54
# why: Recount Decision sections that needed shortening before changing the limit.
MAX_DECISION_WORDS = 450
# why: The earlier rule requires the ordinary case, the hard case, and the case the rule stops.
MIN_WORKED_EXAMPLES = 3
# why: Fewer steps than this restates the decision instead of walking through it.
MIN_STEPS_PER_EXAMPLE = 3
# why: The new rule limits a scene to eight steps so it remains one flow a reader can follow.
MAX_STEPS_PER_EXAMPLE = 8


def _markdown_blocks(text: str) -> list[tuple[str | None, str]]:
    """Split Markdown into prose and fenced blocks, retaining their original lines.

    Args:
        text: Markdown source.

    Returns:
        Pairs of language and text; None marks prose, and an empty language marks plain code.
    """
    blocks: list[tuple[str | None, str]] = []
    lines: list[str] = []
    fence: str | None = None
    language: str | None = None
    for line in text.splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence is None and marker:
            blocks.append((None, "\n".join(lines)))
            lines = [line]
            fence, language = marker.groups()
            language = language.strip()
        else:
            lines.append(line)
            if fence and re.fullmatch(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}\s*", line):
                blocks.append((language, "\n".join(lines)))
                lines = []
                fence = language = None
    blocks.append((language, "\n".join(lines)))
    return blocks


def _prose_lines(text: str) -> list[str]:
    """Return prose lines from Markdown, excluding fences and their contents."""
    return [line for language, body in _markdown_blocks(text) if language is None
            for line in body.splitlines()]


def _mermaid_blocks(text: str) -> list[str]:
    """Return Mermaid source from fenced blocks, excluding quoted fences inside other code."""
    return ["\n".join(body.splitlines()[1:-1])
            for language, body in _markdown_blocks(text) if language == "mermaid"]


def _headings(text: str, level: int) -> list[str]:
    """Return heading titles at one level, ignoring anything inside a code fence.

    Args:
        text: Markdown source.
        level: Exact number of leading number signs to match.

    Returns:
        Heading titles in the order they appear.
    """
    marker = "#" * level + " "
    return [
        line[len(marker):].strip()
        for line in _prose_lines(text)
        if line.startswith(marker)
    ]


def _section(text: str, title: str) -> str:
    """Return the body under one second-level heading, up to the next second-level heading.

    Args:
        text: Markdown source.
        title: Heading title to find.

    Returns:
        The lines under that heading, or an empty string when the heading is absent.
    """
    body: list[str] = []
    collecting = False
    for language, block in _markdown_blocks(text):
        if language is not None:
            if collecting:
                body.append(block)
            continue
        for line in block.splitlines():
            if line.startswith("## "):
                collecting = line[3:].strip() == title
                continue
            if collecting:
                body.append(line)
    return "\n".join(body)


def _decision_word_count(text: str) -> int:
    """Count words in the Decision of one ADR, excluding fenced blocks and inline code."""
    # why: Unmatched backticks in separate paragraphs must not hide the prose between them.
    prose = " ".join(
        INLINE_CODE.sub(" ", paragraph)
        for language, block in _markdown_blocks(_section(text, "Decision"))
        if language is None
        for paragraph in re.split(r"\n[ \t]*\n", block)
    )
    return sum(bool(re.search(r"\w", word)) for word in prose.split())


def _steps_per_example(text: str) -> dict[str, int]:
    """Count the numbered steps under each third-level heading of one section.

    Args:
        text: Body of the worked-examples section.

    Returns:
        Each case title mapped to how many numbered steps follow it.
    """
    counts: dict[str, int] = {}
    current: str | None = None
    for line in _prose_lines(text):
        if line.startswith("### "):
            current = line[4:].strip()
            counts[current] = 0
        elif current is not None and NUMBERED_STEP.match(line):
            counts[current] += 1
    return counts


def _missing_section(headings: list[str], required: list[str]) -> str | None:
    """Return the first required section that is absent or out of order.

    Args:
        headings: Second-level headings of one ADR, in order.
        required: Second-level headings of the template, in order.

    Returns:
        The offending section name, or None when every one appears in the template's order.
    """
    position = 0
    for section in required:
        if section not in headings[position:]:
            return section
        position = headings.index(section, position) + 1
    return None


def _required_sections() -> list[str]:
    """Return the template's section names, which define what every new ADR must carry."""

    return _headings(TEMPLATE.read_text(encoding="utf-8"), 2)


def _uses_new_format(number: int, text: str) -> bool:
    """Select the new format by ADR number or an explicit before-and-after section."""
    return number >= NEW_FORMAT_FROM or BEFORE_AND_AFTER in _headings(text, 2)


def _checked_adrs() -> list[Path]:
    """Return records covered by either format, excluding the template and older untouched ADRs."""

    checked = []
    for path in sorted(ADR_DIR.glob("[0-9]*.md")):
        number = ADR_NAME.match(path.name)
        if number and int(number.group(1)) > 0 and (
            int(number.group(1)) >= EXAMPLES_REQUIRED_FROM
            or _uses_new_format(int(number.group(1)), path.read_text(encoding="utf-8"))
        ):
            checked.append(path)
    return checked


def _header_errors(text: str) -> list[str]:
    """Require Status and Date before the sections, with no Ring line in that header."""
    header = "\n".join(_prose_lines(text)).split("\n## ", 1)[0]
    errors = [f"header needs {name}" for name in ("Status", "Date")
              if not re.search(rf"(?m)^\s*(?:-\s+)?(?:\*\*)?{name}:(?:\*\*)?\s*\S", header)]
    if re.search(r"(?mi)^\s*(?:-\s+)?(?:\*\*)?Ring:(?:\*\*)?", header):
        errors.append("header has a Ring line")
    return errors


def _before_after_errors(text: str) -> list[str]:
    """Require a pair of process diagrams or one explanation of why the steps stay the same."""
    diagrams = _mermaid_blocks(text)
    prose = [line.strip() for line in _prose_lines(text)]
    paragraphs = re.split(r"\n\s*\n", "\n".join(prose).strip())
    if len(diagrams) == 2 and not any(line.startswith("No diagram:") for line in prose):
        return []
    if not diagrams and len(paragraphs) == 1 and re.match(r"^No diagram:\s*\S", paragraphs[0]):
        return []
    return ["Before and after needs exactly two Mermaid blocks or one No diagram: explanation"]


def _worked_example_errors(text: str) -> list[str]:
    """Require one named scene, three to eight steps, one sequence diagram, and its test."""
    errors = []
    cases = _headings(text, 3)
    if len(cases) != 1:
        errors.append("Worked example needs exactly one ### case")
    steps = _steps_per_example(text)
    for case, count in steps.items():
        if not MIN_STEPS_PER_EXAMPLE <= count <= MAX_STEPS_PER_EXAMPLE:
            errors.append(f"'{case}' needs 3 to 8 numbered steps")
    diagrams = _mermaid_blocks(text)
    if len(diagrams) != 1 or not re.search(r"(?m)^\s*sequenceDiagram\s*$", diagrams[0]):
        errors.append("Worked example needs exactly one Mermaid sequence diagram")
    prose = _prose_lines(text)
    test_lines = [index for index, line in enumerate(prose) if re.match(r"^Test:\s*\S", line)]
    step_lines = [index for index, line in enumerate(prose) if NUMBERED_STEP.match(line)]
    case_lines = [index for index, line in enumerate(prose) if line.startswith("### ")]
    if not test_lines or not step_lines or not case_lines or not any(
        index > max(step_lines[-1], case_lines[-1]) for index in test_lines
    ):
        errors.append("Worked example needs a Test: line after its numbered scene")
    return errors


def _adr_errors(number: int, text: str) -> list[str]:
    """Check one record using the new format or the preserved earlier format."""
    new_format = _uses_new_format(number, text)
    required = _required_sections() if new_format else LEGACY_SECTIONS
    missing = _missing_section(_headings(text, 2), required)
    errors = [f"missing or out of order: {missing}"] if missing else []
    if number >= DECISION_WORD_LIMIT_FROM:
        word_count = _decision_word_count(text)
        if word_count > MAX_DECISION_WORDS:
            errors.append(f"Decision has {word_count} words. Limit: {MAX_DECISION_WORDS}.")
    if new_format:
        return (errors + _header_errors(text)
                + _before_after_errors(_section(text, BEFORE_AND_AFTER))
                + _worked_example_errors(_section(text, WORKED_EXAMPLE)))
    examples = _steps_per_example(_section(text, WORKED_EXAMPLES))
    if len(examples) < MIN_WORKED_EXAMPLES:
        errors.append(f"needs at least {MIN_WORKED_EXAMPLES} worked examples")
    errors.extend(f"'{case}' needs at least {MIN_STEPS_PER_EXAMPLE} numbered steps"
                  for case, count in examples.items() if count < MIN_STEPS_PER_EXAMPLE)
    return errors


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("## A\n### One\n1. step\n2. step", {"One": 2}),
        ("### One\n```\n1. fenced\n```\n1. real", {"One": 1}),
        ("### One\n1. step\n### Two\n1. step\n2. step", {"One": 1, "Two": 2}),
        ("### One\n- bullet\n1.no space", {"One": 0}),
    ],
)
def test_step_counter_reads_numbered_walkthroughs_only(text: str, expected: dict[str, int]) -> None:
    """Distinguish a numbered walkthrough from prose, bullets, and fenced samples.

    Args:
        text: Stand-in worked-examples body.
        expected: Case titles mapped to the steps that must be counted.
    """
    assert _steps_per_example(text) == expected


@pytest.mark.parametrize(
    ("headings", "expected"),
    [
        (["Context", "Decision", "Worked examples"], None),
        (["Context", "Worked examples"], "Decision"),
        (["Decision", "Context", "Worked examples"], "Decision"),
        (["Context", "Extra", "Decision", "Worked examples"], None),
    ],
)
def test_section_check_requires_template_order_and_allows_extras(
    headings: list[str], expected: str | None,
) -> None:
    """Report a dropped or reordered section while leaving room for an added one.

    Args:
        headings: Stand-in ADR headings.
        expected: Section that must be reported, or None when the order holds.
    """
    assert _missing_section(headings, ["Context", "Decision", "Worked examples"]) == expected


def test_template_keeps_new_sections_and_header_without_requiring_a_new_adr() -> None:
    """Keep the template checks active even before ADR-0049 exists."""
    assert _required_sections() == [
        "Context", "Decision", BEFORE_AND_AFTER, WORKED_EXAMPLE,
        "Alternatives considered", "Consequences",
    ]
    template = TEMPLATE.read_text(encoding="utf-8")
    assert not _header_errors(template)
    assert not _mermaid_blocks(template), "template diagrams must stay prose placeholders"


@pytest.mark.parametrize(
    ("number", "text", "expected"),
    [
        (30, "## Worked examples", False),
        (31, "## Worked examples", False),
        (48, "## Worked examples", False),
        (49, "## Context", True),
        (50, "## Context", True),
        (1, "## Before and after", True),
        (48, "## Before and after", True),
        (48, "```text\n## Before and after\n```", False),
    ],
)
def test_format_selection_uses_number_or_real_section(number: int, text: str, expected: bool) -> None:
    """Use the new checks for later numbers and earlier records that adopt the new section."""
    assert _uses_new_format(number, text) is expected


def test_record_selection_includes_earlier_adopters_and_excludes_template(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Discover records by content as well as number, even with no ADR numbered 49 yet."""
    texts = {
        "0000-adr-template.md": "## Before and after",
        "0001-unchanged.md": "## Context",
        "0002-adopted.md": "## Before and after",
        "0030-unchanged.md": "## Context",
        "0031-original.md": "## Worked examples",
        "0048-original.md": "## Worked examples",
    }
    for name, text in texts.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr("tests.test_adr_structure.ADR_DIR", tmp_path)
    assert [path.name for path in _checked_adrs()] == [
        "0002-adopted.md", "0031-original.md", "0048-original.md",
    ]
    (tmp_path / "0049-new.md").write_text("## Context", encoding="utf-8")
    assert _checked_adrs()[-1].name == "0049-new.md"


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("- **Status:** Accepted\n- **Date:** 2026-10-30", []),
        ("Status: Accepted\nDate: 2026-10-30", []),
        ("- **Date:** 2026-10-30", ["header needs Status"]),
        ("- **Status:** Accepted", ["header needs Date"]),
        ("Status: Accepted\nDate: 2026-10-30\nRing: 7", ["header has a Ring line"]),
        ("Status: Accepted\nDate: 2026-10-30\n- **Ring:** 7", ["header has a Ring line"]),
        ("Status: Accepted\nDate: 2026-10-30\n## Context\nRing: historic", []),
        ("## Context\nStatus: Accepted\nDate: 2026-10-30", ["header needs Status", "header needs Date"]),
    ],
)
def test_new_header_checks_status_date_and_ring(header: str, expected: list[str]) -> None:
    """Require the new metadata in the header without treating prose as metadata."""
    assert _header_errors("# ADR\n" + header) == expected


@pytest.mark.parametrize(
    ("body", "valid"),
    [
        ("```mermaid\nflowchart LR\n```\n```mermaid\nflowchart LR\n```\nThe writer now saves the choice.", True),
        ("~~~mermaid\nflowchart LR\n~~~\n~~~mermaid\nflowchart LR\n~~~", True),
        ("No diagram: Only the name changes; the steps stay the same.", True),
        ("No diagram: Only the name changes;\nthe steps stay the same.", True),
        ("", False),
        ("No diagram:", False),
        ("The steps stay the same.", False),
        ("No diagram: The name changes.\n\nAnother line.", False),
        ("```mermaid\nflowchart LR\n```", False),
        ("```mermaid\nflowchart LR\n```\n" * 3, False),
        ("No diagram: The name changes.\n```mermaid\nflowchart LR\n```", False),
        ("No diagram: The name changes.\n```mermaid\nflowchart LR\n```\n" * 2, False),
        ("```text\nNo diagram: Hidden in code.\n```", False),
        ("````text\n```mermaid\nflowchart LR\n```\n````", False),
    ],
)
def test_before_after_requires_pair_or_explanation(body: str, valid: bool) -> None:
    """Reject incomplete pairs and missing explanations, while counting only Mermaid fences."""
    assert (not _before_after_errors(body)) is valid


def _scene(step_count: int = 6) -> str:
    """Build a stand-in scene so tests can change one required part at a time."""
    steps = "\n".join(f"{index}. The writer saves the choice." for index in range(1, step_count + 1))
    return (
        "### A writer saves a choice\nThis case shows why the record exists.\n"
        "```mermaid\nsequenceDiagram\nparticipant Writer\n"
        "Writer->>Writer: Save the choice\n```\n"
        f"{steps}\nTest: `tests/test_record.py::test_save`\n"
    )


@pytest.mark.parametrize("step_count", [3, 6, 8])
def test_worked_example_accepts_allowed_step_counts(step_count: int) -> None:
    """Accept the shortest, usual, and longest allowed scenes."""
    assert not _worked_example_errors(_scene(step_count))


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("### A writer saves a choice", "A writer saves a choice", "exactly one ### case"),
        ("### A writer saves a choice", "### A choice\n### A choice", "exactly one ### case"),
        ("### A writer saves a choice", "### A choice\n### Another choice", "exactly one ### case"),
        ("sequenceDiagram", "flowchart LR", "exactly one Mermaid sequence diagram"),
        ("```mermaid", "```text", "exactly one Mermaid sequence diagram"),
        ("```mermaid\n", "```mermaid\nsequenceDiagram\n```\n```mermaid\n", "exactly one Mermaid sequence diagram"),
        ("Test: `tests/test_record.py::test_save`", "Test:", "Test: line"),
        ("Test: `tests/test_record.py::test_save`", "Tests: other", "Test: line"),
        ("Test: `tests/test_record.py::test_save`", "```\nTest: hidden\n```", "Test: line"),
    ],
)
def test_worked_example_reports_each_missing_part(old: str, new: str, expected: str) -> None:
    """Changing one required part of a valid scene must report that part."""
    errors = _worked_example_errors(_scene().replace(old, new))
    assert any(expected in error for error in errors), errors


@pytest.mark.parametrize("step_count", [0, 2, 9])
def test_worked_example_rejects_outside_step_counts(step_count: int) -> None:
    """Reject a missing scene or a scene outside the allowed range."""
    assert any("3 to 8" in error for error in _worked_example_errors(_scene(step_count)))


def test_worked_example_test_line_follows_scene() -> None:
    """A test named before the scene does not satisfy the final Test: line."""
    body = "Test: `tests/test_record.py::test_save`\n" + _scene().split("Test:")[0]
    assert any("Test: line" in error for error in _worked_example_errors(body))


def test_section_keeps_diagrams_and_ignores_headings_inside_code() -> None:
    """Keep a section's code for diagram checks without treating code headings as real sections."""
    text = "## Before and after\n```mermaid\n## Not a heading\n```\n## Decision\nOther prose"
    assert _section(text, BEFORE_AND_AFTER) == "```mermaid\n## Not a heading\n```"
    assert _headings(text, 2) == [BEFORE_AND_AFTER, "Decision"]


@pytest.mark.parametrize("number", [1, 31, 48, 49, 50])
def test_new_format_checks_complete_record_and_section_order(number: int) -> None:
    """Apply all new checks to later records and earlier records with the new section."""
    bodies = {BEFORE_AND_AFTER: "No diagram: Only the name changes.", WORKED_EXAMPLE: _scene()}
    text = "# ADR\nStatus: Accepted\nDate: 2026-10-30\n" + "\n".join(
        f"## {section}\n{bodies.get(section, 'Prose.')}" for section in _required_sections()
    )
    assert not _adr_errors(number, text)
    for section in _required_sections():
        if number < NEW_FORMAT_FROM and section == BEFORE_AND_AFTER:
            # why: Removing the opt-in section from an earlier record selects its original checks.
            continue
        assert any("missing or out of order" in error
                   for error in _adr_errors(number, text.replace(f"## {section}\n", "")))
    reversed_text = text.replace("## Context\nProse.\n## Decision", "## Decision\nProse.\n## Context")
    assert any("missing or out of order" in error for error in _adr_errors(number, reversed_text))
    assert any("Ring line" in error for error in _adr_errors(number, text.replace("# ADR", "# ADR\nRing: 7")))
    assert any("two Mermaid" in error for error in _adr_errors(number, text.replace("No diagram:", "Missing:")))
    assert any("sequence diagram" in error for error in _adr_errors(number, text.replace("sequenceDiagram", "flowchart LR")))


@pytest.mark.parametrize(
    ("number", "words", "code", "expected"),
    [
        pytest.param(54, 451, "", ["Decision has 451 words. Limit: 450."], id="over-limit"),
        pytest.param(54, 450, "", [], id="at-limit"),
        pytest.param(54, 450, "`words in code` and", ["Decision has 451 words. Limit: 450."], id="prose-beside-code"),
        pytest.param(54, 450, "`words in\ninline code`", [], id="inline-code"),
        pytest.param(54, 450, "``code with a `backtick` inside``", [], id="double-backticks"),
        pytest.param(54, 450, "```text\n## Code heading\nwords in code\n```", [], id="fenced-code"),
        pytest.param(54, 449, "`word\n\nword`", ["Decision has 451 words. Limit: 450."], id="separate-paragraphs"),
        pytest.param(53, 451, "", [], id="earlier-record"),
    ],
)
def test_adr_decision_word_limit_counts_only_prose_in_new_records(
    number: int, words: int, code: str, expected: list[str],
) -> None:
    """Apply the word limit only to prose in Decisions covered by the rule."""
    bodies = {
        "Decision": " ".join(["word"] * words) + "\n" + code,
        BEFORE_AND_AFTER: "No diagram: Only the name changes.",
        WORKED_EXAMPLE: _scene(),
    }
    text = "# ADR\nStatus: Accepted\nDate: 2026-11-21\n" + "\n".join(
        f"## {section}\n{bodies.get(section, 'Prose outside the Decision.')}" for section in _required_sections()
    )

    assert _adr_errors(number, text) == expected


@pytest.mark.parametrize("number", [31, 48])
def test_earlier_format_keeps_its_sections_and_three_scenes(number: int) -> None:
    """Keep old records independent of the changed template, including their original header."""
    examples = "\n".join(f"### Case {index}\n1. Start\n2. Save\n3. Show" for index in range(3))
    text = "# ADR\nRing: 7\n" + "\n".join(
        f"## {section}\n{examples if section == WORKED_EXAMPLES else 'Prose.'}"
        for section in LEGACY_SECTIONS
    )
    assert not _adr_errors(number, text)
    assert "needs at least 3 worked examples" in _adr_errors(number, text.replace("### Case 2", "Case 2"))
    assert any("numbered steps" in error for error in _adr_errors(number, text.replace("3. Show", "Show")))
    for section in LEGACY_SECTIONS:
        assert any("missing or out of order" in error
                   for error in _adr_errors(number, text.replace(f"## {section}\n", "")))


def test_adrs_follow_their_required_format() -> None:
    """Report file names and missing requirements across both generations of ADRs."""
    failures = [f"{path.name}: {error}" for path in _checked_adrs()
                for error in _adr_errors(int(path.name[:4]), path.read_text(encoding="utf-8"))]
    assert not failures, "\n".join(failures)
