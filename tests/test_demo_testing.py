"""Hold the page "How DeployDesk is tested", on the demo site, to the records it names.

The page is `site/testing/index.html`. It shows how DeployDesk's answers are checked, and
writes each measured figure into its own markup, from a dated record in this repository: a
report under `evals/reports/`, or another file such as `evals/datasets/README.md`. No script
writes a figure, apart from today's count of policy documents. So no browser check can
compare the figures with a data file, and these tests do:
- each figure is marked on the page with `data-report`, and the marked text is on the line
  of the record that the mark names;
- every number in a picture or a table carries such a mark, so a figure can't lose its check
  by losing its mark. A date needs none;
- today's count of policy documents is in no element of the page: the script writes it;
- the page names one script, marks its own link in the menu as the current page, and has no
  link back to a question.

A mark is the record's path from the repository's root, a colon, and a line's number:
`data-report="evals/reports/2026-11-05-reference-run.md:43"`.

The marked text must be on that line as it is written, as a whole word or a whole number.
So "2" isn't found in "21", and "Run 1" isn't found in "Run 12". The check also allows these
rewrites, and no other:
- "48 of 53" for "48/53";
- a figure rounded to the places the page shows: "$0.0086" for "$0.008563". The line's
  figure must have more decimal places, and round to the page's;
- seconds for milliseconds: "3.3 s" for "3,286.030";
- a model's name for its id: "Claude Sonnet 5.5" for "claude-sonnet-5-5";
- a number for its word, up to twelve: "3" for "three";
- "[…]" for words left out of a quotation: "Did invoice […] include credits?" for the same
  question with the invoice's id in it;
- a record's own name, without its ending, for any line of it. So the page can name a report
  only as its file is named: "2026-11-05-reference-run".

What these tests don't read: a number written as a word, a drawing's dots, and a drawing's
text alternative. The page's own comment says to change those with the figure beside them.

`tests/test_demo_deep_dive.py` and `tests/test_demo_design.py` hold every page under `site/`
to the shared frame, the readers' words and the barred phrases, and so this page too. The
last tests here show that those checks read a planted page at this page's address.
`dev/demo-site/checks/testing.mjs` opens the page in a browser.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal
from html.parser import HTMLParser
from pathlib import Path

import pytest

from tests.demo_deep_dive_helpers import (
    BARRED_PHRASES,
    _site_markup,
    _site_markup_problems,
    _site_pages,
    _site_pages_and_scripts,
    _site_phrase_problems,
)
from tests.demo_design_helpers import PROJECT_ROOT, SITE, _site_word_problems
from tests.demo_source_helpers import _read

PAGE = SITE / "testing/index.html"
# The one script the page may load, as the page names it. It writes today's count of policy documents.
SCRIPT = "/js/testing.js"
VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())
# The elements whose numbers must each carry a mark.
MEASURED_IN = frozenset({"figure", "table"})
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
# A number as a page or a record writes it: digits, with commas or a point between them.
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
# A number on a record's line, with the dollar sign before it, if any.
LINE_NUMBER = re.compile(r"(?<![\w.])(\$?)(\d+(?:,\d{3})*(?:\.\d+)?)")
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                "eleven", "twelve")
LEFT_OUT = "[…]"


class _Marked(HTMLParser):
    """Collect a page's marked figures, and the words of its pictures and tables that carry no mark.

    - `marks`: each element marked `data-report`, as (its place, the mark, the element's text).
      A place is a line and how far along the line the element starts, so two marks on one
      line keep their order.
    - `unmarked`: each piece of text that sits in a `figure` or a `table` and in no marked
      element, as (line, text).
    - `counts`: the text of each element marked `data-policy-documents`.
    """

    def __init__(self) -> None:
        super().__init__()
        self.marks: list[tuple[tuple[int, int], str, str]] = []
        self.unmarked: list[tuple[int, str]] = []
        self.counts: list[str] = []
        # The open elements, each as (tag, place, mark or "", whether it is marked
        # data-policy-documents, the pieces of its text).
        self._open: list[tuple[str, tuple[int, int], str, bool, list[str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note an element's mark, and whether it is marked data-policy-documents."""
        if tag in VOID_TAGS:
            return
        fields = dict(attrs)
        self._open.append((tag, self.getpos(), (fields.get("data-report") or "").strip(),
                           "data-policy-documents" in fields, []))

    def handle_data(self, data: str) -> None:
        """Add text to every element it sits in, and keep it when it is measured and unmarked."""
        for _, _, _, _, pieces in self._open:
            pieces.append(data)
        tags = {tag for tag, *_ in self._open}
        if tags & MEASURED_IN and not any(mark for _, _, mark, _, _ in self._open):
            first = self.getpos()[0]
            self.unmarked += [(first + offset, piece) for offset, piece in enumerate(data.split("\n"))]

    def handle_endtag(self, tag: str) -> None:
        """Keep the text of a marked element, and of a count's element, when it closes."""
        if not any(opened == tag for opened, *_ in self._open):
            return
        while self._open:
            opened, place, mark, count, pieces = self._open.pop()
            text = " ".join("".join(pieces).split())
            if mark:
                self.marks.append((place, mark, text))
            if count:
                self.counts.append(text)
            if opened == tag:
                break


def _marked(html: str) -> _Marked:
    reader = _Marked()
    reader.feed(html)
    reader.close()
    return reader


def _marks(html: str) -> list[tuple[int, str, str]]:
    """Return a page's marks in page order, each as (line, mark, text)."""
    return [(place[0], mark, text) for place, mark, text in sorted(_marked(html).marks)]


def _whole(wanted: str, line: str) -> bool:
    """Say whether `wanted` is on `line` as whole words or whole numbers.

    Where `wanted` starts or ends with a letter or a digit, no letter or digit may touch that
    end on the line. Nor may the rest of a number: so "2" isn't found in "2.6" or in "1,2".
    """
    pattern = re.escape(wanted)
    if wanted[:1].isalnum():
        pattern = r"(?<![A-Za-z0-9])(?<!\d[.,])" + pattern
    if wanted[-1:].isalnum():
        pattern += r"(?![A-Za-z0-9])(?![.,]\d)"
    return re.search(pattern, line) is not None


def _places(number: str) -> int:
    """Return how many decimal places a written number has."""
    return len(number.partition(".")[2])


def _rounded(written: Decimal, places: int) -> Decimal:
    """Round a number half up, to `places` decimal places."""
    return written.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _as_written(text: str, line: str, record: Path) -> bool:
    """The text is on the line as the page writes it."""
    return _whole(text, line)


def _of_for_slash(text: str, line: str, record: Path) -> bool:
    """ "48 of 53" for "48/53"."""
    slashed = re.sub(r"\b(\d+) of (\d+)\b", r"\1/\2", text)
    return slashed != text and _whole(slashed, line)


def _rounded_figure(text: str, line: str, record: Path) -> bool:
    """A figure rounded to the places the page shows: "$0.0086" for "$0.008563"."""
    shown = re.fullmatch(r"(\$?)(\d+(?:\.\d+)?)", text)
    if not shown:
        return False
    places = _places(shown[2])
    return any(sign == shown[1] and _places(number) > places
               and _rounded(Decimal(number.replace(",", "")), places) == Decimal(shown[2])
               for sign, number in LINE_NUMBER.findall(line))


def _seconds_for_milliseconds(text: str, line: str, record: Path) -> bool:
    """Seconds for milliseconds: "3.3 s" for "3,286.030"."""
    shown = re.fullmatch(r"(\d+(?:\.\d+)?) s", text)
    if not shown:
        return False
    return any(not sign and _rounded(Decimal(number.replace(",", "")) / 1000, _places(shown[1])) == Decimal(shown[1])
               for sign, number in LINE_NUMBER.findall(line))


def _model_name_for_id(text: str, line: str, record: Path) -> bool:
    """A model's name for its id: "Claude Sonnet 5.5" for "claude-sonnet-5-5"."""
    if not re.fullmatch(r"Claude [A-Z][a-z]+ \d+(?:\.\d+)?", text):
        return False
    model_id = re.sub(r"[ .]", "-", text.lower())
    # why: "claude-sonnet-5" must not be found in "claude-sonnet-5-5", which is another model.
    return re.search(r"(?<![\w-])" + re.escape(model_id) + r"(?![\w-])", line) is not None


def _number_for_word(text: str, line: str, record: Path) -> bool:
    """A number for its word, up to twelve: "3" for "three"."""
    return text.isdigit() and int(text) < len(NUMBER_WORDS) and _whole(NUMBER_WORDS[int(text)], line.lower())


def _words_left_out(text: str, line: str, record: Path) -> bool:
    """ "[…]" for words left out of a quotation. Each "[…]" stands for at least one character."""
    if LEFT_OUT not in text:
        return False
    return re.search(".+?".join(re.escape(part) for part in text.split(LEFT_OUT)), line) is not None


def _records_own_name(text: str, line: str, record: Path) -> bool:
    """A record's own name, without its ending, for any line of it."""
    return text == record.stem


# Each way a marked text may be on its record's line: first as written, then each rewrite.
# why: every rewrite lets a page differ from its record in one more way, so each needs a
# reviewed diff, a line in this module's docstring, and a passing and a failing planted case.
REWRITES: tuple[Callable[[str, str, Path], bool], ...] = (
    _as_written, _of_for_slash, _rounded_figure, _seconds_for_milliseconds, _model_name_for_id,
    _number_for_word, _words_left_out, _records_own_name,
)


def _report_problems(html: str, root: Path) -> list[str]:
    """Check each figure a page marks `data-report` against the record's line that it names.

    `root` is the folder that the marks' paths start from. Returns one message for each mark,
    with its line on the page, when:
    - the mark isn't a path, a colon and a line's number;
    - the path leads out of `root`, or names no file there;
    - the file has no such line;
    - the marked element holds no text;
    - the text isn't on that line, as written or by one of `REWRITES`.
    """
    problems = []
    for line, mark, text in _marks(html):
        path, colon, number = mark.rpartition(":")
        if not colon or not path or not number.isdigit():
            problems.append(f"line {line}: {mark!r} isn't a record's path, a colon and a line's number")
            continue
        record = (root / path).resolve()
        if not record.is_relative_to(root.resolve()) or not record.is_file():
            problems.append(f"line {line}: no record is at {path}")
            continue
        lines = record.read_text(encoding="utf-8").splitlines()
        if not 1 <= int(number) <= len(lines):
            problems.append(f"line {line}: {path} has no line {number}")
            continue
        if not text:
            problems.append(f"line {line}: the element marked {mark} holds no text")
        elif not any(rewrite(text, lines[int(number) - 1], record) for rewrite in REWRITES):
            problems.append(f"line {line}: the page states {text!r}, which isn't on line {number} of {path}")
    return problems


def _unmarked_number_problems(html: str) -> list[str]:
    """Return one message for each number in a picture or a table that carries no mark.

    A number is a run of digits, with any commas or points between them. A date written as
    2026-11-05 is no number. A number counts when it sits in a `figure` or a `table` and in
    no element marked `data-report`.
    """
    return [f"line {line}: the number {number.group()!r} sits in a picture or a table, and carries no data-report mark"
            for line, text in _marked(html).unmarked for number in NUMBER.finditer(DATE.sub(" ", text))]


def test_each_marked_figure_is_on_its_records_line() -> None:
    """Each figure the page marks is on the line of the record that its mark names."""
    html = PAGE.read_text(encoding="utf-8")
    assert _marks(html), f"{PAGE} marks no figure with data-report"
    problems = _report_problems(html, PROJECT_ROOT)
    assert not problems, "The page and its records differ:\n" + "\n".join(problems)


def test_every_number_in_a_picture_or_a_table_is_marked() -> None:
    """No picture and no table of the page holds a number without a mark, apart from dates."""
    problems = _unmarked_number_problems(PAGE.read_text(encoding="utf-8"))
    assert not problems, "Numbers without a mark:\n" + "\n".join(problems)


def test_todays_count_of_policy_documents_is_not_written_on_the_page() -> None:
    """The page marks where today's count of policy documents goes, and leaves it empty: the
    script writes the count from the site's data files."""
    counts = _marked(PAGE.read_text(encoding="utf-8")).counts
    assert counts, "The page must mark an element data-policy-documents"
    assert not any(counts), f"An element marked data-policy-documents holds text: {counts}"


def test_the_page_loads_one_script_and_marks_its_own_menu_link() -> None:
    """The page names one script, marks its own link in the menu as the current page, and has
    no link back to a question."""
    html = PAGE.read_text(encoding="utf-8")
    page = _read(html)
    assert [file for file in page.files if file.endswith(".js")] == [SCRIPT]
    assert page.current == ["/testing/"]
    assert "data-back-link" not in html
    assert re.search(r"<h1\b[^>]*>(?:<span[^>]*>)*How DeployDesk is tested<", html), "The page's name changed"


def _planted(tmp_path: Path, line: str, record: str = "reports/2026-01-02-planted-run.md") -> Path:
    """Write one planted record that holds `line` as its second line, and return its folder."""
    file = tmp_path / record
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(f"# A planted record\n{line}\nA last line.\n", encoding="utf-8")
    return tmp_path


def _page_with(text: str, mark: str = "reports/2026-01-02-planted-run.md:2") -> str:
    """Return a page whose second line marks `text` with `mark`, inside a picture."""
    return f'<figure><figcaption>A picture</figcaption>\n<p>It holds <b data-report="{mark}">{text}</b>.</p>\n</figure>'


# One row for each way a text may be on a record's line: the line, a text that the way allows,
# and a text that no way allows.
PLANTED_REWRITES = [
    ("as written", "| 1 | 51/53 | none | 2 | 2.6 s | [Run 1](other.md) |", "2.6 s", "2.5 s"),
    ("as a whole number", "The answer keys call for 21 handoffs, at 2.6 s each.", "21", "2"),
    ("as whole words", "| [Run 12](other.md) | none |", "none", "Run 1"),
    ("of for a slash", "| frozen | on | 53 | 48/53 (0.9057) |", "48 of 53", "49 of 53"),
    ("rounded", "| frozen | off | $0.453826 | $0.008563 |", "$0.0086", "$0.0085"),
    ("rounded, with the same sign", "| frozen | off | 0.9434 | $0.008563 |", "0.94", "$0.94"),
    ("never rounded to more places", "| frozen | off | $0.009 |", "$0.009", "$0.0086"),
    ("seconds for milliseconds", "| frozen | on | 53 | 16,027.800 | $0.747622 |", "16.0 s", "16.1 s"),
    ("a model's name for its id", "| Answer model | Anthropic `claude-sonnet-5-5` |", "Claude Sonnet 5.5", "Claude Sonnet 5"),
    ("an older model's name for its id", "| Answerer | Anthropic; `claude-sonnet-5` |", "Claude Sonnet 5", "Claude Opus 5"),
    ("a number for its word", "- Each question was answered three times, by one model.", "3", "4"),
    ("words left out", '{"id":"planted","question":"Did invoice inv_planted_07 include credits?"}',
     "Did invoice […] include credits?", "Did invoice […] include taxes?"),
    ("words left out, and not nothing", "Did invoice include credits, or debits?", "Did invoice include […], or debits?",
     "Did invoice include credits[…], or debits?"),
    ("the record's own name", "Any line.", "2026-01-02-planted-run", "2026-01-03-planted-run"),
]


@pytest.mark.parametrize("line,allowed,refused", [row[1:] for row in PLANTED_REWRITES],
                         ids=[row[0] for row in PLANTED_REWRITES])
def test_report_check_allows_each_rewrite_and_no_more(tmp_path: Path, line: str, allowed: str, refused: str) -> None:
    """Each way a text may be on its record's line passes on a planted record, and a text
    that differs by one figure or one word is reported, with its line on the page."""
    root = _planted(tmp_path, line)
    assert _report_problems(_page_with(allowed), root) == []
    assert _report_problems(_page_with(refused), root) == [
        f"line 2: the page states {refused!r}, which isn't on line 2 of reports/2026-01-02-planted-run.md",
    ]


@pytest.mark.parametrize("mark,problem", [
    ("reports/2026-01-02-planted-run.md", "'reports/2026-01-02-planted-run.md' isn't a record's path, a colon and a line's number"),
    ("reports/2026-01-02-planted-run.md:two", "'reports/2026-01-02-planted-run.md:two' isn't a record's path, a colon and a line's number"),
    (":2", "':2' isn't a record's path, a colon and a line's number"),
    ("reports/another-run.md:2", "no record is at reports/another-run.md"),
    ("../outside.md:1", "no record is at ../outside.md"),
    ("reports:2", "no record is at reports"),
    ("reports/2026-01-02-planted-run.md:4", "reports/2026-01-02-planted-run.md has no line 4"),
    ("reports/2026-01-02-planted-run.md:0", "reports/2026-01-02-planted-run.md has no line 0"),
])
def test_report_check_names_a_planted_mark_that_leads_nowhere(tmp_path: Path, mark: str, problem: str) -> None:
    """A mark with no line, a record that isn't there or lies outside the folder, and a line
    that the record doesn't have are each reported."""
    root = _planted(tmp_path / "inside", "It passed 51/53.")
    (tmp_path / "outside.md").write_text("51 of 53\n", encoding="utf-8")
    assert _report_problems(_page_with("51 of 53", mark), root) == [f"line 2: {problem}"]


def test_report_check_names_a_planted_mark_on_an_empty_element(tmp_path: Path) -> None:
    """A marked element with no text is reported, so an empty mark can't pass by matching nothing."""
    root = _planted(tmp_path, "It passed 51/53.")
    assert _report_problems(_page_with(" "), root) == [
        "line 2: the element marked reports/2026-01-02-planted-run.md:2 holds no text",
    ]


def test_marks_are_read_in_page_order_with_their_lines_and_tidied_text() -> None:
    """Two marks on one line keep their order. A mark's text is joined across the elements
    inside it and across line breaks, and the mark keeps the line it starts on."""
    html = ('<p><b data-report="a.md:1">51 of 53</b> and <span data-report="b.md:2">2.6 <i>s</i></span></p>\n'
            '<table><tr><th data-report="a.md:3">Run\n   1</th></tr></table>')
    assert _marks(html) == [(1, "a.md:1", "51 of 53"), (1, "b.md:2", "2.6 s"), (2, "a.md:3", "Run 1")]


@pytest.mark.parametrize("html,problems", [
    ("<figure><figcaption>Runs</figcaption>\n<p>It passed 51 of 53.</p></figure>",
     ["line 2: the number '51' sits in a picture or a table, and carries no data-report mark",
      "line 2: the number '53' sits in a picture or a table, and carries no data-report mark"]),
    ("<table><tr><th>Run 1</th>\n<td>$1,234.50</td></tr></table>",
     ["line 1: the number '1' sits in a picture or a table, and carries no data-report mark",
      "line 2: the number '1,234.50' sits in a picture or a table, and carries no data-report mark"]),
    ('<figure><figcaption>Measured on 2026-11-05 with Claude Sonnet 5.5</figcaption></figure>',
     ["line 1: the number '5.5' sits in a picture or a table, and carries no data-report mark"]),
    ('<figure><figcaption>Runs</figcaption><p><b data-report="a.md:1">51 of 53</b>, in 3 runs.</p></figure>',
     ["line 1: the number '3' sits in a picture or a table, and carries no data-report mark"]),
])
def test_number_check_names_each_planted_number_without_a_mark(html: str, problems: list[str]) -> None:
    """A number in a picture's words or a table's cells is reported when no marked element
    holds it. So is the number in a model's name, and a number beside a marked one."""
    assert _unmarked_number_problems(html) == problems


def test_number_check_accepts_marked_numbers_dates_and_numbers_outside_pictures() -> None:
    """A marked number passes, inside an element in the marked one too. So do a date, a
    number written as a word, and a number in a paragraph that sits in no picture or table."""
    html = ('<p>The reference run is 3 runs of 53 questions.</p>\n'
            '<figure><figcaption>Measured on 2026-11-05, in three runs</figcaption>\n'
            '<p data-report="a.md:1">It passed <b>51</b> of 53.</p>\n'
            '<table><tr><td><span data-report="a.md:2">2.6 s</span></td></tr></table></figure>')
    assert _unmarked_number_problems(html) == []


def test_count_reader_keeps_the_text_of_each_place_for_todays_count() -> None:
    """An empty place for today's count is read as empty, and a place with a count written in
    it is read with that count."""
    assert _marked("<p>Today: <b data-policy-documents></b>.</p>").counts == [""]
    assert _marked("<p>Today: <b data-policy-documents>30</b>.</p>").counts == ["30"]


def test_the_site_wide_checks_read_this_page_and_its_scripts() -> None:
    """The checks that every page of the site must pass find this page, its script and the
    module that script shares with the deep dive "Review, if switched on"."""
    assert PAGE in _site_pages()
    read = _site_pages_and_scripts(SITE)
    assert {PAGE, SITE / "js/testing.js", SITE / "js/manifest.js"} <= set(read)
    manifest = json.loads((SITE / "data/manifest.json").read_text(encoding="utf-8"))
    assert isinstance(manifest["policy_documents"], int), "manifest.json must hold the count the page shows"


def test_the_site_wide_checks_fail_on_a_planted_page_at_this_pages_address(tmp_path: Path) -> None:
    """A planted page at `testing/index.html` is reported by the check of barred phrases, by
    the check of the readers' words and by the check of the shared frame."""
    planted = tmp_path / "site/testing/index.html"
    planted.parent.mkdir(parents=True)
    words = ("<main>\n<p>Each answer was read by a person.</p>\n"
             "<p>See golden_53 in 2026-11-05-reference-run.md, which is immutable.</p>\n</main>\n")
    planted.write_text(words, encoding="utf-8")
    assert _site_phrase_problems(tmp_path / "site") == [
        f'testing/index.html: line 2: "a person": {BARRED_PHRASES["a person"]}',
    ]
    assert _site_word_problems("testing/index.html", words) == [
        "testing/index.html:3: file name '2026-11-05-reference-run.md'",
        "testing/index.html:3: word joined by underscores 'golden_53'",
        "testing/index.html:3: listed word 'immutable'",
    ]
    home = (SITE / "index.html").read_text(encoding="utf-8")
    page = PAGE.read_text(encoding="utf-8")
    assert _site_markup_problems(page, "/testing/index.html", _site_markup(home)) == []
    without_link = page.replace('<a href="/prompt-loop/">Prompt loop</a>', "", 1)
    assert without_link != page
    assert _site_markup_problems(without_link, "/testing/index.html", _site_markup(home)) == [
        "the page frame differs from the home page's",
    ]
