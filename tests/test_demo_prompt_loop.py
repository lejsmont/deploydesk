"""Hold the prompt loop's deep dive, on the demo site, to the history file.

The page is `site/prompt-loop/index.html`. It explains the prompt loop on one prompt edit,
and writes that prompt edit's figures into its own markup: no script fills it. So no browser
check can compare the figures with a data file, and these tests do:
- each figure that a row of the history file holds is marked on the page with `data-history`,
  and the marked text is what that row holds;
- the page marks the whole retest of its worked example, so a count can't lose its check by
  losing its mark;
- the page loads one script, `site/js/prompt-loop.js`, which runs the loop's picture. That
  script names none of a list of ways to load a file, write a word or build an element, and
  sets only the attributes on a short list. The browser check then compares the page's words
  and figures after the script ran;
- the loop's picture and the explanations in the box beside it hold the same steps, in the
  same order. The page marks the first explanation, and only it, as the one on show, so the
  box shows it before the script runs;
- the worked example names the loop's steps in order, each once, from step 1. It may stop
  before the last step;
- the page marks its own link in the menu as the current page, and has no link back to a
  question.

A mark is the row's number, a colon, and the path to the field, with a dot between keys:
`data-history="26:targets.fresh_14.after"`. The history file is
`prompt_loop/data/history.jsonl`, which records every change to DeployDesk's prompt files.

`tests/test_demo_deep_dive.py` and `tests/test_demo_design.py` hold the page to the rules
that every deep dive follows. `dev/demo-site/checks/prompt-loop.mjs` opens it in a browser,
presses the loop's controls, and compares the page's words with those it was served with. It
also reads the page with JavaScript off.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest

from prompt_loop import history
from tests.demo_design_helpers import SITE
from tests.demo_source_helpers import _read

PAGE = SITE / "prompt-loop/index.html"
# The one script the page may load, as the page names it. It runs the loop's picture.
SCRIPT = "/js/prompt-loop.js"
# What a script needs in order to load another script, read a file, write a word into the
# page or build an element. The loop's script may use none of them, in code or in a comment.
# why: these tests hold the page's figures to the history file by reading the page's own
# markup. A script that could write text could change a figure after that. Before taking a
# name off this list, give the page's figures a check that reads them in a browser.
SCRIPT_MAY_NOT_USE = (
    "import", "fetch", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon",
    "textContent", "innerText", "innerHTML", "outerHTML", "insertAdjacentHTML", "insertAdjacentText",
    "nodeValue", "createElement", "createElementNS", "createTextNode", "cloneNode", "append", "prepend",
    "replaceChildren", "replaceWith", "document.write", "document.writeln", "setText",
)
# The attributes the loop's script may set by name. None of them holds words that a visitor
# reads or hears.
# why: an attribute such as aria-label is read out by a screen reader, so setting one writes
# a word. Check that a new name holds no words before adding it.
SCRIPT_MAY_SET = frozenset({"aria-current", "aria-disabled", "data-playing"})
SET_ATTRIBUTE = re.compile(r"""\bsetAttribute\(\s*(?:"([^"]*)"|'([^']*)'|([^,)]*))""")
# why: the demo site's brief asks for one prompt edit that was kept as the page's worked
# example, and this is the one the page shows. When the page takes another, change this.
EXAMPLE = "change-0003"
VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())


class _Marks(HTMLParser):
    """Collect each element marked `data-history`, as (its place, mark, the element's text).

    An element's place is its line and how far along the line it starts, so two marks on one
    line keep their order.
    """

    def __init__(self) -> None:
        super().__init__()
        self.marks: list[tuple[tuple[int, int], str, str]] = []
        # The open elements, each as (tag, its place, its mark or "", the pieces of its text).
        self._open: list[tuple[str, tuple[int, int], str, list[str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Start collecting the text of a marked element."""
        if tag in VOID_TAGS:
            return
        self._open.append((tag, self.getpos(), (dict(attrs).get("data-history") or "").strip(), []))

    def handle_data(self, data: str) -> None:
        """Add text to every marked element it sits in."""
        for _, _, mark, pieces in self._open:
            if mark:
                pieces.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Keep the mark and the text of a marked element that closes."""
        while self._open:
            opened, place, mark, pieces = self._open.pop()
            if mark:
                self.marks.append((place, mark, " ".join("".join(pieces).split())))
            if opened == tag:
                break


def _marks(html: str) -> list[tuple[int, str, str]]:
    """Return a page's marks in page order, each as (line, mark, text)."""
    reader = _Marks()
    reader.feed(html)
    reader.close()
    return [(place[0], mark, text) for place, mark, text in sorted(reader.marks)]


def _rows(path: Path) -> dict[int, dict[str, Any]]:
    """Return the history file's rows, each under the number it holds."""
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {row["number"]: row for row in rows}


def _shown(value: Any) -> str | None:
    """Return the text a page must show for a field of the history file.

    A whole number is written as it is. A number with a fraction is a cost: dollars, to the
    cent. A list is shown as the count of its items, and text as it is. Returns `None` for a
    value that a page can't mark: true or false, nothing, or a group of fields.
    """
    if isinstance(value, bool) or value is None or isinstance(value, dict):
        return None
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        return f"${value:,.2f}"
    if isinstance(value, list):
        return str(len(value))
    return str(value)


def _history_problems(html: str, rows: dict[int, dict[str, Any]]) -> list[str]:
    """Check each figure a page marks `data-history` against the history file's rows.

    Returns one message for each mark, with its line, when:
    - the mark isn't a row's number, a colon and a path;
    - the history file has no row with that number, or the row has no such field;
    - the field holds a value that a page can't mark;
    - the marked text isn't what `_shown` returns for the field.
    """
    problems = []
    for line, mark, text in _marks(html):
        number, colon, path = mark.partition(":")
        if not colon or not number.isdigit() or not path:
            problems.append(f"line {line}: {mark!r} isn't a row's number, a colon and a field's path")
            continue
        if int(number) not in rows:
            problems.append(f"line {line}: the history file has no row {number}")
            continue
        value: Any = rows[int(number)]
        for key in path.split("."):
            if not isinstance(value, dict) or key not in value:
                problems.append(f"line {line}: row {number} has no field {path}")
                break
            value = value[key]
        else:
            wanted = _shown(value)
            if wanted is None:
                problems.append(f"line {line}: row {number}'s field {path} holds {value!r}, which a page can't mark")
            elif text != wanted:
                problems.append(f"line {line}: the page states {text!r} for row {number}'s field {path}, "
                                f"and the history file holds {wanted!r}")
    return problems


def _retest_marks(rows: dict[int, dict[str, Any]], change_id: str) -> set[str]:
    """Return the marks a page needs to show the whole retest of one prompt edit.

    That is each target question's and each held-out question's passes without the prompt
    edit and with it, the frozen 53 eval questions' passes on each side, the verdict and the
    cost. Every mark names the retest's own row.
    """
    retests = [row for row in rows.values() if row.get("change_id") == change_id and row["kind"] == "retested"]
    assert len(retests) == 1, f"The history file must hold one retest of {change_id}"
    retest = retests[0]
    number = retest["number"]
    wanted = {f"{number}:{group}.{question}.{side}" for group in ("targets", "held_out")
              for question in retest[group] for side in ("before", "after")}
    return wanted | {f"{number}:comparison.before_passes", f"{number}:comparison.after_passes",
                     f"{number}:verdict", f"{number}:cost.total"}


def test_each_marked_figure_is_the_history_files() -> None:
    """Each figure the page marks is the one that the named row of the history file holds."""
    html = PAGE.read_text(encoding="utf-8")
    assert _marks(html), f"{PAGE} marks no figure with data-history"
    problems = _history_problems(html, _rows(history.DEFAULT_HISTORY_PATH))
    assert not problems, "The prompt loop's page and the history file differ:\n" + "\n".join(problems)


def test_the_page_marks_the_whole_retest_of_its_worked_example() -> None:
    """The page marks every count of its worked example's retest, its verdict and its cost."""
    marked = {mark for _, mark, _ in _marks(PAGE.read_text(encoding="utf-8"))}
    missing = sorted(_retest_marks(_rows(history.DEFAULT_HISTORY_PATH), EXAMPLE) - marked)
    assert not missing, f"{PAGE} doesn't mark these figures of {EXAMPLE}'s retest: {missing}"


def _script_problems(files: list[str], script: str) -> list[str]:
    """Check which scripts a page loads, and that the loop's script names no listed way to write a word.

    `files` holds the stylesheets and scripts the page loads, as the page names them, and
    `script` is the text of the loop's script. Returns one message when:
    - the page loads any script but `SCRIPT`, or doesn't load `SCRIPT`;
    - the script holds a name in `SCRIPT_MAY_NOT_USE`, as a whole word, with its line;
    - the script sets an attribute that isn't in `SCRIPT_MAY_SET`, or one whose name isn't
      written out, with its line.
    """
    scripts = [file for file in files if not file.endswith(".css")]
    problems = [] if scripts == [SCRIPT] else [f"the page loads {scripts or 'no script'}, and must load only {SCRIPT}"]
    for number, line in enumerate(script.splitlines(), start=1):
        problems += [f"line {number}: the script uses {name}" for name in SCRIPT_MAY_NOT_USE
                     if re.search(rf"\b{re.escape(name)}\b", line)]
        for match in SET_ATTRIBUTE.finditer(line):
            name = match.group(1) if match.group(1) is not None else match.group(2)
            if name is None:
                problems.append(f"line {number}: the script sets an attribute whose name isn't written out")
            elif name not in SCRIPT_MAY_SET:
                problems.append(f"line {number}: the script sets the attribute {name}")
    return problems


def test_the_pages_one_script_reads_no_file_and_writes_no_word() -> None:
    """The page loads one script, which runs the loop's picture. That script imports nothing,
    reads no file, and uses nothing that writes a word or builds an element. So the page's
    figures stay as its own markup holds them."""
    page = _read(PAGE.read_text(encoding="utf-8"))
    script = (SITE / SCRIPT.lstrip("/")).read_text(encoding="utf-8")
    problems = _script_problems(page.files, script)
    assert not problems, "The prompt loop's page and its script:\n" + "\n".join(problems)


def test_the_page_marks_its_menu_link_and_has_no_back_link() -> None:
    """The page's menu marks the prompt loop's link as the current page. The prompt loop is
    no step of the loop, so the page has no link back to a question."""
    html = PAGE.read_text(encoding="utf-8")
    assert _read(html).current == ["/prompt-loop/"]
    assert "data-back-link" not in html


class _Loop(HTMLParser):
    """Collect the loop's steps from each place the page holds them.

    - `stations`: each station of the loop's picture, an element marked `data-ring-stop`, as
      (the number in its dot, its link's address, its `data-kind`);
    - `explained`: each explanation in the box, an element marked `data-ring-says`, as (its
      `id`, its `data-kind`, the number in its heading, whether it is marked `data-current`).
      The number is the text of the element marked `data-ring-number`;
    - `named`: the words of each step's label in the worked example, an element with the
      class `letter`, such as "Steps 1 and 2".
    """

    def __init__(self) -> None:
        super().__init__()
        self.stations: list[tuple[str, str, str]] = []
        self.explained: list[tuple[str, str, str, bool]] = []
        self.named: list[str] = []
        # The open elements, each as (tag, what it is: "station", "dot", "says", "number",
        # "letter" or "").
        self._open: list[tuple[str, str]] = []
        self._station: dict[str, str] = {}
        self._says: dict[str, str] = {}
        self._words: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note a station, its dot and its link, an explanation and its number, and a label."""
        if tag in VOID_TAGS:
            return
        fields = {name: value or "" for name, value in attrs}
        classes = fields.get("class", "").split()
        role = ""
        if "data-ring-stop" in fields:
            role, self._station = "station", {"kind": fields.get("data-kind", ""), "number": "", "href": ""}
        elif "data-ring-dot" in fields:
            role, self._words = "dot", []
        elif "data-ring-says" in fields:
            role, self._says = "says", {"id": fields.get("id", ""), "kind": fields.get("data-kind", ""), "number": "",
                                        "current": "yes" if "data-current" in fields else ""}
        elif "data-ring-number" in fields:
            role, self._words = "number", []
        elif "letter" in classes:
            role, self._words = "letter", []
        elif tag == "a" and any(kind == "station" for _, kind in self._open):
            self._station["href"] = fields.get("href", "")
        self._open.append((tag, role))

    def handle_data(self, data: str) -> None:
        """Collect the words of a dot, a number or a label."""
        if self._open and self._open[-1][1] in {"dot", "number", "letter"}:
            self._words.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Keep a station, an explanation, a number or a label's words when its element closes."""
        while self._open:
            opened, role = self._open.pop()
            words = " ".join("".join(self._words).split())
            if role == "station":
                self.stations.append((self._station["number"], self._station["href"], self._station["kind"]))
            elif role == "dot":
                self._station["number"] = words
            elif role == "says":
                self.explained.append((self._says["id"], self._says["kind"], self._says["number"], bool(self._says["current"])))
            elif role == "number":
                self._says["number"] = words
            elif role == "letter":
                self.named.append(words)
            if opened == tag:
                break


def _loop_problems(html: str) -> list[str]:
    """Check that a page's loop, its explanations and its worked example hold the same steps.

    Returns one message when:
    - the loop has no station;
    - a station's number isn't its place in the loop, counted from 1;
    - a station doesn't link to the explanation with its number, "#loop-<number>";
    - the explanations aren't one for each station, in the loop's order;
    - an explanation's `data-kind`, which sets its dot's colour, isn't its station's;
    - the number in an explanation's heading isn't its station's;
    - the explanations marked `data-current` aren't the first one alone. The stylesheet shows
      the marked explanation, so that is what the box shows before the script runs;
    - the worked example's labels don't name the steps in order, each once, from step 1, or
      name a step past the loop's last station. The example may stop before the last step,
      and must name at least one. A label that names no step, such as "After", is left out.
    """
    loop = _Loop()
    loop.feed(html)
    loop.close()
    if not loop.stations:
        return ["the page's loop has no station"]
    problems = []
    for place, (number, href, _) in enumerate(loop.stations, start=1):
        if number != str(place):
            problems.append(f"station {place} of the loop is numbered {number or 'nothing'}")
        if href != f"#loop-{place}":
            problems.append(f"station {place} of the loop links to {href or 'nothing'}, not #loop-{place}")
    wanted = [f"loop-{place}" for place in range(1, len(loop.stations) + 1)]
    names = [name for name, _, _, _ in loop.explained]
    if names != wanted:
        problems.append(f"the explanations are {names}, not {wanted}")
    else:
        for place, ((name, kind, number, _), station) in enumerate(zip(loop.explained, loop.stations, strict=True), start=1):
            if kind != station[2]:
                problems.append(f"the explanation {name} has the kind {kind or 'nothing'}, and its station has {station[2] or 'nothing'}")
            if number != str(place):
                problems.append(f"the explanation {name} is numbered {number or 'nothing'}")
        marked = [name for name, _, _, current in loop.explained if current]
        if marked != wanted[:1]:
            problems.append(f"the explanations marked data-current are {marked}, and only {wanted[0]} may be")
    named = [int(number) for label in loop.named for number in re.findall(r"\d+", label)]
    steps = len(loop.stations)
    if not named or named != list(range(1, len(named) + 1)) or named[-1] > steps:
        problems.append(f"the worked example names the steps {named}, not each step once, in order from step 1, "
                        f"and none past step {steps}")
    return problems


def test_the_loop_its_explanations_and_the_worked_example_hold_the_same_steps() -> None:
    """The loop's stations are numbered in order, and each links to its own explanation. The
    explanations follow the loop's order, and take their stations' numbers and colours. Only
    the first is marked as the one on show. The worked example names the steps in order, each
    once, from step 1, and may stop before the last step."""
    problems = _loop_problems(PAGE.read_text(encoding="utf-8"))
    assert not problems, "The loop's steps on the prompt loop's page:\n" + "\n".join(problems)


PLANTED_ROWS: dict[int, dict[str, Any]] = {
    7: {"number": 7, "kind": "retested", "change_id": "change-0009", "verdict": "failed",
        "targets": {"q_1": {"before": 0, "after": 3}}, "held_out": {"q_2": {"before": 3, "after": 1}},
        "comparison": {"before_passes": 51, "after_passes": 1250}, "cost": {"total": 2.5065269999999997},
        "failed_twice": ["q_3"], "started_failing": [], "rules": {"3": False}},
    8: {"number": 8, "kind": "accepted", "change_id": "change-0009", "reason": "Kept."},
}


def test_history_check_accepts_a_number_a_cost_a_count_and_a_word() -> None:
    """A whole number, a cost to the cent, a list's count and a word all pass as the row
    holds them. A mark's text may sit in elements of its own and run over two lines."""
    html = ('<p><b data-history="7:targets.q_1.after">3</b> of 3, and <b data-history="7:held_out.q_2.after"> 1\n</b>.</p>\n'
            '<p>Passed: <span data-history="7:comparison.after_passes"><i>1,250</i></span>.</p>\n'
            '<p>Cost: <b data-history="7:cost.total">$2.51</b>. Failed twice: <b data-history="7:failed_twice">1</b>.</p>\n'
            '<p>Started failing: <b data-history="7:started_failing">0</b>. Verdict: <i data-history="7:verdict">failed</i>.</p>\n'
            '<p>Row <span data-history="8:number">8</span>.</p>')
    assert [mark for _, mark, _ in _marks(html)] == [
        "7:targets.q_1.after", "7:held_out.q_2.after", "7:comparison.after_passes", "7:cost.total",
        "7:failed_twice", "7:started_failing", "7:verdict", "8:number"]
    assert _history_problems(html, PLANTED_ROWS) == []


@pytest.mark.parametrize("marked,problem", [
    ('<b data-history="7:targets.q_1.after">2</b>',
     "the page states '2' for row 7's field targets.q_1.after, and the history file holds '3'"),
    ('<b data-history="7:targets.q_1.after">3 of 3</b>',
     "the page states '3 of 3' for row 7's field targets.q_1.after, and the history file holds '3'"),
    ('<b data-history="7:cost.total">$2.50</b>',
     "the page states '$2.50' for row 7's field cost.total, and the history file holds '$2.51'"),
    ('<b data-history="7:cost.total">2.51</b>',
     "the page states '2.51' for row 7's field cost.total, and the history file holds '$2.51'"),
    ('<b data-history="7:comparison.after_passes">1250</b>',
     "the page states '1250' for row 7's field comparison.after_passes, and the history file holds '1,250'"),
    ('<b data-history="7:failed_twice">0</b>',
     "the page states '0' for row 7's field failed_twice, and the history file holds '1'"),
    ('<i data-history="7:verdict">passed</i>',
     "the page states 'passed' for row 7's field verdict, and the history file holds 'failed'"),
    ('<b data-history="7:targets.q_1.after"></b>',
     "the page states '' for row 7's field targets.q_1.after, and the history file holds '3'"),
    ('<b data-history="9:number">9</b>', "the history file has no row 9"),
    ('<b data-history="7:targets.q_4.after">3</b>', "row 7 has no field targets.q_4.after"),
    ('<b data-history="7:verdict.word">failed</b>', "row 7 has no field verdict.word"),
    ('<b data-history="7:targets.q_1">3</b>',
     "row 7's field targets.q_1 holds {'before': 0, 'after': 3}, which a page can't mark"),
    ('<b data-history="7:rules.3">Broken</b>', "row 7's field rules.3 holds False, which a page can't mark"),
    ('<b data-history="targets.q_1.after">3</b>', "'targets.q_1.after' isn't a row's number, a colon and a field's path"),
    ('<b data-history="seven:verdict">failed</b>', "'seven:verdict' isn't a row's number, a colon and a field's path"),
    ('<b data-history="7:">failed</b>', "'7:' isn't a row's number, a colon and a field's path"),
])
def test_history_check_names_each_planted_figure(marked: str, problem: str) -> None:
    """A planted figure that differs from its row is reported once, with its line. So is a
    cost off by a cent or without its dollar sign, a number without its comma, a mark that
    holds more than the figure, and a mark that names no row, no field or a field no page
    can mark."""
    html = f"<main>\n<p>Before the figure.</p>\n<p>The figure: {marked}.</p>\n</main>"
    assert _history_problems(html, PLANTED_ROWS) == [f"line 3: {problem}"]


def test_retest_marks_cover_the_planted_retest() -> None:
    """The marks a page needs are those of the one retest of the prompt edit: each question's
    passes on each side, the passes of the frozen 53 eval questions, the verdict and the cost.
    The planted row that kept the prompt edit adds no mark."""
    assert _retest_marks(PLANTED_ROWS, "change-0009") == {
        "7:targets.q_1.before", "7:targets.q_1.after", "7:held_out.q_2.before", "7:held_out.q_2.after",
        "7:comparison.before_passes", "7:comparison.after_passes", "7:verdict", "7:cost.total",
    }
    with pytest.raises(AssertionError, match="must hold one retest of change-0001"):
        _retest_marks(PLANTED_ROWS, "change-0001")


PLANTED_SCRIPT = """// Lights the line, and writes nothing.
const ring = document.querySelector("[data-ring]");
ring.dataset.ringStep = 1;
ring.querySelector("a").setAttribute("aria-current", "step");
"""


def test_script_check_accepts_the_one_script_when_it_only_sets_marks() -> None:
    """A page that loads its stylesheets and the one script passes, when that script only
    sets marks and the attributes it may set."""
    assert _script_problems(["/css/tokens.css", "/css/prompt-loop.css", SCRIPT], PLANTED_SCRIPT) == []


@pytest.mark.parametrize("files,problem", [
    (["/css/tokens.css"], "the page loads no script, and must load only /js/prompt-loop.js"),
    ([SCRIPT, "/js/data.js"], "the page loads ['/js/prompt-loop.js', '/js/data.js'], and must load only /js/prompt-loop.js"),
    (["/js/example.js"], "the page loads ['/js/example.js'], and must load only /js/prompt-loop.js"),
])
def test_script_check_names_a_planted_page_that_loads_another_script_or_none(files: list[str], problem: str) -> None:
    """A planted page that loads a second script, another script or no script is reported."""
    assert _script_problems(files, PLANTED_SCRIPT) == [problem]


@pytest.mark.parametrize("line,problem", [
    ('import {setText} from "./text.js";', "the script uses import"),
    ('const rows = await (await fetch("/data/history.json")).json();', "the script uses fetch"),
    ('figure.textContent = "3";', "the script uses textContent"),
    ('figure.innerHTML = "<b>3</b>";', "the script uses innerHTML"),
    ('ring.append(document.createTextNode("3"));', "the script uses createTextNode"),
    ("// This script may call fetch one day.", "the script uses fetch"),
    ('dot.setAttribute("aria-label", "3 of 3");', "the script sets the attribute aria-label"),
    ("dot.setAttribute(name, value);", "the script sets an attribute whose name isn't written out"),
])
def test_script_check_names_each_planted_line(line: str, problem: str) -> None:
    """A planted line that loads a script, reads a file, writes a word or sets an attribute
    that holds words is reported with its line. A name counts in a comment too."""
    found = _script_problems([SCRIPT], PLANTED_SCRIPT + line + "\n")
    assert f"line 5: {problem}" in found
    assert all(message.startswith("line 5: ") for message in found)


def _planted_loop(stations: str, explained: str, labels: str) -> str:
    return (f"<ol>{stations}</ol>\n<div>{explained}</div>\n"
            + "".join(f'<h3><span class="letter">{label}</span> A step</h3>' for label in labels.split("|")))


PLANTED_STATIONS = ('<li data-ring-stop data-kind="plan"><a href="#loop-1"><span data-ring-dot>1</span> First</a></li>'
                    '<li data-ring-stop data-kind="work"><a href="#loop-2"><span data-ring-dot>2</span> Second</a></li>'
                    '<li data-ring-stop data-kind="check"><a href="#loop-3"><span data-ring-dot>3</span> Third</a></li>')
PLANTED_EXPLAINED = ('<div id="loop-1" data-kind="plan" data-ring-says data-current><h4><span data-ring-number>1</span> One</h4></div>'
                     '<div id="loop-2" data-kind="work" data-ring-says><h4><span data-ring-number>2</span> Two</h4><svg><path d="M0 0"/></svg></div>'
                     '<div id="loop-3" data-kind="check" data-ring-says><h4><span data-ring-number>3</span> Three</h4></div>')


def test_loop_check_accepts_a_planted_loop_whose_three_places_agree() -> None:
    """A loop passes when its stations, its explanations and the worked example's labels hold
    the same steps in order, and only the first explanation is marked as the one on show. One
    label may name two steps, and a label may name none."""
    assert _loop_problems(_planted_loop(PLANTED_STATIONS, PLANTED_EXPLAINED, "Steps 1 and 2|Step 3|After")) == []


def test_loop_check_accepts_a_worked_example_that_stops_before_the_last_step() -> None:
    """A worked example passes when it names the first two steps of a loop of three, in order."""
    assert _loop_problems(_planted_loop(PLANTED_STATIONS, PLANTED_EXPLAINED, "Step 1|Step 2")) == []


@pytest.mark.parametrize("before,after,labels,problem", [
    ("<span data-ring-dot>2</span>", "<span data-ring-dot>4</span>", "Step 1|Step 2|Step 3",
     "station 2 of the loop is numbered 4"),
    ('href="#loop-3"', 'href="#loop-2"', "Step 1|Step 2|Step 3", "station 3 of the loop links to #loop-2, not #loop-3"),
    ('id="loop-2" data-kind="work"', 'id="loop-2" data-kind="check"', "Step 1|Step 2|Step 3",
     "the explanation loop-2 has the kind check, and its station has work"),
    ('<div id="loop-3" data-kind="check" data-ring-says><h4><span data-ring-number>3</span> Three</h4></div>', "",
     "Step 1|Step 2|Step 3", "the explanations are ['loop-1', 'loop-2'], not ['loop-1', 'loop-2', 'loop-3']"),
    ("<span data-ring-number>2</span>", "<span data-ring-number>5</span>", "Step 1|Step 2|Step 3",
     "the explanation loop-2 is numbered 5"),
    (' data-ring-says data-current>', ' data-ring-says>', "Step 1|Step 2|Step 3",
     "the explanations marked data-current are [], and only loop-1 may be"),
    ('data-kind="work" data-ring-says>', 'data-kind="work" data-ring-says data-current>', "Step 1|Step 2|Step 3",
     "the explanations marked data-current are ['loop-1', 'loop-2'], and only loop-1 may be"),
    ("First", "First", "Step 1|Step 3",
     "the worked example names the steps [1, 3], not each step once, in order from step 1, and none past step 3"),
    ("First", "First", "Step 1|Step 2|Step 2|Step 3",
     "the worked example names the steps [1, 2, 2, 3], not each step once, in order from step 1, and none past step 3"),
    ("First", "First", "Step 1|Step 2|Step 3|Step 4",
     "the worked example names the steps [1, 2, 3, 4], not each step once, in order from step 1, and none past step 3"),
    ("First", "First", "Before|After",
     "the worked example names the steps [], not each step once, in order from step 1, and none past step 3"),
])
def test_loop_check_names_each_planted_difference(before: str, after: str, labels: str, problem: str) -> None:
    """A planted station with another number or another link is reported. So is an
    explanation with another colour or another number, a missing explanation, a page that
    marks no explanation or two as the one on show, and a worked example that skips a step,
    names one twice, names a step past the last station, or names no step."""
    html = _planted_loop(PLANTED_STATIONS, PLANTED_EXPLAINED, labels)
    assert before in html
    assert _loop_problems(html.replace(before, after)) == [problem]


def test_loop_check_names_a_page_with_no_loop() -> None:
    """A page with no station is reported, so the check can't pass by reading nothing."""
    assert _loop_problems("<main><p>No loop here.</p></main>") == ["the page's loop has no station"]
