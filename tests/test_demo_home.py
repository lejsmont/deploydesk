"""Check the demo site's home page as a file, without a browser.

The home page draws DeployDesk's loop: its 11 steps, its 15 arrows, and the 10 paths that the
README's diagram leaves out. The page's HTML holds them, and the page's script reads them from
there. These tests hold that HTML to the design's storyboard, `dev/demo-design/storyboard.toml`:
- each step's id, name, kind and the sentences that say what it does, in the storyboard's order;
- each arrow's id, the two steps it joins and its label, in the storyboard's order;
- each left-out path's id, the two steps it joins, how it is shown and when the loop takes it.

They also hold the question picker to the recordings: every question it offers has a recording,
and none is in `dev/demo-site/page-only-questions.jsonl`, the questions in no question set that
were recorded for a deep dive. `make demo-site-check` plays the page in a browser;
`dev/demo-site/checks/home.mjs` holds those checks.
"""

from __future__ import annotations

import json
import tomllib
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "site/index.html"
STORYBOARD = ROOT / "dev/demo-design/storyboard.toml"
RECORDINGS = ROOT / "site/data/recordings"
PAGE_ONLY = ROOT / "dev/demo-site/page-only-questions.jsonl"
# The design brief's one line on what DeployDesk does, which the home page quotes exactly.
BRIEF = ROOT / "dev/demo-design/brief.md"
BRIEF_LINE_START = "DeployDesk is an AI agentic loop"


class _Loop(HTMLParser):
    """Collect the loop's steps, arrows and left-out paths, and the picker's questions."""

    def __init__(self) -> None:
        super().__init__()
        self.steps: list[dict[str, str]] = []
        self.arrows: list[dict[str, str]] = []
        self.paths: list[dict[str, str]] = []
        self.questions: list[str] = []
        self.paragraphs: list[str] = []
        # The step being read, and which of its texts the parser is inside: its name or
        # what it does.
        self._step: dict[str, str] | None = None
        self._text: str | None = None
        self._paragraph: list[str] | None = None
        # Whether the parser is inside the picker's drop-down list.
        self._in_picker = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Read a step, an arrow, a left-out path or a picker option from its attributes."""
        fields = {name: value or "" for name, value in attrs}
        classes = fields.get("class", "").split()
        if tag == "p":
            self._paragraph = []
        if "data-step" in fields:
            self._step = {"id": fields["data-step"], "kind": fields.get("data-kind", ""),
                          "name": "", "does": "", "link": ""}
            self.steps.append(self._step)
        elif self._step is not None and tag == "a":
            self._step["link"] = fields.get("href", "")
        elif self._step is not None and "step-name" in classes:
            self._text = "name"
        elif self._step is not None and "step-does" in classes:
            self._text = "does"
        if "data-arrow" in fields:
            arrow = {"id": fields["data-arrow"], "from": fields.get("data-from", ""), "to": fields.get("data-to", "")}
            if "data-left-out" in fields:
                self.paths.append(arrow | {"shown_as": fields.get("data-shown-as", ""),
                                           "taken_when": fields.get("data-taken-when", "")})
            else:
                self.arrows.append(arrow | {"label": fields.get("data-label", "")})
        if tag == "select":
            self._in_picker = "data-question-picker" in fields
        if tag == "option" and self._in_picker:
            self.questions.append(fields.get("value", ""))

    def handle_endtag(self, tag: str) -> None:
        """Close the text being read, and the step at the end of its list item."""
        if tag in {"span", "p"}:
            self._text = None
        if tag == "p" and self._paragraph is not None:
            self.paragraphs.append(" ".join(" ".join(self._paragraph).split()))
            self._paragraph = None
        if tag == "li":
            self._step = None
        if tag == "select":
            self._in_picker = False

    def handle_data(self, data: str) -> None:
        """Add words to the step's name or to what it does, with line breaks read as spaces."""
        if self._paragraph is not None:
            self._paragraph.append(data)
        if self._step is not None and self._text is not None:
            self._step[self._text] = " ".join(f"{self._step[self._text]} {data}".split())


def _read(html: str) -> _Loop:
    loop = _Loop()
    loop.feed(html)
    loop.close()
    return loop


def _only(items: list[dict[str, Any]], *keys: str) -> list[dict[str, Any]]:
    return [{key: item[key] for key in keys} for item in items]


def _loop_problems(html: str, storyboard: dict[str, Any]) -> list[str]:
    """Return messages that name where the page's loop differs from the storyboard.

    Args:
        html: The home page's source, or a copy with a planted difference.
        storyboard: The parsed storyboard.

    Returns:
        A message naming the first step, arrow or left-out path that differs, or the count that
        differs. An empty list means the page and the storyboard hold the same loop.
    """
    loop = _read(html)
    compared = [
        ("step", _only(loop.steps, "id", "name", "kind", "does"), _only(storyboard["step"], "id", "name", "kind", "does")),
        ("arrow", loop.arrows, _only(storyboard["arrow"], "id", "from", "to", "label")),
        ("left-out path", loop.paths, _only(storyboard["path"], "id", "from", "to", "shown_as", "taken_when")),
    ]
    problems = []
    for kind, on_page, designed in compared:
        if len(on_page) != len(designed):
            problems.append(f"{kind}s on the page: {len(on_page)}; in the storyboard: {len(designed)}")
        for page_item, design_item in zip(on_page, designed, strict=False):
            if page_item != design_item:
                problems.append(f"{kind} {design_item['id']}: the page has {page_item}, the storyboard has {design_item}")
                break
    return problems


def _storyboard() -> dict[str, Any]:
    return tomllib.loads(STORYBOARD.read_text(encoding="utf-8"))


def test_home_page_holds_the_storyboards_steps_arrows_and_paths() -> None:
    """The page's 11 steps, 15 arrows and 10 left-out paths are the storyboard's, word for word."""
    storyboard = _storyboard()
    assert (len(storyboard["step"]), len(storyboard["arrow"]), len(storyboard["path"])) == (11, 15, 10)
    problems = _loop_problems(HOME.read_text(encoding="utf-8"), storyboard)
    assert not problems, "The home page's loop differs from storyboard.toml:\n" + "\n".join(problems)


@pytest.mark.parametrize(
    ("original", "change", "problem"),
    [
        ("Reads the question before any search", "Reads the question before a search", "step read:"),
        ('data-step="plan" data-kind="plan"', 'data-step="plan" data-kind="work"', "step plan:"),
        ('<span class="step-name">Decline</span>', '<span class="step-name">Declines</span>', "step decline:"),
        ('data-from="read" data-to="plan" data-label="A question"', 'data-from="read" data-to="plan" data-label="Question"',
         "arrow read-plan:"),
        ('data-arrow="check-handoff" data-from="check"', 'data-arrow="check-handoff" data-from="review"',
         "arrow check-handoff:"),
        ('data-shown-as="loop"', 'data-shown-as="arrow"', "left-out path check-repair:"),
        ("The question is blank.", "The question is empty.", "left-out path blank-question:"),
        ('data-arrow="encoded-change" data-from="read" data-to="handoff" data-left-out',
         'data-arrow="encoded-change" data-from="read" data-to="handoff"', "arrows on the page: 16"),
    ],
)
def test_loop_check_names_each_planted_difference(original: str, change: str, problem: str) -> None:
    """A changed word, kind, end, label or mark on the page is reported against the storyboard."""
    html = HOME.read_text(encoding="utf-8")
    planted = html.replace(original, change, 1)
    assert planted != html
    assert any(found.startswith(problem) for found in _loop_problems(planted, _storyboard()))


def test_each_step_links_to_its_deep_dive_and_the_two_handoff_steps_share_one() -> None:
    """A step's link is /steps/<its id>/, except the ticket step's, which is the handoff page's.

    The 11 steps then link to 10 deep dives, as the design brief plans.
    """
    links = {step["id"]: step["link"] for step in _read(HOME.read_text(encoding="utf-8")).steps}
    assert links.pop("ticket") == links["handoff"] == "/steps/handoff/"
    assert links == {step: f"/steps/{step}/" for step in links}
    assert len(set(links.values())) == 10


def test_picker_offers_only_recorded_questions_and_none_recorded_for_a_page_alone() -> None:
    """Each question the picker offers has a recording, and none is in the page-only list."""
    offered = _read(HOME.read_text(encoding="utf-8")).questions
    page_only = {json.loads(line)["id"] for line in PAGE_ONLY.read_text(encoding="utf-8").splitlines() if line.strip()}
    assert offered, "The home page's picker offers no question"
    assert len(offered) == len(set(offered))
    assert not [question for question in offered if not (RECORDINGS / f"{question}.json").is_file()]
    assert not page_only & set(offered)
    assert page_only, "The page-only list is empty, so this test can't show that the picker leaves it out"


def test_home_page_quotes_the_briefs_one_line_exactly() -> None:
    """The line under the home page's heading is the design brief's line, letter for letter."""
    brief = " ".join(BRIEF.read_text(encoding="utf-8").split())
    start = brief.index(BRIEF_LINE_START)
    line = brief[start:brief.index('"', start)]
    assert line.endswith("policies.")
    assert line in _read(HOME.read_text(encoding="utf-8")).paragraphs
