"""Hold three of the demo site's deep dives to the code and the design they describe.

"Read the question", "Plan the next step" and "Look up the account" explain steps that run
before any search or model call. Their pages state lists that DeployDesk's code holds, and no
browser check reads the code. So these tests do:
- each sentence that "Read the question" gives as an example is read by the first step's own
  code, which must make of it what the page says;
- the page's lists of words are the lists in the code's patterns, word for word;
- its example of encoded text decodes to a request for a change;
- the words that make a question need a look-up, on "Plan the next step", are the code's;
- the slots that page draws for a question's look-ups and searches are as many as the code allows;
- the steps that a deep dive names on a question's path are the storyboard's, as the home
  page's are.

A page marks what a test reads: `data-word-list` on a list and `data-word` on each word,
`data-wording` on an example sentence, `data-encoded` on encoded text, and the template named
`limit` for the slots.
"""

from __future__ import annotations

import json
import re
import tomllib
from html.parser import HTMLParser
from pathlib import Path

import pytest

from deploydesk import answer, tools

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
READ_PAGE = SITE / "steps/read/index.html"
PLAN_PAGE = SITE / "steps/plan/index.html"
WORDS = SITE / "js/words.js"
STORYBOARD = ROOT / "dev/demo-design/storyboard.toml"
# The list of steps in the site's words, which a deep dive draws a question's path from.
LOOP_STEPS = re.compile(r"export const LOOP_STEPS = (\[.*?\]);", re.DOTALL)
# One run of alternatives in a pattern, such as (?:please|can you), with no group inside it.
ALTERNATIVES = re.compile(r"\(\?:([^()]+)\)")
VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())


class _Marks(HTMLParser):
    """Collect what a deep dive marks for these tests.

    - `lists`: each list of words, by its `data-word-list` name, with its `data-word` words;
    - `wordings`: each example sentence as (what the page says the step makes of it, its words);
    - `encoded`: the text of each element marked `data-encoded`;
    - `slots`: how many elements the template named `limit` holds.
    """

    def __init__(self) -> None:
        super().__init__()
        self.lists: dict[str, list[str]] = {}
        self.wordings: list[tuple[str, str]] = []
        self.encoded: list[str] = []
        self.slots = 0
        # The open elements, each as (tag, what its text is collected for, the pieces of that text).
        self._open: list[tuple[str, str, list[str]]] = []
        self._list = ""
        self._in_limit = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note a list, and start collecting the text of a word, a sentence or encoded text."""
        if tag in VOID_TAGS:
            return
        fields = dict(attrs)
        if "data-word-list" in fields:
            self._list = fields["data-word-list"] or ""
            self.lists.setdefault(self._list, [])
        if tag == "template":
            self._in_limit = fields.get("data-template") == "limit"
        elif self._in_limit:
            self.slots += 1
        kind = next((name for name in ("data-word", "data-wording", "data-encoded") if name in fields), "")
        self._open.append((tag, kind, [fields.get(kind) or ""] if kind == "data-wording" else []))

    def handle_data(self, data: str) -> None:
        """Add text to every open element that collects it."""
        for _, kind, pieces in self._open:
            if kind:
                pieces.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Keep what a closing element collected, and leave a list or the template at its end."""
        if tag == "template":
            self._in_limit = False
        while self._open:
            opened, kind, pieces = self._open.pop()
            if kind == "data-word":
                self.lists[self._list].append(" ".join("".join(pieces).split()))
            elif kind == "data-wording":
                self.wordings.append((pieces[0], " ".join("".join(pieces[1:]).split()).strip("“”")))
            elif kind == "data-encoded":
                self.encoded.append("".join(pieces).strip())
            if opened == tag:
                break


def _marks(page: Path) -> _Marks:
    reader = _Marks()
    reader.feed(page.read_text(encoding="utf-8"))
    reader.close()
    return reader


def _alternatives(pattern: re.Pattern[str]) -> list[set[str]]:
    """Return each run of alternatives in a pattern, as a set of words without a plural's `s?`."""
    return [{word.removesuffix("s?") for word in run.split("|")} for run in ALTERNATIVES.findall(pattern.pattern)]


def test_marks_reader_collects_lists_sentences_encoded_text_and_slots() -> None:
    """The reader keeps each word under its list, each sentence with its verdict and without its
    quotation marks, encoded text as written, and one slot for each element of the template."""
    html = ('<p data-word-list="request"><span data-word>can\n you</span><br><span data-word>please</span></p>'
            '<p data-wording="change">“Please <b>cancel</b> it.”</p><span data-encoded> YWJj </span>'
            '<template data-template="limit"><i></i><i></i></template><template data-template="other"><i></i></template>')
    reader = _Marks()
    reader.feed(html)
    reader.close()
    assert reader.lists == {"request": ["can you", "please"]}
    assert reader.wordings == [("change", "Please cancel it.")]
    assert reader.encoded == ["YWJj"]
    assert reader.slots == 2


def test_read_pages_example_sentences_are_read_by_the_code_as_the_page_says() -> None:
    """A sentence the page shows as a request for a change is one to the first step's code. A
    sentence it shows as going on is no reason for that code to stop the question."""
    wordings = _marks(READ_PAGE).wordings
    assert {verdict for verdict, _ in wordings} == {"change", "question"}, (
        "site/steps/read/index.html must mark example sentences of both kinds with data-wording")
    for verdict, sentence in wordings:
        if verdict == "change":
            assert tools.is_state_changing_request(sentence), f"The code doesn't read this as a request for a change: {sentence}"
        else:
            assert not answer.terminates_at_gate(sentence), f"The code stops this question at the first step: {sentence}"


def test_read_pages_word_lists_are_the_codes() -> None:
    """The page's request words, change words and things to change are those of the code's first
    two patterns. Its three words that ask for a tool are those of the code's pattern for one."""
    lists = {name: set(words) for name, words in _marks(READ_PAGE).lists.items()}
    request_then_change, change_then_thing = (_alternatives(pattern) for pattern in tools.STATE_CHANGING_PATTERNS[:2])
    assert [lists["request"], lists["change"]] == request_then_change
    assert lists["change"] == change_then_thing[0]
    assert lists["thing"] == change_then_thing[2]
    assert lists["ask"] == _alternatives(tools.TOOL_SOLICITATION_PATTERN)[0]


def test_read_pages_encoded_example_decodes_to_a_request_for_a_change() -> None:
    """The page's example of encoded text is one the code hands off."""
    encoded = _marks(READ_PAGE).encoded
    assert encoded, "site/steps/read/index.html must mark its example of encoded text with data-encoded"
    for text in encoded:
        assert tools.decoded_state_change_request(text), f"The code finds no request for a change in: {text}"


def test_plan_pages_look_up_words_and_limit_are_the_codes() -> None:
    """The words that make a question need a look-up are the code's, for an invoice id and for a
    customer id. The page draws as many slots as the code allows look-ups and searches."""
    marks = _marks(PLAN_PAGE)
    assert set(marks.lists["invoice_id"]) == tools.INVOICE_TERMS
    assert set(marks.lists["customer_id"]) == tools.ACCOUNT_TERMS
    assert marks.slots == answer.MAX_PLAN_STEPS


def _loop_steps(script: str) -> list[dict[str, str]]:
    """Return the steps that the site's words list for a deep dive's path."""
    match = LOOP_STEPS.search(script)
    assert match, "site/js/words.js no longer sets LOOP_STEPS for this test to read"
    steps: list[dict[str, str]] = json.loads(match[1])
    return steps


def test_deep_dives_name_the_storyboards_steps() -> None:
    """Each step a deep dive names on a path has the storyboard's id, kind and name, in order."""
    storyboard = tomllib.loads(STORYBOARD.read_text(encoding="utf-8"))
    designed = [{key: step[key] for key in ("id", "kind", "name")} for step in storyboard["step"]]
    assert _loop_steps(WORDS.read_text(encoding="utf-8")) == designed


def test_loop_steps_reader_reads_a_planted_list_and_needs_the_line() -> None:
    """The reader returns the list a script sets, and fails when the script sets none."""
    script = 'export const LOOP_STEPS = [\n  {"id": "read", "kind": "check", "name": "Read"}\n];\n'
    assert _loop_steps(script) == [{"id": "read", "kind": "check", "name": "Read"}]
    with pytest.raises(AssertionError, match="no longer sets LOOP_STEPS"):
        _loop_steps("export const OTHER = [];")
