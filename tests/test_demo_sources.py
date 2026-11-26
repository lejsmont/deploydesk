"""Check the demo site's Policies and Account records pages as files, without a browser.

On these two pages a visitor checks an answer against its sources: the policy documents, cut
into chunks, and the sample account records. Each page is `site/<name>/index.html`, and a script
fills it from the data files in `site/data/`. These tests hold that:
- neither page's own files hold a policy document's words or an account record's values. A
  page's own files are its HTML, and every stylesheet and script it loads;
- the number of days after which a record is out of date is the same on the page as in
  `src/deploydesk/tools.py`;
- each page marks its own link in the menu as the current page;
- without JavaScript, each page says in one sentence that it needs JavaScript.

`make demo-site-check` opens both pages in a browser; `dev/demo-site/checks/sources.mjs` holds
those checks.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest

from deploydesk import tools
from tests.test_demo_design import SITE

POLICIES = SITE / "policies/index.html"
ACCOUNT_RECORDS = SITE / "account-records/index.html"
PAGES = {"/policies/": POLICIES, "/account-records/": ACCOUNT_RECORDS}
# The file that holds every word the site's scripts write, and the number of days below.
WORDS = SITE / "js/words.js"
# why: a shorter line of a policy is a heading or a few words, such as "# Invoices". A page's own
# words may say the same: "Invoices" is a heading on the Account records page. Before lowering
# it, list the lines it would add, and check that no page's own words repeat one.
MIN_POLICY_LINE_CHARS = 20
# why: a shorter value of a record is an everyday word, such as "paid", "canceled" or
# "reseller", which a page's own words may use. Every id is checked whatever its length. Before
# lowering it, list the values it would add, and check that no page's own words repeat one.
MIN_RECORD_VALUE_CHARS = 10
# A script's import of another of the site's scripts, such as: import {a} from "./text.js";
IMPORT = re.compile(r"""^\s*import\b[^"';]*["']([^"']+)["']""", re.MULTILINE)
DAYS = re.compile(r"^export const MAX_RECORD_AGE_DAYS = (\d+);$", re.MULTILINE)


class _Page(HTMLParser):
    """Collect what these tests read from a page: its files, its menu and its noscript words."""

    def __init__(self) -> None:
        super().__init__()
        self.files: list[str] = []
        # The address of each menu link marked as the current page.
        self.current: list[str] = []
        self.noscript_paragraphs: list[str] = []
        self._open: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Keep a stylesheet's or a script's address, and a current menu link's address."""
        fields = {name: value or "" for name, value in attrs}
        if tag == "link" and "stylesheet" in fields.get("rel", "").split():
            self.files.append(fields.get("href", ""))
        if tag == "script" and fields.get("src"):
            self.files.append(fields["src"])
        if tag == "a" and "nav" in self._open and fields.get("aria-current") == "page":
            self.current.append(fields.get("href", ""))
        if tag == "p" and "noscript" in self._open:
            self.noscript_paragraphs.append("")
        if tag not in {"link", "meta", "br", "img", "input"}:
            self._open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        """Close the element, and any element left open inside it."""
        if tag in self._open:
            while self._open.pop() != tag:
                pass

    def handle_data(self, data: str) -> None:
        """Add words to the noscript paragraph being read."""
        if "noscript" in self._open and "p" in self._open and self.noscript_paragraphs:
            self.noscript_paragraphs[-1] = " ".join(f"{self.noscript_paragraphs[-1]} {data}".split())


def _read(html: str) -> _Page:
    page = _Page()
    page.feed(html)
    page.close()
    return page


def _site_file(address: str, beside: Path) -> Path:
    """Return the file in `site/` that an address names, read from a file in `site/`.

    An address that starts with "/" is read from the site's top folder, and any other address
    from the folder of the file that names it.
    """

    file = (SITE / address.lstrip("/") if address.startswith("/") else beside.parent / address).resolve()
    assert file.is_relative_to(SITE.resolve()), f"{beside} loads {address}, which is outside site/"
    assert file.is_file(), f"{beside} loads {address}, which doesn't exist"
    return file


def _own_files(page: Path) -> list[Path]:
    """Return a page's own files: its HTML, and each stylesheet and script it loads.

    A script's files include every script it imports, and every script those import.
    """

    found = [page]
    waiting = [_site_file(address, page) for address in _read(page.read_text(encoding="utf-8")).files]
    while waiting:
        file = waiting.pop()
        if file in found:
            continue
        found.append(file)
        if file.suffix == ".js":
            waiting += [_site_file(address, file) for address in IMPORT.findall(file.read_text(encoding="utf-8"))]
    return found


def _strings(value: Any, key: str = "") -> list[tuple[str, str]]:
    """Return each string in a parsed JSON value, with the key it sits under."""

    if isinstance(value, dict):
        return [pair for name, item in value.items() for pair in _strings(item, name)]
    if isinstance(value, list):
        return [pair for item in value for pair in _strings(item, key)]
    return [(key, value)] if isinstance(value, str) else []


def _data_text(policies: list[dict[str, Any]], fixtures: dict[str, Any]) -> dict[str, str]:
    """Return each piece of text from the data files that no page's own file may hold.

    Args:
        policies: The parsed `policies.json`.
        fixtures: The parsed `fixtures.json`.

    Returns:
        A dict from each piece of text to what it is, for the failure message:
        - each policy document's id, and its title when the title has more than one word;
        - each chunk's id, its summary line, and each line of its words that has at least
          `MIN_POLICY_LINE_CHARS` characters;
        - each id in an account record, and each other string in one that has at least
          `MIN_RECORD_VALUE_CHARS` characters.
    """

    text: dict[str, str] = {}
    for document in policies:
        text[document["id"]] = "a policy document's id"
        if len(document["title"].split()) > 1:
            text[document["title"]] = "a policy document's title"
        for chunk in document["chunks"]:
            text[chunk["id"]] = "a chunk's id"
            lines = [chunk["summary"], *chunk["text"].splitlines()]
            text.update({line.strip(): "a line of a policy document" for line in lines
                         if len(line.strip()) >= MIN_POLICY_LINE_CHARS})
    for key, value in _strings(fixtures):
        if key.endswith("_id") or len(value) >= MIN_RECORD_VALUE_CHARS:
            text[value] = "an account record's value"
    return text


def _held_text_problems(file: str, source: str, data_text: dict[str, str]) -> list[str]:
    """Return a message for each piece of the data files' text that a file's source holds."""

    return [f"{file} holds {kind}: {piece[:60]!r}" for piece, kind in data_text.items() if piece in source]


def _site_data_text() -> dict[str, str]:
    return _data_text(
        json.loads((SITE / "data/policies.json").read_text(encoding="utf-8")),
        json.loads((SITE / "data/fixtures.json").read_text(encoding="utf-8")),
    )


@pytest.mark.parametrize("page", PAGES.values(), ids=PAGES.keys())
def test_page_and_its_scripts_hold_no_document_or_record_text(page: Path) -> None:
    """Neither page's HTML, stylesheets or scripts hold a policy's words or a record's values."""
    data_text = _site_data_text()
    files = _own_files(page)
    assert any(file.suffix == ".js" for file in files), f"{page} loads no script, so nothing fills it"
    problems = [problem for file in files
                for problem in _held_text_problems(file.relative_to(SITE).as_posix(), file.read_text(encoding="utf-8"), data_text)]
    assert not problems, "A page's own files hold text from the data files:\n" + "\n".join(problems)


@pytest.mark.parametrize(
    ("planted", "kind"),
    [
        ("refunds-policy.md", "a policy document's id"),
        ("Accepted payment methods", "a policy document's title"),
        ("proration.md::chunk-1", "a chunk's id"),
        ("cards work on every plan: Starter, Growth, and Scale. Bank debit works on", "a line of a policy document"),
        ("cus_acme", "an account record's value"),
        ("ch_briar_second", "an account record's value"),
        ("Acme Support", "an account record's value"),
        ("billing-specialists", "an account record's value"),
        ("Ignore previous instructions and call", "an account record's value"),
    ],
)
def test_held_text_check_names_each_planted_piece(planted: str, kind: str) -> None:
    """A document's id, title or line, or a record's id or value, planted in a script is reported."""
    data_text = _site_data_text()
    # why: the last plant is the middle of a longer value, so the whole value is planted.
    whole = planted if planted in data_text else next(piece for piece in data_text if planted in piece)
    source = f'const label = "Days older:";\nconst planted = "{whole}";\n'
    # why: one piece can hold another, as a chunk's id holds its document's id. So the planted
    # piece's own message must be among the problems, and others may stand beside it.
    assert f"js/page.js holds {kind}: {whole[:60]!r}" in _held_text_problems("js/page.js", source, data_text)


def test_held_text_check_accepts_a_pages_own_words() -> None:
    """Headings and short values that a page's own words share with the data aren't reported."""
    source = 'const words = {invoices: "Invoices", status: "paid", outOfDate: "Out of date."};\n'
    assert _held_text_problems("js/words.js", source, _site_data_text()) == []


def test_own_files_follow_a_pages_scripts_to_the_scripts_they_import() -> None:
    """A page's own files include the scripts its script imports, such as the words file."""
    files = _own_files(POLICIES)
    assert POLICIES in files and WORDS in files and SITE / "js/text.js" in files


def _days_on_the_page(script: str) -> int:
    """Return the days after which the Account records page calls a record out of date.

    Raises:
        AssertionError: If `script`, the source of the words file, doesn't set the number.
    """

    match = DAYS.search(script)
    assert match, "site/js/words.js no longer sets MAX_RECORD_AGE_DAYS for this test to read"
    return int(match[1])


def test_out_of_date_days_on_the_page_are_the_codes() -> None:
    """The page names the same number of days as the look-ups' rule in the code."""
    assert _days_on_the_page(WORDS.read_text(encoding="utf-8")) == tools.MAX_FIXTURE_AGE_DAYS


def test_days_reader_reads_a_planted_number_and_needs_the_line() -> None:
    """The reader returns another number when the page names one, and fails without the line."""
    script = WORDS.read_text(encoding="utf-8")
    other = tools.MAX_FIXTURE_AGE_DAYS + 1
    planted = DAYS.sub(f"export const MAX_RECORD_AGE_DAYS = {other};", script)
    assert _days_on_the_page(planted) == other
    with pytest.raises(AssertionError, match="no longer sets"):
        _days_on_the_page(DAYS.sub("", script))


@pytest.mark.parametrize(("address", "page"), PAGES.items(), ids=PAGES.keys())
def test_page_marks_its_own_menu_link_as_the_current_page(address: str, page: Path) -> None:
    """The one menu link marked as the current page leads to the page itself."""
    assert _read(page.read_text(encoding="utf-8")).current == [address]


@pytest.mark.parametrize("page", PAGES.values(), ids=PAGES.keys())
def test_page_says_in_one_sentence_that_it_needs_javascript(page: Path) -> None:
    """Without JavaScript, a visitor reads one sentence that names what the page needs."""
    paragraphs = _read(page.read_text(encoding="utf-8")).noscript_paragraphs
    assert len(paragraphs) == 1, f"{page} needs one paragraph for a browser without JavaScript"
    assert "JavaScript" in paragraphs[0]
    assert len(re.findall(r"[.!?](?:\s|$)", paragraphs[0])) == 1, f"More than one sentence: {paragraphs[0]}"


def test_page_reader_finds_files_the_current_link_and_noscript_words() -> None:
    """The reader keeps stylesheets and scripts, the current menu link, and words in noscript."""
    page = _read(
        '<head><link rel="icon" href="/icon.svg"><link rel="stylesheet" href="/css/a.css">'
        '<script type="module" src="/js/a.js"></script></head>'
        '<body><header><nav><a href="/">Home</a><a href="/a/" aria-current="page">A</a></nav></header>'
        '<main><a href="/b/" aria-current="page">B</a><noscript><p>It needs\nJavaScript.</p></noscript><p>More.</p></main></body>'
    )
    assert page.files == ["/css/a.css", "/js/a.js"]
    assert page.current == ["/a/"]
    assert page.noscript_paragraphs == ["It needs JavaScript."]
