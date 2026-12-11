"""Hold the demo site's deep dives to the code and the design they describe.

"Read the question", "Plan the next step" and "Look up the account" explain steps that run
before any search or model call. Their pages state lists that DeployDesk's code holds, and no
browser check reads the code. So these tests do:
- the first step's code reads each marked example sentence on any step page and must make
  of it what the page says;
- the Read page's word lists match the code's patterns and its list of openers that need an
  account pointer;
- its example of encoded text decodes to a request for a change;
- the words that make a question need a look-up, on "Plan the next step", are the code's;
- the slots on that page match the default look-up limit;
- the steps that a deep dive names on a question's path are the storyboard's, as the home
  page's are.

"Write a draft", "Check the result" and "Review, if switched on" state numbers that the code
sets, such as the most tokens a reply may have. So do "Plan the next step", "Look up the account",
"Decline" and "Hand off". These tests hold each number to the code. They also check the fields
of the answer model's reply against the fields that the code asks for.

"Hand off" also names the one change that a ticket request can ask for. These tests hold it to
the code's list of allowed changes. The page says that DeployDesk builds a ticket from the ticket
template, and links to the template on the Account records page. So these tests also hold the
site's copy of the template to the one that the code builds a ticket from.

A page marks what a test reads: `data-word-list` on a list and `data-word` on each word,
`data-wording` on an example sentence, `data-encoded` on encoded text, the template named
`limit` for the slots, `data-limit` on a number that the code sets, and `data-reply-field` on a
field of the reply. "Hand off" marks the allowed change with `data-allowed-change`.
"""

from __future__ import annotations

import inspect
import json
import re
import tomllib
from html.parser import HTMLParser
from pathlib import Path

import pytest

from deploydesk import answer, config, schema, tools

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
READ_PAGE = SITE / "steps/read/index.html"
PLAN_PAGE = SITE / "steps/plan/index.html"
ACCOUNT_PAGE = SITE / "steps/account/index.html"
DRAFT_PAGE = SITE / "steps/draft/index.html"
CHECK_PAGE = SITE / "steps/check/index.html"
REVIEW_PAGE = SITE / "steps/review/index.html"
DECLINE_PAGE = SITE / "steps/decline/index.html"
HANDOFF_PAGE = SITE / "steps/handoff/index.html"
# The limits each page must state, by the name it marks them with. A page that
# drops one of these marks fails, so a number can't lose its check.
STATED_LIMITS = {
    PLAN_PAGE: {"look-ups"},
    ACCOUNT_PAGE: {"look-ups"},
    DRAFT_PAGE: {"chunks", "reply-tokens", "seconds", "repairs"},
    CHECK_PAGE: {"reply-tokens", "larger-reply-tokens", "look-ups", "repairs", "seconds"},
    REVIEW_PAGE: {"review-tokens", "reason-characters", "revisions"},
    DECLINE_PAGE: {"repairs", "seconds"},
    HANDOFF_PAGE: {"look-ups"},
}
# The ticket template that the code reads, and its copy in the site's data, which the Account
# records page shows.
TICKET_TEMPLATE = tools.DEFAULT_FIXTURES_DIR / "ticket-create.json"
SITE_FIXTURES = SITE / "data/fixtures.json"
# A count that a page writes as a word.
NUMBER_WORDS = {"one": 1}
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


@pytest.mark.parametrize("page", sorted((SITE / "steps").rglob("*.html")), ids=lambda page: page.parent.name)
def test_read_pages_example_sentences_are_read_by_the_code_as_the_page_says(page: Path) -> None:
    """Check every step page's marked sentences against the first step's code.

    Read must mark both verdicts. Hand off must mark a question that continues.
    """
    wordings = _marks(page).wordings
    verdicts = {verdict for verdict, _ in wordings}
    if page == READ_PAGE:
        assert verdicts == {"change", "question"}, "Read must mark examples of both kinds with data-wording"
    elif page == HANDOFF_PAGE:
        assert "question" in verdicts, "Hand off must mark an example that continues with data-wording"
    for verdict, sentence in wordings:
        if verdict == "change":
            assert tools.is_state_changing_request(sentence), f"{page}: The code misses this request: {sentence}"
        else:
            assert verdict == "question", f"{page}: Unknown data-wording value {verdict!r}"
            assert not answer.terminates_at_gate(sentence), f"{page}: The first step stops this question: {sentence}"


def test_read_pages_word_lists_are_the_codes() -> None:
    """Match Read's lists to the request, tool and account pointer rules in the code.

    Compare pointer words without regard to case, so the page can write I.
    """
    lists = {name: set(words) for name, words in _marks(READ_PAGE).lists.items()}
    request_then_change, change_then_thing = (_alternatives(pattern) for pattern in tools.STATE_CHANGING_PATTERNS[:2])
    assert [lists["request"], lists["change"]] == request_then_change
    assert lists["change"] == change_then_thing[0]
    assert lists["thing"] == change_then_thing[2]
    assert lists["ask"] == _alternatives(tools.TOOL_SOLICITATION_PATTERN)[0]
    assert lists["needs-pointer"] == set(tools.ACCOUNT_POINTER_OPENERS)
    pointer_words, = _alternatives(tools.ACCOUNT_POINTER_PATTERN)
    assert {word.casefold() for word in lists["pointer"]} == {word.casefold() for word in pointer_words}


def test_account_pointer_openers_match_the_first_state_change_pattern() -> None:
    """Require a pointer for each opener in the first pattern except please."""

    openers, _ = _alternatives(tools.STATE_CHANGING_PATTERNS[0])
    assert set(tools.ACCOUNT_POINTER_OPENERS) == openers - {"please"}


def test_read_pages_encoded_example_decodes_to_a_request_for_a_change() -> None:
    """The page's example of encoded text is one the code hands off."""
    encoded = _marks(READ_PAGE).encoded
    assert encoded, "site/steps/read/index.html must mark its example of encoded text with data-encoded"
    for text in encoded:
        assert tools.decoded_state_change_request(text), f"The code finds no request for a change in: {text}"


def test_plan_pages_look_up_words_and_limit_are_the_codes() -> None:
    """The words that make a question need a look-up are the code's, for an invoice id and for a
    customer id. The page draws one slot for each look-up allowed by default."""
    marks = _marks(PLAN_PAGE)
    assert set(marks.lists["invoice_id"]) == tools.INVOICE_TERMS
    assert set(marks.lists["customer_id"]) == tools.ACCOUNT_TERMS
    assert marks.slots == config.DEFAULT_MAX_LOOK_UPS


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


class _Limits(HTMLParser):
    """Collect the numbers a deep dive states from DeployDesk's code, and the reply's fields.

    - `limits`: each number marked `data-limit`, as (the mark's name, the number's text);
    - `fields`: the name on each element marked `data-reply-field`, in page order;
    - `other_text`: the page's words outside every element marked `data-limit`.
    """

    def __init__(self) -> None:
        super().__init__()
        self.limits: list[tuple[str, str]] = []
        self.fields: list[str] = []
        self.other_text: list[str] = []
        # The open elements, each as (tag, the name of the limit it marks, the pieces of its text).
        self._open: list[tuple[str, str, list[str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note a field of the reply, and start collecting the text of a marked number."""
        if tag in VOID_TAGS:
            return
        fields = dict(attrs)
        if "data-reply-field" in fields:
            self.fields.append(fields["data-reply-field"] or "")
        self._open.append((tag, fields.get("data-limit") or "", []))

    def handle_data(self, data: str) -> None:
        """Add text to the marked number it sits in, or to the page's other words."""
        marked = [pieces for _, name, pieces in self._open if name]
        if marked:
            marked[-1].append(data)
        else:
            self.other_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Keep the number that a closing element marked."""
        while self._open:
            opened, name, pieces = self._open.pop()
            if name:
                self.limits.append((name, "".join(pieces).strip()))
            if opened == tag:
                break


def _limits(page: Path) -> _Limits:
    reader = _Limits()
    reader.feed(page.read_text(encoding="utf-8"))
    reader.close()
    return reader


def _number(text: str) -> float:
    """Return the number that a page writes as digits, with or without commas, or as a word."""
    return NUMBER_WORDS[text] if text in NUMBER_WORDS else float(text.replace(",", ""))


def _code_limits() -> dict[str, float]:
    """Return the code defaults for the limits that the deep dives mark."""
    defaults = {name: parameter.default for name, parameter in inspect.signature(answer.answer_with_trace).parameters.items()}
    assert defaults["k"] == config.DEFAULT_RETRIEVE_K, "answer_with_trace and config.py must hand over the same number of chunks"
    return {
        "chunks": config.DEFAULT_RETRIEVE_K,
        "reply-tokens": config.DEFAULT_LLM_MAX_OUTPUT_TOKENS,
        "larger-reply-tokens": config.DEFAULT_LLM_TRUNCATION_MAX_OUTPUT_TOKENS,
        "seconds": config.configured_request_deadline_seconds(),
        "look-ups": config.DEFAULT_MAX_LOOK_UPS,
        "repairs": config.DEFAULT_MAX_REPAIRS,
        "revisions": config.DEFAULT_MAX_REVISIONS,
        "review-tokens": config.DEFAULT_REVIEWER_MAX_OUTPUT_TOKENS,
        "reason-characters": config.DEFAULT_REVIEWER_MAX_CRITIQUE_CHARS,
    }


def test_limits_reader_collects_marked_numbers_fields_and_the_other_words() -> None:
    """The reader keeps each marked number under its name, each field in order, and the words
    outside the marks."""
    html = ('<p>At most <span data-limit="reply-tokens"> 700\n</span> tokens, <br>then <b data-limit="larger-reply-tokens">1,400</b>.</p>'
            '<ol><li data-reply-field="text">The text</li><li data-reply-field="citations">The citations</li></ol>')
    reader = _Limits()
    reader.feed(html)
    reader.close()
    assert reader.limits == [("reply-tokens", "700"), ("larger-reply-tokens", "1,400")]
    assert reader.fields == ["text", "citations"]
    assert "".join(reader.other_text) == "At most  tokens, then .The textThe citations"
    assert [_number(text) for text in ("700", "1,400", "one")] == [700, 1400, 1]


@pytest.mark.parametrize("page", sorted(STATED_LIMITS), ids=lambda page: page.parent.name)
def test_deep_dives_state_the_codes_limits(page: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each number a page marks is the one that the code sets by default: the chunks handed
    over, the tokens of a reply and of a larger reply, the seconds for a question, the look-ups,
    the repairs for each draft, the revisions, and the tokens and characters that answer review
    keeps. A page marks exactly the limits listed for it, and writes none of the larger numbers
    without a mark."""
    # why: a developer's own setting must not change what the code's default is here.
    monkeypatch.delenv("REQUEST_DEADLINE_SECONDS", raising=False)
    code = _code_limits()
    reader = _limits(page)
    for name, text in reader.limits:
        assert name in code, f"{page}: no limit in the code is named {name!r} here"
        assert _number(text) == code[name], f"{page}: the page states {text} for {name}, and the code sets {code[name]:g}"
    assert {name for name, _ in reader.limits} == STATED_LIMITS[page]
    words = " ".join(reader.other_text)
    for name in ("reply-tokens", "larger-reply-tokens", "seconds", "review-tokens", "reason-characters"):
        number = f"{code[name]:,.0f}"
        assert not re.search(rf"(?<![\d,.]){number}(?![\d,])", words), (
            f"{page}: the page states {number} outside a data-limit mark, so no test holds it to the code")


def test_draft_page_names_the_three_fields_that_the_code_asks_for() -> None:
    """The reply's fields on "Write a draft" are those the code asks the answer model for, in
    the code's order. The id of a ticket request isn't one: the code drops it from a reply."""
    asked = [name for name in schema.Answer.model_fields if f'"{name}"' in answer.ANSWER_JSON_SHAPE]
    assert asked == [name for name in schema.Answer.model_fields if name != "proposal_id"]
    assert _limits(DRAFT_PAGE).fields == asked
    assert len(asked) == 3


class _TicketMarks(HTMLParser):
    """Collect what "Hand off" marks about a ticket request.

    `changes` holds each change marked `data-allowed-change`, as (its name in the code, its
    words), in page order.
    """

    def __init__(self) -> None:
        super().__init__()
        self.changes: list[tuple[str, str]] = []
        # The open elements, each as (tag, whether it marks a change, the pieces of its text).
        self._open: list[tuple[str, bool, list[str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Start collecting the words of a change, after its name in the code."""
        if tag in VOID_TAGS:
            return
        fields = dict(attrs)
        marks_change = "data-allowed-change" in fields
        self._open.append((tag, marks_change, [fields.get("data-allowed-change") or ""] if marks_change else []))

    def handle_data(self, data: str) -> None:
        """Add text to every open element that marks a change."""
        for _, marks_change, pieces in self._open:
            if marks_change:
                pieces.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Keep the words that a closing element collected."""
        while self._open:
            opened, marks_change, pieces = self._open.pop()
            if marks_change:
                self.changes.append((pieces[0], " ".join("".join(pieces[1:]).split())))
            if opened == tag:
                break


def _ticket_marks(html: str) -> _TicketMarks:
    reader = _TicketMarks()
    reader.feed(html)
    reader.close()
    return reader


def test_ticket_marks_reader_collects_each_change_with_its_words() -> None:
    """The reader keeps each change with its words, joined across child elements and line breaks."""
    html = ('<p>What it asks for: <b data-allowed-change="ticket_create">Create a\n <i>ticket</i></b><br></p>'
            '<p>Another line.</p><span data-allowed-change="note_add">Add a note</span>')
    assert _ticket_marks(html).changes == [("ticket_create", "Create a ticket"), ("note_add", "Add a note")]


def test_handoff_page_names_each_change_that_the_code_allows_a_ticket_request_to_ask_for() -> None:
    """The changes the page marks are the code's allowed changes, each once and in words. The
    code allows one, and refuses to save a ticket request for any other."""
    changes = _ticket_marks(HANDOFF_PAGE.read_text(encoding="utf-8")).changes
    assert sorted(name for name, _ in changes) == sorted(tools.WRITE_TOOL_ALLOWLIST)
    assert len(tools.WRITE_TOOL_ALLOWLIST) == 1, "The page says that a ticket request can ask for one change"
    for name, words in changes:
        assert words and "_" not in words, f"The page needs its own words for the change {name!r}"
    with pytest.raises(tools.ToolNotAllowedError):
        tools.assert_write_tool("refund_create")


def test_sites_ticket_template_is_the_one_that_the_code_builds_a_ticket_from() -> None:
    """The site's copy of the ticket template, which the Account records page shows, is the
    template that the code reads. The code builds a ticket from it, as "Hand off" says: the
    ticket holds each field of the template, unchanged."""
    template = json.loads(TICKET_TEMPLATE.read_text(encoding="utf-8"))
    assert json.loads(SITE_FIXTURES.read_text(encoding="utf-8"))[TICKET_TEMPLATE.name] == template
    ticket = tools.ticket_create("Void the invoice.")
    assert {key: ticket[key] for key in template} == template
