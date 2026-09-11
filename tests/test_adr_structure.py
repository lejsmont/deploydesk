"""Check that new ADRs carry the template's sections and walk a reader through real cases.

The section names live in `docs/adr/0000-adr-template.md`, so that file is the only place they
are defined and the two can never drift apart. Earlier records keep the shape they were written
with, because AGENTS.md says nobody rewrites a committed ADR.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ADR_DIR = PROJECT_ROOT / "docs" / "adr"
TEMPLATE = ADR_DIR / "0000-adr-template.md"
ADR_NAME = re.compile(r"^(\d{4})-")
NUMBERED_STEP = re.compile(r"^\s*\d+\. \S")
WORKED_EXAMPLES = "Worked examples"
# why: ADRs 0001-0030 were written before worked examples were required, and AGENTS.md forbids
# rewriting a committed decision record. Raise this only alongside a new rule, never to excuse one.
EXAMPLES_REQUIRED_FROM = 31
# why: One example shows the rule running; three make the reader compare the cases it separates.
# Lower this if a later decision has fewer real cases, rather than exempting files one at a time.
MIN_WORKED_EXAMPLES = 3
# why: Fewer steps than this restates the decision instead of walking through it.
MIN_STEPS_PER_EXAMPLE = 3


def _prose_lines(text: str) -> list[str]:
    """Return the lines outside fenced code blocks.

    Args:
        text: Markdown source.

    Returns:
        Every line that is not a fence and not inside one.
    """
    lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if not in_fence:
            lines.append(line)
    return lines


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
    for line in _prose_lines(text):
        if line.startswith("## "):
            collecting = line[3:].strip() == title
            continue
        if collecting:
            body.append(line)
    return "\n".join(body)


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


def _checked_adrs() -> list[Path]:
    """Return the ADR files this rule applies to, newest rule first, template excluded."""

    checked = []
    for path in sorted(ADR_DIR.glob("[0-9]*.md")):
        number = ADR_NAME.match(path.name)
        if number and int(number.group(1)) >= EXAMPLES_REQUIRED_FROM:
            checked.append(path)
    return checked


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


def test_template_still_requires_worked_examples() -> None:
    """Check that a reworded template cannot quietly switch this gate off."""

    assert WORKED_EXAMPLES in _required_sections(), (
        f"{TEMPLATE.name} no longer has a '{WORKED_EXAMPLES}' section for this test to require"
    )
    assert _checked_adrs(), f"no ADR is numbered {EXAMPLES_REQUIRED_FROM} or higher to check"


def test_new_adrs_use_the_template_sections_in_order() -> None:
    """Check that every ADR written after this rule keeps the template's sections."""

    required = _required_sections()
    failures = [
        f"{path.name}: missing or out of order: {missing}"
        for path in _checked_adrs()
        if (missing := _missing_section(_headings(path.read_text(encoding="utf-8"), 2), required))
    ]
    assert not failures, "\n".join(failures)


def test_new_adrs_walk_through_at_least_three_cases() -> None:
    """Check that each new ADR shows its rule running, not only stating it."""

    failures: list[str] = []
    for path in _checked_adrs():
        examples = _section(path.read_text(encoding="utf-8"), WORKED_EXAMPLES)
        steps = _steps_per_example(examples)
        if len(steps) < MIN_WORKED_EXAMPLES:
            failures.append(f"{path.name}: {len(steps)} worked examples, needs {MIN_WORKED_EXAMPLES}")
        failures.extend(
            f"{path.name}: '{case}' has {count} numbered steps, needs {MIN_STEPS_PER_EXAMPLE}"
            for case, count in steps.items()
            if count < MIN_STEPS_PER_EXAMPLE
        )
    assert not failures, "\n".join(failures)
