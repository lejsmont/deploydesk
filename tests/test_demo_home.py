"""Check the demo site's home page as a file, without a browser.

The home page draws DeployDesk's loop with 11 steps, 14 arrows, and 9 paths that the
README's diagram leaves out. The page's HTML holds them, and the page's script reads them from
there. These tests hold that HTML to the design's storyboard, `dev/demo-design/storyboard.toml`:
- each step's id, name, kind and the sentences that say what it does, in the storyboard's order;
- each arrow's id, the two steps it joins and its label, in the storyboard's order;
- each left-out path's id, the two steps it joins, how it is shown and when the loop takes it.

They also hold the question picker to the recordings: every question it offers has a recording,
and none is in `dev/demo-site/page-only-questions.jsonl`, the questions in no question set that
were recorded for a deep dive. `make demo-site-check` plays the page in a browser;
`dev/demo-site/checks/home.mjs` holds those checks.

Each step links to its deep dive. These tests count 10 deep dives for the 11 steps, and hold the
links to the pages in `site/steps/`: every link opens a page that the folder holds, and the
folder holds no page that no step links to.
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
# The folder of the deep dives: one folder for each page, with the page as its `index.html`.
DEEP_DIVES = ROOT / "site/steps"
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
                self.arrows.append(arrow | {"label": fields.get("data-label", ""),
                                            "taken_when": fields.get("data-taken-when", "")})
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
        ("arrow", loop.arrows, _only(storyboard["arrow"], "id", "from", "to", "label", "taken_when")),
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
    """The page's 11 steps, 14 arrows and 7 left-out paths are the storyboard's, word for word."""
    storyboard = _storyboard()
    assert (len(storyboard["step"]), len(storyboard["arrow"]), len(storyboard["path"])) == (11, 14, 7)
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
        ('data-arrow="check-decline" data-from="check"', 'data-arrow="check-decline" data-from="review"',
         "arrow check-decline:"),
        ('data-taken-when="Always, after the search."', 'data-taken-when="Only if the search finds chunks."',
         "arrow search-plan:"),
        ('data-shown-as="loop"', 'data-shown-as="arrow"', "left-out path check-repair:"),
        ("The question is blank.", "The question is empty.", "left-out path blank-question:"),
        ('data-arrow="blank-question" data-from="read" data-to="decline" data-left-out',
         'data-arrow="blank-question" data-from="read" data-to="decline"', "arrows on the page: 15"),
    ],
)
def test_loop_check_names_each_planted_difference(original: str, change: str, problem: str) -> None:
    """A changed word, kind, end, label or mark on the page is reported against the storyboard."""
    html = HOME.read_text(encoding="utf-8")
    planted = html.replace(original, change, 1)
    assert planted != html
    assert any(found.startswith(problem) for found in _loop_problems(planted, _storyboard()))


def _deep_dive_problems(links: dict[str, str], deep_dives: Path) -> list[str]:
    """Return messages that name where the steps' links and the deep dives' folder differ.

    Args:
        links: Each step's id, with the address that its link opens, such as `/steps/read/`.
        deep_dives: The folder that holds the deep dives. A link to `/steps/read/` opens the
            page `read/index.html` in it.

    Returns:
        One message for each link that isn't `/steps/<name>/`, for each step whose link opens
        no page, and for each page in the folder that no step links to. An empty list means
        every link opens a page, and the folder holds those pages and no other.
    """
    pages = {page.relative_to(deep_dives).as_posix() for page in deep_dives.rglob("*.html")}
    linked: dict[str, list[str]] = {}
    problems = []
    for step, address in links.items():
        if not address.startswith("/steps/") or not address.endswith("/"):
            problems.append(f"step {step}: its link is {address}, not /steps/<name>/")
            continue
        linked.setdefault(f"{address.removeprefix('/steps/')}index.html", []).append(step)
    problems += [f"step {step}: its link opens no page: site/steps/{page} is missing"
                 for page, steps in linked.items() if page not in pages for step in steps]
    problems += [f"site/steps/{page}: no step links to this page" for page in sorted(pages - set(linked))]
    return problems


def test_each_step_links_to_its_deep_dive_and_the_two_handoff_steps_share_one() -> None:
    """A step's link is /steps/<its id>/, except the ticket step's, which is the handoff page's.

    The 11 steps then link to 10 deep dives, as the design brief plans. Every link opens a page
    in `site/steps/`, and that folder holds those 10 pages and no other.
    """
    links = {step["id"]: step["link"] for step in _read(HOME.read_text(encoding="utf-8")).steps}
    assert len(links) == 11
    problems = _deep_dive_problems(links, DEEP_DIVES)
    assert not problems, "The steps' links and site/steps/ differ:\n" + "\n".join(problems)
    assert len(list(DEEP_DIVES.rglob("*.html"))) == 10
    assert links.pop("ticket") == links["handoff"] == "/steps/handoff/"
    assert links == {step: f"/steps/{step}/" for step in links}
    assert len(set(links.values())) == 10


def test_deep_dive_check_names_a_planted_missing_page_a_stray_page_and_a_link_elsewhere(tmp_path: Path) -> None:
    """A step whose link opens no page is reported, once for each step that shares the link. So
    is a page that no step links to, and a link that leads outside the deep dives."""
    for page in ("read/index.html", "stray/index.html", "read/notes.html"):
        file = tmp_path / page
        file.parent.mkdir(exist_ok=True)
        file.write_text("<main></main>\n", encoding="utf-8")
    links = {"read": "/steps/read/", "handoff": "/steps/handoff/", "ticket": "/steps/handoff/", "plan": "/policies/"}
    assert _deep_dive_problems(links, tmp_path) == [
        "step plan: its link is /policies/, not /steps/<name>/",
        "step handoff: its link opens no page: site/steps/handoff/index.html is missing",
        "step ticket: its link opens no page: site/steps/handoff/index.html is missing",
        "site/steps/read/notes.html: no step links to this page",
        "site/steps/stray/index.html: no step links to this page",
    ]
    assert _deep_dive_problems({"read": "/steps/read/", "stray": "/steps/stray/"}, tmp_path) == [
        "site/steps/read/notes.html: no step links to this page",
    ]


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
