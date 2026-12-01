"""Check the demo site's deep-dive web pages as files, without a browser.

A deep dive explains one step of DeployDesk's loop, mostly with pictures, for a reader who
doesn't write code. Each page sits in `dev/demo-design/deep-dive/<step>/`, with its
stylesheet, its script and its data. These tests hold every page there to what the brief asks:
- the template's parts, each named by its role and in the deep-dive wireframe's order, each
  with a heading; a page may leave out only the part that the wireframe marks optional;
- the chosen look's tokens, and the layout patterns the wireframes share;
- a text alternative for every picture;
- in a step that has a letter, such as "Step C", that letter on every picture's tag;
- step letters that run A, B, C with none skipped, and the same letters in the route's links,
  in the board's view names and wherever else the page names a step;
- every step block on show in the page's markup, so a reader who only scrolls meets them all;
- words short enough for the bar that stays on screen under the board;
- no layout chosen by the screen's width, no colour written outside the tokens, and no file
  from another site without an exact version and an integrity hash;
- for a colour that a page's stylesheet sets for itself, text that can be read on it, and a
  difference that colour-blind readers can see.

A deep dive in `site/steps/` explains its step on one recording, and its sentences state
numbers from that recording. Such a page names the recording, and the time of the recording
that its sentences were checked against. A test fails when the recording in
`site/data/recordings/` was made at another time.

The site's deep dives are the pages under `site/steps/` and the prompt loop's page,
`site/prompt-loop/index.html`. The template's parts and the check of a named recording read
them all. `tests/test_demo_prompt_loop.py` holds the prompt loop's page to the history file.

No page or script in `site/`, apart from its data files, says "a person", or explains a token
as a "piece of a word".

`tests/test_demo_design.py::test_deep_dive_names_no_code` checks the pages' words.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from math import dist
from pathlib import Path
from urllib.parse import urljoin

import pytest

from tests.test_demo_design import (
    CONTRAST_OFFSET,
    CVD_MATRICES,
    LUMINANCE_WEIGHTS,
    MIN_STEP_DISTANCE,
    SITE,
    SITE_TOKENS,
    _linear_colour,
    _multiply,
    _oklab,
    _site_deep_dives,
    _token_modes,
    _width_media_problems,
)
from tests.test_demo_prototypes import _color_problems, _external_problems

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "dev/demo-design"
DEEP_DIVES = DESIGN / "deep-dive"
# The template: the deep-dive wireframe lists its parts by role, in order, and marks the
# part a page may leave out. The prompt loop's wireframe follows the same template.
WIREFRAME = DESIGN / "wireframes/deep-dive.html"
PROMPT_LOOP_WIREFRAME = DESIGN / "wireframes/prompt-loop.html"
# why: the brief's "The chosen look" names the transit-map look, kept in this folder. Change
# this when the person chooses another look.
LOOK_TOKENS = DESIGN / "prototypes/flat-transit/tokens.css"
SHARED_TOKENS = DESIGN / "tokens.css"
LAYOUT_PATTERNS = DESIGN / "wireframes/wireframes.css"
SITE_STYLES = ("/css/tokens.css", "/css/base.css", "/css/layout.css")
RECORDINGS = SITE / "data/recordings"
# What to do when a deep dive's recording was made at another time than its sentences were
# checked against.
RECHECK = ("Check every sentence that states a number against the new recording, "
           "then set data-words-for to its run_at.")
VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())
# The phrases that no page or script of the site may hold, each with what to write instead.
# why: the proofread of 2026-11-28 ruled both out for the whole site. A reader can't tell who
# "a person" is. And a page gives the reason for a limit in tokens, never what a token is.
BARRED_PHRASES = {
    "a person": "name who it is, such as a billing specialist, or use the passive",
    "piece of a word": "a page never explains what a token is",
}
# The most characters one view's name and words may have, together, in the bar under the board.
# why: measured in a browser at 320 × 640 pixels. Five lines of words make the bar 153 pixels
# tall, under a quarter of that screen. A sixth line makes it 170, which is over. 170
# characters stayed within five lines, even with long words and the longest view name; 175 did
# not. Measure again when the bar's type, padding or buttons change.
VIEW_WORDS_LIMIT = 170
# A step's name wherever a page writes it: "Step" and one capital letter.
STEP_NAME = re.compile(r"\bStep [A-Z]\b")
# The two kinds of line a page's stylesheet writes, in a comment, for a colour it sets itself.
PAIR = re.compile(r"pair: (--[\w-]+) on (--[\w-]+), (\d+(?:\.\d+)?)")
APART = re.compile(r"apart: (--[\w-]+) from (--[\w-]+)")


class _Page(HTMLParser):
    """Collect a page's stylesheets, and its pictures without a text alternative."""

    def __init__(self) -> None:
        super().__init__()
        self.stylesheets: list[str] = []
        self.problems: list[str] = []
        # One entry for each open figure: whether a caption has been met inside it.
        self._figures: list[bool] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Check a picture's text alternative, and note stylesheets and figures."""
        fields = {name: (value or "").strip() for name, value in attrs}
        line = self.getpos()[0]
        if tag == "link" and "stylesheet" in fields.get("rel", "").split():
            self.stylesheets.append(fields.get("href", ""))
        if tag == "figure":
            self._figures.append(False)
        if tag == "figcaption" and self._figures:
            self._figures[-1] = True
        named = fields.get("aria-label") or fields.get("aria-labelledby")
        if tag == "svg" and fields.get("aria-hidden") != "true" and not (
                fields.get("role") == "img" and named):
            self.problems.append(f"line {line}: an svg needs role=img and a label, or aria-hidden")
        if tag == "img" and "alt" not in fields:
            self.problems.append(f"line {line}: an img needs an alt")
        if tag != "svg" and fields.get("role") == "img" and not named:
            self.problems.append(f"line {line}: a role=img element needs a label")

    def handle_endtag(self, tag: str) -> None:
        """Report a figure that held no caption."""
        if tag == "figure" and self._figures and not self._figures.pop():
            self.problems.append(f"line {self.getpos()[0]}: a figure needs a figcaption")


def _read(html: str) -> _Page:
    page = _Page()
    page.feed(html)
    page.close()
    return page


class _SiteMarkup(HTMLParser):
    """Record the shared page frame, stylesheet links in the head and markup the site forbids."""

    def __init__(self) -> None:
        super().__init__()
        self.regions: list[str] = []
        self.frame: list[object] = []
        self.stylesheets: list[str] = []
        self.problems: list[str] = []
        self._open: list[str] = []
        self._menus = 0
        self._current = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Read frame elements and report inline script, style, code or event attributes."""
        fields = dict(attrs)
        if tag == "link" and self._open == ["html", "head"]:
            if "stylesheet" in (fields.get("rel") or "").lower().split():
                self.stylesheets.append(fields.get("href") or "")
        line = self.getpos()[0]
        if tag == "script" and not (fields.get("src") or "").strip():
            self.problems.append(f"line {line}: inline script")
        if tag in {"style", "code"}:
            self.problems.append(f"line {line}: {tag} element")
        self.problems.extend(f"line {line}: {name} attribute" for name in fields
                             if name == "style" or name.startswith("on"))
        in_body = self._open == ["html", "body"]
        if in_body and tag in {"header", "main", "footer"}:
            self.regions.append(tag)
        if tag == "nav" and self._open == ["html", "body", "header"]:
            self._menus += 1
        if tag == "a" and self._open == ["html", "body", "header", "nav"] and "aria-current" in fields:
            self._current += 1
            if fields.pop("aria-current") != "page":
                self.problems.append(f"line {line}: the current menu link needs aria-current=page")
        if (in_body and tag in {"header", "main", "footer"}) or self._in_shared_content():
            self.frame.append((tag, sorted(fields.items())))
        if tag not in VOID_TAGS:
            self._open.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Read a self-closing tag without leaving it on the stack."""
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        """Keep closing tags in the header and footer so their nesting must match."""
        if tag in self._open:
            if self._in_shared_content():
                self.frame.append(f"</{tag}>")
            while self._open.pop() != tag:
                pass

    def handle_data(self, data: str) -> None:
        """Read header and footer words, and report words inside a script element."""
        if words := " ".join(data.split()):
            if self._in_shared_content():
                self.frame.append(words)
            if self._open and self._open[-1] == "script":
                self.problems.append(f"line {self.getpos()[0]}: inline script text")

    def close(self) -> None:
        """Finish reading and require the shared regions and one menu."""
        super().close()
        if self.regions != ["header", "main", "footer"] or self._menus != 1:
            self.problems.append("the body needs the header with one menu, main and footer, in order")
        if self._current > 1:
            self.problems.append("more than one menu link marks the current page")

    def _in_shared_content(self) -> bool:
        return self._open[:2] == ["html", "body"] and self._open[2:3] in (["header"], ["footer"])


def _site_markup(html: str) -> _SiteMarkup:
    markup = _SiteMarkup()
    markup.feed(html)
    markup.close()
    return markup


def _site_markup_problems(html: str, page: str, home: _SiteMarkup) -> list[str]:
    markup = _site_markup(html)
    problems = markup.problems[:]
    if markup.frame != home.frame:
        problems.append("the page frame differs from the home page's")
    linked = [urljoin(page, href) for href in markup.stylesheets]
    if tuple(href for href in linked if href in SITE_STYLES) != SITE_STYLES:
        problems.append("the head needs tokens.css, base.css and layout.css, in order")
    return problems


class _Parts(HTMLParser):
    """Collect a page's parts, and the part headings that sit in no part.

    A part is an element with a `data-part` attribute, which names the part's role in the
    template, such as "why". Its heading is the `h2` inside it.
    - `parts`: each part in page order, as (line, role, optional, heading). `optional` is whether
      the element has a `data-optional` attribute: the template's wireframe marks that way a
      part that a page may leave out. The heading is "" when the part has no `h2` with words.
    - `loose`: the line of each `h2` that sits in no part.
    """

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[tuple[int, str, bool, str]] = []
        self.loose: list[int] = []
        # Each part as it is read: (line, role, optional, the pieces of its heading's text).
        self._found: list[tuple[int, str, bool, list[str]]] = []
        # The open elements, as (tag, its place in `_found` when it is a part), so a closing tag
        # finds what it closes.
        self._open: list[tuple[str, int | None]] = []
        # The place in `_found` of the part whose heading is being read.
        self._heading_of: int | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note a part when it opens, and an `h2` with the part it sits in, if any."""
        fields = dict(attrs)
        line, place = self.getpos()[0], None
        if "data-part" in fields:
            place = len(self._found)
            self._found.append((line, (fields["data-part"] or "").strip(), "data-optional" in fields, []))
        self._open.append((tag, place))
        if tag == "h2":
            around = [part for _, part in self._open if part is not None]
            self._heading_of = around[-1] if around else None
            if not around:
                self.loose.append(line)

    def handle_data(self, data: str) -> None:
        """Collect the text of the heading being read."""
        if self._heading_of is not None:
            self._found[self._heading_of][3].append(data)

    def handle_endtag(self, tag: str) -> None:
        """Stop reading a heading at its end, and leave the element that closes."""
        if tag == "h2":
            self._heading_of = None
        # why: an element such as `br` never closes. It stays open here until the element
        # around it closes, which is why the loop drops what it passes over.
        if any(opened == tag for opened, _ in self._open):
            while self._open.pop()[0] != tag:
                pass

    def close(self) -> None:
        """Finish reading, and join each heading's words with single spaces."""
        super().close()
        self.parts = [(line, role, optional, " ".join("".join(pieces).split()))
                      for line, role, optional, pieces in self._found]


def _read_parts(html: str) -> _Parts:
    reader = _Parts()
    reader.feed(html)
    reader.close()
    return reader


def _template(html: str) -> list[tuple[str, bool]]:
    """Return a template's roles in page order, each with whether a page may leave its part out."""
    return [(role, optional) for _, role, optional, _ in _read_parts(html).parts]


def _part_problems(html: str, template: list[tuple[str, bool]]) -> list[str]:
    """Check a page's parts against the template's, by role.

    `template` holds the template's roles in order, each with whether a page may leave its part
    out. Returns one message for each fault:
    - an `h2` in no part: the part it heads names no role;
    - a part whose role the template doesn't have, or that an earlier part has too;
    - a part that comes after a part the template puts it before;
    - a part with no heading;
    - a role that no part has, unless a page may leave its part out.
    """
    reader = _read_parts(html)
    order = [role for role, _ in template]
    problems = [f"line {line}: this part heading sits in no part, so its part names no role"
                for line in reader.loose]
    met: list[str] = []
    for line, role, _, heading in reader.parts:
        if role not in order:
            problems.append(f'line {line}: the template has no part "{role}"')
        elif role in met:
            problems.append(f'line {line}: a part before this one has the role "{role}" too')
        else:
            later = [other for other in met if order.index(other) > order.index(role)]
            if later:
                problems.append(f'line {line}: the part "{role}" comes after "{later[-1]}", '
                                "and the template puts it before")
            met.append(role)
        if not heading:
            problems.append(f'line {line}: the part "{role}" has no heading')
    problems += [f'no part has the role "{role}"' for role, optional in template
                 if not optional and role not in met]
    return problems


def _hides(fields: dict[str, str | None]) -> bool:
    """Return whether an element's own attributes keep it off the page."""
    style = "".join((fields.get("style") or "").lower().split())
    return "hidden" in fields or "display:none" in style or "visibility:hidden" in style


class _StepTags(HTMLParser):
    """Check a page's steps: that each one shows, and the tags of the pictures inside it.

    A step is an element with the class `step`. Its letter is the text of the element with
    the class `letter` in it, such as "Step C". A picture is a `figure`, and its tag is a
    `p` with the class `tag`. A step with no letter keeps whatever tags it has.
    """

    def __init__(self) -> None:
        super().__init__()
        self.problems: list[str] = []
        # One message for each step that the markup hides, itself or through an element around it.
        self.hidden: list[str] = []
        # Every step in page order, as (line, id, letter); the letter is "" for a step without one.
        self.steps: list[tuple[int, str, str]] = []
        self._step_at = (0, "")
        # The open elements, as (tag, class names, hidden), so a closing tag finds what it closes.
        self._open: list[tuple[str, set[str], bool]] = []
        self._letter = ""
        # The tags met in the open step, as (line, words), and its figures without one.
        self._tags: list[tuple[int, str]] = []
        self._untagged: list[int] = []
        self._figures: list[tuple[int, bool]] = []
        self._reading = ""

    def _in_step(self) -> bool:
        """Return whether a step is among the open elements."""
        return any("step" in classes for _, classes, _ in self._open)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note a step, a figure, a letter or a tag when it opens, and a step that is hidden."""
        fields = dict(attrs)
        classes = set((fields.get("class") or "").split())
        self._open.append((tag, classes, _hides(fields)))
        if "step" in classes:
            self._step_at = (self.getpos()[0], fields.get("id") or "")
            if any(hidden for _, _, hidden in self._open):
                self.hidden.append(f"line {self.getpos()[0]}: a step block must show, and this one is hidden")
        if not self._in_step():
            return
        if tag == "figure":
            self._figures.append((self.getpos()[0], False))
        if "letter" in classes and not self._letter:
            self._reading = "letter"
        if tag == "p" and "tag" in classes:
            self._reading = "tag"
            self._tags.append((self.getpos()[0], ""))
            if self._figures:
                self._figures[-1] = (self._figures[-1][0], True)

    def handle_data(self, data: str) -> None:
        """Collect the words of the letter or the tag being read."""
        if self._reading == "letter":
            self._letter += data
        elif self._reading == "tag":
            self._tags[-1] = (self._tags[-1][0], self._tags[-1][1] + data)

    def handle_endtag(self, tag: str) -> None:
        """Stop reading words, and check a step's pictures when the step closes."""
        self._reading = ""
        # why: an element such as `br` never closes. It stays open here until the element
        # around it closes, which is why the loop below drops what it passes over.
        if not any(opened == tag for opened, _, _ in self._open):
            return
        while self._open:
            closed, classes, _ = self._open.pop()
            if closed != tag:
                continue
            if tag == "figure" and self._figures:
                line, tagged = self._figures.pop()
                if not tagged:
                    self._untagged.append(line)
            if "step" in classes:
                self._close_step()
            break

    def _close_step(self) -> None:
        """Report the closed step's pictures without its letter, and forget the step."""
        letter = " ".join(self._letter.split())
        self.steps.append((*self._step_at, letter))
        if letter:
            self.problems += [f"line {line}: a picture in {letter} needs a tag"
                              for line in self._untagged]
            self.problems += [f"line {line}: a tag in {letter} must start with \"{letter} ·\""
                              for line, words in self._tags
                              if not " ".join(words.split()).startswith(f"{letter} ·")]
        self._letter, self._tags, self._untagged = "", [], []


def _read_steps(html: str) -> _StepTags:
    reader = _StepTags()
    reader.feed(html)
    reader.close()
    return reader


def _step_tag_problems(html: str) -> list[str]:
    """Return one message for each picture in a lettered step whose tag lacks that letter."""
    return _read_steps(html).problems


def _hidden_step_problems(html: str) -> list[str]:
    """Return one message for each step block that the page's markup hides.

    A step is hidden by its own `hidden` attribute or inline style, or by those of an element
    around it. A stylesheet or a script could still hide a step: this reads the markup only.
    """
    return _read_steps(html).hidden


class _StepMentions(HTMLParser):
    """Collect where a page names its steps outside the step blocks' own titles.

    - `stops`: each link of the route, as (line, the id it points to, its letter). A link of
      the route is an `a` that points into the page and holds an element with the class `letter`.
    - `views`: each view name of the board, as (line, words): an element with the class `view-name`.
    - `mentions`: every step name in the page's words, labels and comments, as (line, name).
    """

    def __init__(self) -> None:
        super().__init__()
        self.stops: list[tuple[int, str, str]] = []
        self.views: list[tuple[int, str]] = []
        self.mentions: list[tuple[int, str]] = []
        self._link = ""
        self._reading = ""

    def _note(self, words: str) -> None:
        self.mentions += [(self.getpos()[0], name) for name in STEP_NAME.findall(words)]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note a link, a letter inside one, a view name, and the step names in labels."""
        fields = dict(attrs)
        classes = (fields.get("class") or "").split()
        if tag == "a":
            self._link = fields.get("href") or ""
        if "letter" in classes and self._link.startswith("#"):
            self._reading = "stop"
            self.stops.append((self.getpos()[0], self._link[1:], ""))
        elif "view-name" in classes:
            self._reading = "view"
            self.views.append((self.getpos()[0], ""))
        for label in ("aria-label", "alt", "title"):
            self._note(fields.get(label) or "")

    def handle_endtag(self, tag: str) -> None:
        """Stop reading a letter or a view name, and leave a link."""
        self._reading = ""
        if tag == "a":
            self._link = ""

    def handle_data(self, data: str) -> None:
        """Collect the words being read, and the step names in any words."""
        if self._reading == "stop":
            self.stops[-1] = (*self.stops[-1][:2], self.stops[-1][2] + data)
        elif self._reading == "view":
            self.views[-1] = (self.views[-1][0], self.views[-1][1] + data)
        self._note(data)

    def handle_comment(self, data: str) -> None:
        """Collect the step names in a comment, so a comment can't keep an old letter."""
        self._note(data)


def _step_letter_problems(html: str) -> list[str]:
    """Check that a page letters its steps A, B, C with none skipped, and the same everywhere.

    Returns one message for each fault:
    - a step block whose letter isn't the one after the block before it, starting at "Step A";
    - a link of the route whose letter differs from the step it points to, or a route whose
      links aren't the lettered steps in order;
    - a view name of the board that goes back to an earlier step, or a step that no view names;
    - a step name anywhere in the page's words, labels or comments that no step block has.
    A step block with no letter is left out. A page with no route or no views skips that part.
    """
    steps = [(line, step, letter) for line, step, letter in _read_steps(html).steps if letter]
    named = _StepMentions()
    named.feed(html)
    named.close()
    problems, wanted = [], "Step A"
    for line, _, letter in steps:
        if letter != wanted:
            problems.append(f'line {line}: this step is lettered "{letter}", and "{wanted}" comes next')
        # why: the count goes on from the letter the page has, so one skipped letter is one message.
        wanted = f"Step {chr(ord(letter[-1]) + 1)}" if STEP_NAME.fullmatch(letter) else wanted
    letters = [letter for _, _, letter in steps]
    by_id = {step: letter for _, step, letter in steps}
    for line, target, letter in named.stops:
        letter = " ".join(letter.split())
        if by_id.get(target) != letter:
            problems.append(f'line {line}: the route\'s link to "#{target}" is lettered "{letter}", '
                            f'and that step is {by_id.get(target, "no lettered step")}')
    if named.stops and [target for _, target, _ in named.stops] != [step for _, step, _ in steps]:
        problems.append("the route's links aren't the lettered steps, in order")
    views = [(line, name) for line, words in named.views
             if STEP_NAME.fullmatch(name := " ".join(words.split()))]
    for (_, before), (line, name) in zip(views, views[1:], strict=False):
        if name in letters and before in letters and letters.index(name) < letters.index(before):
            problems.append(f'line {line}: a view names "{name}" after "{before}"')
    if named.views:
        problems += [f'no view of the board names "{letter}"' for letter in letters
                     if letter not in {name for _, name in views}]
    if steps:
        problems += [f'line {line}: "{name}" is named, and no step block has that letter'
                     for line, name in named.mentions if name not in letters]
    return problems


class _ViewWords(HTMLParser):
    """Collect the words of each view of a page's board: each `li` in the element with the class `views`."""

    def __init__(self) -> None:
        super().__init__()
        self.views: list[tuple[int, str]] = []
        self._list = ""
        self._reading = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note the list of views when it opens, and each item in it."""
        if "views" in (dict(attrs).get("class") or "").split():
            self._list = tag
        elif tag == "li" and self._list:
            self._reading = True
            self.views.append((self.getpos()[0], ""))

    def handle_endtag(self, tag: str) -> None:
        """Stop reading at the end of an item, or of the list."""
        if tag == "li":
            self._reading = False
        if tag == self._list:
            self._list = ""

    def handle_data(self, data: str) -> None:
        """Collect the words of the item being read."""
        if self._reading:
            self.views[-1] = (self.views[-1][0], self.views[-1][1] + data)


def _view_words_problems(html: str) -> list[str]:
    """Return one message for each view whose name and words are too long for the board's bar."""
    reader = _ViewWords()
    reader.feed(html)
    reader.close()
    lengths = [(line, len(" ".join(words.split()))) for line, words in reader.views]
    return [f"line {line}: a view's name and words: {length} characters, over the {VIEW_WORDS_LIMIT} that fit the bar"
            for line, length in lengths if length > VIEW_WORDS_LIMIT]


def _contrast(first: str, second: str, tokens: dict[str, str]) -> float:
    """Return the WCAG contrast ratio of two colour tokens."""
    lighter, darker = sorted(
        (sum(channel * weight for channel, weight in zip(
            _linear_colour(name, tokens), LUMINANCE_WEIGHTS, strict=True))
         for name in (first, second)), reverse=True)
    return (lighter + CONTRAST_OFFSET) / (darker + CONTRAST_OFFSET)


def _page_colour_problems(file: str, css: str) -> list[str]:
    """Check the colours that a page's stylesheet sets for itself, in light and dark mode.

    The stylesheet names its checks in a comment, one to a line:
    - `pair: --text-token on --fill-token, 4.5` asks for that WCAG contrast ratio;
    - `apart: --one from --other` asks that readers with each kind of colour blindness can
      tell the two apart, by the distance the look's own step colours must keep.

    A token's value is read from the page's stylesheet first, then the chosen look, then the
    shared tokens. Returns one message for each check that fails, and one for each token the
    stylesheet sets without a line that checks it. A stylesheet that sets no token passes.
    """
    plain = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    if ":root" not in plain:
        return []
    own = _token_modes(css)
    shared, look = (_token_modes(tokens.read_text()) for tokens in (SHARED_TOKENS, LOOK_TOKENS))
    modes = {mode: shared[mode] | look[mode] | own[mode] for mode in own}
    comments = "\n".join(re.findall(r"/\*(.*?)\*/", css, flags=re.DOTALL))
    lines = [line.strip().removeprefix("*").strip() for line in comments.splitlines()]
    problems, checked = [], set()
    for line in lines:
        if pair := PAIR.fullmatch(line):
            text, fill, minimum = pair[1], pair[2], float(pair[3])
            checked |= {text, fill}
            for mode, tokens in modes.items():
                ratio = _contrast(text, fill, tokens)
                if ratio < minimum:
                    problems.append(f"{file}: {mode}: {text} on {fill}: {ratio:.2f}:1 < {minimum:g}:1")
        elif apart := APART.fullmatch(line):
            checked |= {apart[1], apart[2]}
            for mode, tokens in modes.items():
                for vision, matrix in ({"normal": None} | CVD_MATRICES).items():
                    seen = []
                    for name in (apart[1], apart[2]):
                        colour = _linear_colour(name, tokens)
                        if matrix is not None:
                            # why: a simulated colour can fall outside what a screen can
                            # show, so each channel is clamped, as for the step colours.
                            colour = tuple(max(0.0, min(1.0, channel))
                                           for channel in _multiply(matrix, colour))
                        seen.append(_oklab(colour))
                    distance = dist(*seen)
                    if distance < MIN_STEP_DISTANCE:
                        problems.append(f"{file}: {mode}, {vision}: {apart[1]} and {apart[2]}: "
                                        f"distance {distance:.3f} < {MIN_STEP_DISTANCE}")
    problems += [f"{file}: {name}: no pair or apart line checks this colour"
                 for name in sorted(set(own["light"]) - checked)]
    return problems


class _RecordingMarks(HTMLParser):
    """Collect each element that names a recording, with the time its page's words are for.

    `marks` holds (line, recording, words_for) for each element with a `data-recording`
    attribute. `recording` is that attribute's value: a question's id. `words_for` is the
    value of the element's `data-words-for` attribute, or "" when it has none.
    """

    def __init__(self) -> None:
        super().__init__()
        self.marks: list[tuple[int, str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note an element that names a recording."""
        fields = dict(attrs)
        if "data-recording" in fields:
            self.marks.append((self.getpos()[0], (fields["data-recording"] or "").strip(),
                               (fields.get("data-words-for") or "").strip()))


def _recording_time_problems(page: str, html: str, recordings: Path) -> list[str]:
    """Check that a page's sentences were checked against the recording it names.

    A deep dive states numbers from one recording in its own sentences, such as a chunk's
    place, and no test reads those sentences. So the element that names the recording, with
    `data-recording`, also says when that recording was made, with `data-words-for`. A person
    sets that time after checking the sentences.

    `recordings` is the folder of recordings, one JSON file for each question's id. Returns
    one message for each element that names a recording when:
    - the folder holds no recording by that id;
    - the element has no `data-words-for`, or its time differs from `header.run_at` in the
      recording. The message gives both times and says what to do.
    A page that names no recording passes.
    """
    reader = _RecordingMarks()
    reader.feed(html)
    reader.close()
    problems = []
    for line, recording, words_for in reader.marks:
        file = recordings / f"{recording}.json"
        if not file.is_file():
            problems.append(f"{page}: line {line}: no recording is named {recording!r}")
            continue
        run_at = json.loads(file.read_text())["header"]["run_at"]
        if words_for != run_at:
            problems.append(f"{page}: line {line}: data-words-for is {words_for or 'missing'}, and the "
                            f"recording {recording} was made at {run_at}. {RECHECK}")
    return problems


def _barred_phrase_problems(file: str, text: str) -> list[str]:
    """Return one message for each barred phrase in a file's text, with its line.

    The whole file is read as it is written, so comments and text alternatives count. A phrase
    is found as whole words, in any case, with any spaces or line breaks between its words. So
    "A person" at the start of a sentence counts, and "a personal plan" doesn't. A phrase that
    runs over two lines is reported at the line it starts on.
    """
    problems = []
    for phrase, instead in BARRED_PHRASES.items():
        pattern = re.compile(r"\b" + r"\s+".join(re.escape(word) for word in phrase.split()) + r"\b", re.IGNORECASE)
        problems += [f'{file}: line {text.count(chr(10), 0, match.start()) + 1}: "{phrase}": {instead}'
                     for match in pattern.finditer(text)]
    return problems


def _site_pages_and_scripts(site: Path) -> list[Path]:
    """Return every page and script under a site folder, apart from those in its `data/` folder."""
    return sorted(file for file in site.rglob("*")
                  if file.suffix in {".html", ".js", ".mjs"} and site / "data" not in file.parents)


def _site_phrase_problems(site: Path) -> list[str]:
    """Return each barred phrase in a site folder's pages and scripts, with its file and line.

    A file is named by its path from `site`. The files under `site/data/` are left out: they
    hold the words of the policy documents, the account records and the recordings.
    """
    return [problem for file in _site_pages_and_scripts(site)
            for problem in _barred_phrase_problems(file.relative_to(site).as_posix(), file.read_text(encoding="utf-8"))]


def _pages() -> list[Path]:
    """Return every deep-dive web page; the later pages join by sitting in the folder."""
    pages = sorted(DEEP_DIVES.rglob("*.html"))
    assert pages, "No deep-dive web pages found"
    return pages


def _site_pages() -> list[Path]:
    """Return the site's pages, including the home page and any nested pages."""
    return sorted(SITE.rglob("*.html"))


def _files(*suffixes: str) -> list[Path]:
    return sorted(file for file in DEEP_DIVES.rglob("*") if file.suffix in suffixes)


def _site_part_problems(site: Path, template: list[tuple[str, bool]]) -> list[str]:
    """Check the parts of each deep dive in a site folder against the template's, by role.

    The deep dives are the pages that `_site_deep_dives` returns: those under `steps/`, and
    the prompt loop's page. Returns `_part_problems`' messages, each after its page's path
    from `site`.
    """
    return [f"{page.relative_to(site).as_posix()}: {problem}" for page in _site_deep_dives(site)
            for problem in _part_problems(page.read_text(encoding="utf-8"), template)]


def test_every_page_has_the_template_parts_in_order() -> None:
    """Each page's parts have the roles of the deep-dive wireframe's parts, in the same order.

    A page words each heading for its own step, so parts are compared by role, not by heading.
    A page may leave out the part that the wireframe marks optional. Both wireframes are
    checked too: the prompt loop's deep dive follows the same template. So are the site's own
    deep dives, the prompt loop's page among them.
    """
    template = _template(WIREFRAME.read_text())
    assert len(template) == 4 and [optional for _, optional in template].count(True) == 1, (
        "The deep-dive wireframe must name the template's four parts, and mark one optional")
    assert SITE / "prompt-loop/index.html" in _site_deep_dives(SITE), "The prompt loop's page is missing from site/"
    problems = [f"{page}: {problem}" for page in [WIREFRAME, PROMPT_LOOP_WIREFRAME, *_pages()]
                for problem in _part_problems(page.read_text(), template)]
    problems += _site_part_problems(SITE, template)
    assert not problems, "Template parts:\n" + "\n".join(problems)


def test_every_page_links_the_chosen_look_and_the_layout_patterns() -> None:
    """Each page links the chosen look's tokens, and the layout patterns the wireframes share."""
    for page in _pages():
        linked = {(page.parent / href).resolve() for href in _read(page.read_text()).stylesheets}
        assert {LOOK_TOKENS, LAYOUT_PATTERNS} <= linked, f"{page}: a shared stylesheet isn't linked"


def test_every_picture_has_a_text_alternative() -> None:
    """Every svg has role=img and a label, unless it is marked aria-hidden. Every img has alt
    text, every role=img element has a label, and every figure has a caption."""
    problems = [f"{page}: {problem}" for page in [*_pages(), *_site_pages()]
                for problem in _read(page.read_text()).problems]
    assert not problems, "Pictures without a text alternative:\n" + "\n".join(problems)


def test_every_picture_in_a_lettered_step_is_tagged_with_the_letter() -> None:
    """In a step with a letter, each picture has a tag, and the tag starts with that letter."""
    problems = [f"{page}: {problem}" for page in _pages()
                for problem in _step_tag_problems(page.read_text())]
    assert not problems, "Step tags:\n" + "\n".join(problems)


def test_step_letters_run_in_order_and_match_everywhere() -> None:
    """Each page's steps are lettered A, B, C with none skipped; its route, its board's views
    and every other mention use those letters."""
    problems = [f"{page}: {problem}" for page in _pages()
                for problem in _step_letter_problems(page.read_text())]
    assert not problems, "Step letters:\n" + "\n".join(problems)


def test_no_step_block_is_hidden_in_the_markup() -> None:
    """No step block is hidden by a `hidden` attribute or an inline style, on itself or on an
    element around it. A stylesheet or a script could still hide one: this reads the markup only."""
    problems = [f"{page}: {problem}" for page in _pages()
                for problem in _hidden_step_problems(page.read_text())]
    assert not problems, "Hidden step blocks:\n" + "\n".join(problems)


def test_the_boards_view_words_fit_its_bar() -> None:
    """Each view's name and words are short enough for the bar that stays on a phone's screen."""
    problems = [f"{page}: {problem}" for page in _pages()
                for problem in _view_words_problems(page.read_text())]
    assert not problems, "View words:\n" + "\n".join(problems)


def test_a_pages_own_colours_can_be_read_and_told_apart() -> None:
    """Each colour a page's stylesheet sets for itself passes the checks the stylesheet names."""
    problems = [problem for file in _files(".css")
                for problem in _page_colour_problems(str(file), file.read_text())]
    assert not problems, "A page's own colours:\n" + "\n".join(problems)


def test_no_page_chooses_its_layout_by_the_screens_width() -> None:
    """No deep-dive page or stylesheet holds a media query that tests a width."""
    files = [*_files(".html", ".css"), *_site_pages(), *sorted(SITE.rglob("*.css"))]
    problems = [problem for file in files
                for problem in _width_media_problems(str(file), file.read_text())]
    assert not problems, "Width media queries:\n" + "\n".join(problems)


def test_page_colours_come_from_the_tokens() -> None:
    """No deep-dive page or stylesheet writes a colour itself, inline styles included."""
    site_css = [file for file in sorted(SITE.rglob("*.css")) if file != SITE_TOKENS]
    files = [*_files(".html", ".css"), *_site_pages(), *site_css]
    problems = [problem for file in files for problem in _color_problems(file)]
    assert not problems, "Deep-dive colours:\n" + "\n".join(problems)


def test_site_pages_share_the_frame_and_stylesheets() -> None:
    """The home page sets the frame. Each page follows it and leaves scripts and styles in files."""
    home = _site_markup((SITE / "index.html").read_text())
    problems = [f"{page}: {problem}" for page in _site_pages()
                for problem in _site_markup_problems(page.read_text(), "/" + page.relative_to(SITE).as_posix(), home)]
    assert not problems, "\n".join(problems)


def _site_recording_problems(site: Path, recordings: Path) -> list[str]:
    """Check each deep dive in a site folder against the recording it names, if it names one.

    The deep dives are the pages that `_site_deep_dives` returns. Returns
    `_recording_time_problems`' messages for them all.
    """
    return [problem for page in _site_deep_dives(site)
            for problem in _recording_time_problems(page.relative_to(site).as_posix(), page.read_text(encoding="utf-8"), recordings)]


def test_each_site_deep_dive_was_checked_against_the_recording_it_names() -> None:
    """Each deep dive that names a recording says when that recording was made, and the
    recording in the site's data was made then. So a new recording can't leave a page's
    numbers as they were, unchecked. The prompt loop's page is read too, though it names no
    recording today."""
    assert sorted((SITE / "steps").rglob("*.html")), "No deep dive found under site/steps/"
    problems = _site_recording_problems(SITE, RECORDINGS)
    assert not problems, "Deep dives and their recordings:\n" + "\n".join(problems)


PLANTED_RUN_AT = "2026-01-02T03:04:05.000006Z"


def _planted_recording_problems(folder: Path, marks: str) -> list[str]:
    """Check a planted deep dive whose second line carries `marks`, against one planted recording."""
    (folder / "planted_question.json").write_text(json.dumps({"header": {"run_at": PLANTED_RUN_AT}}))
    html = f"<main>\n<div data-source-page {marks}>\n<p>Both share place 31.</p>\n</div>\n</main>"
    return _recording_time_problems("steps/planted/index.html", html, folder)


@pytest.mark.parametrize("marks,times", [
    ('data-recording="planted_question" data-words-for="2025-12-31T23:59:59.000000Z"',
     "data-words-for is 2025-12-31T23:59:59.000000Z"),
    ('data-recording="planted_question"', "data-words-for is missing"),
    ('data-recording="planted_question" data-words-for=""', "data-words-for is missing"),
])
def test_recording_time_check_names_a_planted_page_with_another_time_or_none(
        tmp_path: Path, marks: str, times: str) -> None:
    """A page whose time differs from its recording's, or that has none, is reported once. The
    message names the page, both times and what to do."""
    assert _planted_recording_problems(tmp_path, marks) == [
        f"steps/planted/index.html: line 2: {times}, and the recording planted_question was made at "
        f"{PLANTED_RUN_AT}. Check every sentence that states a number against the new recording, "
        "then set data-words-for to its run_at.",
    ]


def test_recording_time_check_names_a_planted_page_whose_recording_is_missing(tmp_path: Path) -> None:
    """A page that names a recording the folder doesn't hold is reported."""
    marks = f'data-recording="another_question" data-words-for="{PLANTED_RUN_AT}"'
    assert _planted_recording_problems(tmp_path, marks) == [
        "steps/planted/index.html: line 2: no recording is named 'another_question'",
    ]


def test_recording_time_check_accepts_the_recordings_own_time_and_a_page_with_no_recording(tmp_path: Path) -> None:
    """A page passes with its recording's own time, and so does a page that names no recording."""
    assert _planted_recording_problems(tmp_path, f'data-recording="planted_question" data-words-for="{PLANTED_RUN_AT}"') == []
    assert _planted_recording_problems(tmp_path, 'data-part="how"') == []


def test_no_site_page_or_script_holds_a_barred_phrase() -> None:
    """No page or script of the site says "a person", or explains a token as a "piece of a
    word". That covers comments and text alternatives, and leaves out the site's data files."""
    suffixes = {file.suffix for file in _site_pages_and_scripts(SITE)}
    assert {".html", ".js"} <= suffixes, "No page, or no script, found under site/"
    problems = _site_phrase_problems(SITE)
    assert not problems, "Barred phrases in the site:\n" + "\n".join(problems)


@pytest.mark.parametrize("words,phrase", [
    ("<p>The prompt loop suggests each prompt edit, and a person decides on it.</p>", "a person"),
    ('<svg role="img" aria-label="A person."></svg>', "a person"),
    ("<!-- A PERSON chose them. -->", "a person"),
    ("<p>The request waits for a\n   person's decision.</p>", "a person"),
    ("<p>A token is a short piece of a word.</p>", "piece of a word"),
    ("<p>A token is a short Piece of\n   a word.</p>", "piece of a word"),
])
def test_barred_phrase_check_names_a_planted_page_for_each_phrase(tmp_path: Path, words: str, phrase: str) -> None:
    """A planted page that holds a barred phrase is reported once, with its line and what to
    write instead. The phrase counts in a sentence, a text alternative or a comment, in any
    case, and when a line break splits it."""
    page = tmp_path / "steps/planted/index.html"
    page.parent.mkdir(parents=True)
    page.write_text(f"<main>\n{words}\n</main>\n", encoding="utf-8")
    assert _site_phrase_problems(tmp_path) == [
        f'steps/planted/index.html: line 2: "{phrase}": {BARRED_PHRASES[phrase]}',
    ]


def test_barred_phrase_check_reads_scripts_and_leaves_out_the_data_files(tmp_path: Path) -> None:
    """A barred phrase in a script is reported, and each phrase on one page gets its own
    message. The same words in the site's data files are not reported."""
    planted = {
        "index.html": "<p>A token is a piece of a word, and a person decides.</p>\n",
        "js/planted.js": "// The first line.\n// A person reads this.\nconst words = 'piece of a word';\n",
        "data/recordings/planted.json": '{"answer": "A person can ask for a piece of a word."}\n',
        "data/planted.html": "<p>A person wrote this policy.</p>\n",
    }
    for name, text in planted.items():
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    assert _site_phrase_problems(tmp_path) == [
        f'index.html: line 1: "a person": {BARRED_PHRASES["a person"]}',
        f'index.html: line 1: "piece of a word": {BARRED_PHRASES["piece of a word"]}',
        f'js/planted.js: line 2: "a person": {BARRED_PHRASES["a person"]}',
        f'js/planted.js: line 3: "piece of a word": {BARRED_PHRASES["piece of a word"]}',
    ]


def test_barred_phrase_check_accepts_other_words_about_people_and_pieces() -> None:
    """The person who does a named job, a longer word that starts the same way, and a piece of
    something else all pass."""
    text = ("<p>A billing specialist is the person who answers a handed-off question.</p>\n"
            "<p>A personal plan covers one person. A chunk is one piece of a policy document.</p>\n")
    assert _barred_phrase_problems("page.html", text) == []


@pytest.mark.parametrize("original,change,problem", [
    ('aria-current="page"', "", ""),
    ('class="site-footer"', 'class="another-footer"', "the page frame differs"),
    ('<main id="main"', '<main id="other"', "the page frame differs"),
    ('>Policies</a>', '>Other policies</a>', "the page frame differs"),
    ("/css/base.css", "/css/layout.css", "the head needs"),
    ("</head>", '<style>p { color: red; }</style></head>', "style element"),
    ("</main>", '<p style="">A paragraph.</p></main>', "style attribute"),
    ("</main>", '<p onclick="">A paragraph.</p></main>', "onclick attribute"),
    ("</main>", "<script>0</script></main>", "inline script"),
    ("</main>", '<script src="/app.js">0</script></main>', "inline script text"),
    ("</main>", "<code>print(0)</code></main>", "code element"),
    ("</main>", '<script src="/app.js"></script></main>', ""),
])
def test_site_markup_check_names_each_planted_change(original: str, change: str, problem: str) -> None:
    """Read each planted page with the same checks as a page in the site folder."""
    html = (SITE / "index.html").read_text()
    planted = html.replace(original, change, 1)
    assert planted != html
    found = _site_markup_problems(planted, "/steps/example/", _site_markup(html))
    if problem:
        assert any(problem in item for item in found)
    else:
        assert found == []


def test_files_from_another_site_are_pinned() -> None:
    """Every file a page takes from another site has an exact version and an integrity hash."""
    problems = [problem for file in _files(".html", ".css", ".js", ".mjs")
                for problem in _external_problems(file)]
    assert not problems, "External resources:\n" + "\n".join(problems)


@pytest.mark.parametrize("html,problem", [
    ("<p>One</p>\n<svg><path/></svg>", "line 2: an svg needs role=img and a label, or aria-hidden"),
    ('<svg role="img" aria-label=" "></svg>', "line 1: an svg needs role=img and a label, or aria-hidden"),
    ('<svg aria-label="A pile of pages."></svg>', "line 1: an svg needs role=img and a label, or aria-hidden"),
    ('<img src="pile.png">', "line 1: an img needs an alt"),
    ('<div role="img"><i></i></div>', "line 1: a role=img element needs a label"),
    ("<figure>\n<p>Bars</p>\n</figure>", "line 3: a figure needs a figcaption"),
    ("<figure><figure><figcaption>Inner</figcaption></figure></figure>",
     "line 1: a figure needs a figcaption"),
])
def test_alternative_check_names_each_planted_picture(html: str, problem: str) -> None:
    """A picture with no label, or a figure with no caption, is reported with its line."""
    assert _read(html).problems == [problem]


def test_alternative_check_accepts_labelled_and_hidden_pictures() -> None:
    """Labelled pictures, pictures hidden from screen readers and captioned figures pass."""
    html = ('<figure><figcaption>Bars</figcaption><svg role="img" aria-label="Three bars."></svg>'
            '<svg aria-hidden="true"></svg><div role="img" aria-labelledby="bars"></div>'
            '<img alt="" src="pile.png"></figure>')
    assert _read(html).problems == []


def test_parts_are_read_with_their_roles_headings_and_optional_marks() -> None:
    """A part's heading is joined across child elements and line breaks, and only h2 counts.
    A heading after a part's end sits in no part."""
    html = ('<h1>Search</h1>\n<section data-part="why"><h2>Why the\n  step <span>exists</span></h2><br>'
            '<h3>Inside</h3></section>\n<section data-part="works-from" data-optional><h2>What it works from</h2>'
            "</section>\n<h2>Loose</h2>")
    reader = _read_parts(html)
    assert reader.parts == [(2, "why", False, "Why the step exists"), (4, "works-from", True, "What it works from")]
    assert reader.loose == [5]
    assert _template(html) == [("why", False), ("works-from", True)]


# A template for the planted pages below: each role, and whether a page may leave its part out.
PLANTED_TEMPLATE = [("why", False), ("works-from", True), ("how", False), ("wrong", False)]


def _parted_page(*roles: str) -> str:
    """Return a page with one part for each role, one part to a line, each with a heading."""
    return "\n".join(f'<section data-part="{role}"><h2>About {role}</h2></section>' for role in roles)


@pytest.mark.parametrize("roles", [("why", "works-from", "how", "wrong"), ("why", "how", "wrong")])
def test_part_check_accepts_the_templates_parts_with_or_without_the_optional_one(roles: tuple[str, ...]) -> None:
    """Parts in the template's order pass, whether or not the optional part is among them."""
    assert _part_problems(_parted_page(*roles), PLANTED_TEMPLATE) == []


@pytest.mark.parametrize("html,problems", [
    (_parted_page("why", "how", "works-from", "wrong"),
     ['line 3: the part "works-from" comes after "how", and the template puts it before']),
    (_parted_page("how", "why", "wrong"),
     ['line 2: the part "why" comes after "how", and the template puts it before']),
    (_parted_page("why", "works-from", "how"), ['no part has the role "wrong"']),
    (_parted_page("works-from", "how", "wrong"), ['no part has the role "why"']),
    (_parted_page("why", "how") + '\n<section data-part="wrong"><h3>Inside</h3></section>',
     ['line 3: the part "wrong" has no heading']),
    (_parted_page("why", "how") + '\n<section data-part="wrong"><h2> <span></span>\n</h2></section>',
     ['line 3: the part "wrong" has no heading']),
    (_parted_page("why", "how", "story", "wrong"), ['line 3: the template has no part "story"']),
    (_parted_page("why", "how", "how", "wrong"), ['line 3: a part before this one has the role "how" too']),
    (_parted_page("why", "how", "wrong") + "\n<section><h2>One more</h2></section>",
     ["line 4: this part heading sits in no part, so its part names no role"]),
])
def test_part_check_names_each_planted_part(html: str, problems: list[str]) -> None:
    """A part out of order, missing, or with no heading is reported. So is a part with a role the
    template lacks, a role used twice, or no role at all."""
    assert _part_problems(html, PLANTED_TEMPLATE) == problems


def test_site_deep_dive_checks_read_a_planted_prompt_loop_page(tmp_path: Path) -> None:
    """A planted prompt loop page with a part missing, and with a recording made at another
    time, is reported by both checks. A planted step's page with its parts out of order is
    reported by the part check. A page in a folder that holds no deep dives is not reported."""
    planted = {
        "prompt-loop/index.html": _parted_page("why", "works-from", "how")
                                  + '\n<div data-recording="planted_question" data-words-for="2025-12-31T23:59:59.000000Z"></div>',
        "steps/planted/index.html": _parted_page("how", "why", "wrong"),
        "policies/index.html": "<h2>A heading in no part</h2>\n<div data-recording=\"another_question\"></div>",
    }
    for name, html in planted.items():
        page = tmp_path / "site" / name
        page.parent.mkdir(parents=True)
        page.write_text(html, encoding="utf-8")
    recordings = tmp_path / "recordings"
    recordings.mkdir()
    (recordings / "planted_question.json").write_text(json.dumps({"header": {"run_at": PLANTED_RUN_AT}}))
    assert _site_part_problems(tmp_path / "site", PLANTED_TEMPLATE) == [
        'prompt-loop/index.html: no part has the role "wrong"',
        'steps/planted/index.html: line 2: the part "why" comes after "how", and the template puts it before',
    ]
    assert _site_recording_problems(tmp_path / "site", recordings) == [
        "prompt-loop/index.html: line 4: data-words-for is 2025-12-31T23:59:59.000000Z, and the recording "
        f"planted_question was made at {PLANTED_RUN_AT}. {RECHECK}",
    ]


@pytest.mark.parametrize("html,problems", [
    ('<section class="step"><h3><span class="letter">Step C</span> Rank</h3>\n'
     '<figure><p class="tag">Illustration</p></figure></section>',
     ['line 2: a tag in Step C must start with "Step C ·"']),
    ('<section class="step"><h3><span class="letter">Step C</span> Rank</h3>\n'
     '<figure><p class="tag">Step B · Real data</p></figure></section>',
     ['line 2: a tag in Step C must start with "Step C ·"']),
    ('<section class="step"><h3><span class="letter">Step C</span> Rank</h3>\n'
     '<figure><p class="tag">C · Real data</p></figure></section>',
     ['line 2: a tag in Step C must start with "Step C ·"']),
    ('<section class="step"><h3><span class="letter">Step C</span> Rank</h3>\n<p>Words.</p>\n'
     '<figure><figcaption><p>No tag.</p></figcaption></figure></section>',
     ["line 3: a picture in Step C needs a tag"]),
])
def test_step_tag_check_names_each_planted_tag(html: str, problems: list[str]) -> None:
    """A tag without its step's letter, with another step's, or with a bare letter is reported
    with its line. So is a picture with no tag at all."""
    assert _step_tag_problems(html) == problems


def test_step_tag_check_accepts_lettered_tags_and_skips_other_pictures() -> None:
    """Tags that start with their step's letter pass. A step with no letter, and a picture
    outside every step, keep whatever tag they have."""
    html = ('<figure><p class="tag">Real data</p></figure>'
            '<section class="step"><h3><span class="letter">Step A</span> Find</h3>'
            '<figure><figcaption><p class="tag">Step A · Illustration</p></figcaption>'
            '<svg><rect class="tile"/></svg></figure>'
            '<figure><p class="tag real">Step A\n · Real data</p></figure></section>'
            '<section class="step"><h3>What the answer used</h3>'
            '<figure><p class="tag">Real data</p></figure></section>')
    assert _step_tag_problems(html) == []


def _lettered_page(steps: str = "ABC", stops: str = "ABC", views: str = "AABC", extra: str = "") -> str:
    """Return a small page: a route, one step block for each letter of `steps`, and a board
    whose views name the letters of `views`. Each part sits on a line of its own."""
    route = "".join(f'<li><a href="#step-{letter.lower()}"><b class="letter">Step {letter}</b> Do</a></li>'
                    for letter in stops)
    blocks = "\n".join(f'<section class="step" id="step-{letter.lower()}"><h3><span class="letter">'
                       f'Step {letter}</span> Do</h3></section>' for letter in steps)
    names = "".join(f'<li><b class="view-name">Step {letter}</b> Words.</li>' for letter in views)
    return (f'<ol id="map">{route}</ol>\n{blocks}\n'
            f'<ol class="views">{names}<li><b class="view-name">What the answer used</b></li></ol>\n{extra}')


def test_step_letter_check_accepts_letters_in_order() -> None:
    """Letters in order pass, with two views for one step and a view that names no step.
    A step without a letter is left out, and a page without steps has nothing to check."""
    assert _step_letter_problems(_lettered_page()) == []
    assert _step_letter_problems(_lettered_page(
        extra='<section class="step" id="answer-used"><h3>What the answer used</h3></section>'
              '<p aria-label="Step B, drawn.">Step C shows this.</p><!-- After Step A. -->')) == []
    assert _step_letter_problems("<p>Step F is named on a page with no steps.</p>") == []
    assert _step_letter_problems('<section class="step"><h3><span class="letter">Step A</span></h3></section>') == []


@pytest.mark.parametrize("page,problems", [
    # A skipped letter, with the route and the views agreeing with it.
    (_lettered_page("ABD", "ABD", "AABD"), ['line 4: this step is lettered "Step D", and "Step C" comes next']),
    # The first step isn't Step A.
    (_lettered_page("BC", "BC", "BC"), ['line 2: this step is lettered "Step B", and "Step A" comes next']),
    # The same letter twice.
    ('<section class="step"><b class="letter">Step A</b></section>\n'
     '<section class="step"><b class="letter">Step A</b></section>',
     ['line 2: this step is lettered "Step A", and "Step B" comes next']),
    # The route keeps a stop for a step that is gone.
    (_lettered_page("AB", "ABC", "AB"),
     ['line 1: the route\'s link to "#step-c" is lettered "Step C", and that step is no lettered step',
      "the route's links aren't the lettered steps, in order",
      'line 1: "Step C" is named, and no step block has that letter']),
    # The route leaves a step out.
    (_lettered_page("ABC", "AC", "ABC"), ["the route's links aren't the lettered steps, in order"]),
    # The views go back a step, and one step has no view.
    (_lettered_page("ABC", "ABC", "ACB"), ['line 5: a view names "Step B" after "Step C"']),
    (_lettered_page("ABC", "ABC", "AAB"), ['no view of the board names "Step C"']),
    # An old letter left in a sentence, in a label and in a comment.
    (_lettered_page(extra='<p>Step F shows this.</p>\n<svg aria-label="As in Step E."></svg>\n<!-- Step D did -->'),
     ['line 6: "Step F" is named, and no step block has that letter',
      'line 7: "Step E" is named, and no step block has that letter',
      'line 8: "Step D" is named, and no step block has that letter']),
])
def test_step_letter_check_names_each_planted_letter(page: str, problems: list[str]) -> None:
    """A skipped, repeated or late first letter is reported. So is a route or a board that
    disagrees with the step blocks, and an old letter left anywhere."""
    assert _step_letter_problems(page) == problems


def test_step_letter_check_reports_a_route_link_with_another_steps_letter() -> None:
    """A link of the route that points to one step and carries another step's letter is reported."""
    page = _lettered_page().replace('<a href="#step-b"><b class="letter">Step B</b>',
                                    '<a href="#step-b"><b class="letter">Step C</b>')
    assert _step_letter_problems(page) == [
        'line 1: the route\'s link to "#step-b" is lettered "Step C", and that step is Step B']


@pytest.mark.parametrize("html,problems", [
    ('<section class="step" id="step-a"></section>\n<section class="step" id="step-b" hidden></section>',
     ["line 2: a step block must show, and this one is hidden"]),
    ('<section class="step stack" style="display: none"></section>',
     ["line 1: a step block must show, and this one is hidden"]),
    ('<section class="step" style="VISIBILITY:hidden"></section>',
     ["line 1: a step block must show, and this one is hidden"]),
    ('<div class="steps" hidden="until-found">\n<section class="step"></section>\n'
     '<section class="step"></section></div>',
     ["line 2: a step block must show, and this one is hidden", "line 3: a step block must show, and this one is hidden"]),
])
def test_hidden_step_check_names_each_planted_step(html: str, problems: list[str]) -> None:
    """A step hidden by its own attribute or inline style, or inside a hidden element, is
    reported with its line."""
    assert _hidden_step_problems(html) == problems


def test_hidden_step_check_accepts_steps_on_show_and_other_hidden_elements() -> None:
    """Steps on show pass. A hidden element inside a step, beside one, or closed before one
    doesn't hide the step."""
    html = ('<p hidden>Loading</p><div hidden><br></div>'
            '<section class="step"><h3>One</h3><p class="note" hidden>Later</p></section>'
            '<section class="step" style="--stack-space: var(--s2)"><template><li hidden></li></template></section>'
            '<ol><li class="stop" hidden></li></ol>')
    assert _hidden_step_problems(html) == []


def test_view_words_check_names_a_view_too_long_for_the_bar() -> None:
    """A view's name and words count together, with runs of spaces as one; other lists don't count."""
    long = "word " * 36
    html = (f'<ol><li>{long}{long}</li></ol>\n<ol class="views">\n<li><b>Step A</b> <span>{long}</span></li>\n'
            f'<li><b>Step B</b>\n  <span>{long}</span></li>\n<li><b>Step C</b> <span>Short.</span></li></ol>\n'
            f'<ul><li>{long}{long}</li></ul>')
    assert _view_words_problems(html) == [
        "line 3: a view's name and words: 186 characters, over the 170 that fit the bar",
        "line 4: a view's name and words: 186 characters, over the 170 that fit the bar",
    ]
    assert _view_words_problems(html.replace(long, "word " * 32)) == []


def _planted_colours(dark: str, lines: str = "pair: --on-old on --old, 4.5\napart: --old from --work") -> str:
    """Return a stylesheet that sets two colours of its own, with `dark` as its dark values."""
    comment = "/*\n" + "\n".join(f" * {line}" for line in lines.splitlines()) + "\n */\n"
    return (comment + ":root { --old: var(--end); --on-old: var(--on-end); }\n"
            "@media (prefers-color-scheme: dark) {\n"
            f'  :root:not([data-theme="light"]) {{ {dark} }}\n}}\n'
            f':root[data-theme="dark"] {{ {dark} }}\n')


def test_page_colour_check_accepts_colours_that_pass_and_a_stylesheet_with_none() -> None:
    """The look's soft line grey passes in dark mode, with the paper's colour as its text.
    A stylesheet that sets no token has nothing to check."""
    assert _page_colour_problems("page.css", _planted_colours(
        "--old: var(--line-soft); --on-old: var(--bg);")) == []
    assert _page_colour_problems("page.css", "/* :root in a comment */ .box { margin: 0; }") == []


@pytest.mark.parametrize("dark,lines,problems", [
    # The look's muted grey is too close to the blue for two kinds of colour blindness.
    ("--old: var(--muted); --on-old: var(--bg);", "pair: --on-old on --old, 4.5\napart: --old from --work",
     ["page.css: dark, protanopia: --old and --work: distance 0.119 < 0.12",
      "page.css: dark, deuteranopia: --old and --work: distance 0.099 < 0.12"]),
    # Light text on the soft grey can't be read.
    ("--old: var(--line-soft); --on-old: var(--text);", "pair: --on-old on --old, 4.5\napart: --old from --work",
     ["page.css: dark: --on-old on --old: 3.17:1 < 4.5:1"]),
    # A colour that no line checks is reported, so a new colour can't go unchecked.
    ("--old: var(--line-soft); --on-old: var(--bg);", "apart: --old from --work",
     ["page.css: --on-old: no pair or apart line checks this colour"]),
])
def test_page_colour_check_names_each_planted_colour(dark: str, lines: str, problems: list[str]) -> None:
    """A colour too close to another, or text too faint on its fill, is reported with its mode
    and its measure. A colour with no check is reported by its name."""
    assert _page_colour_problems("page.css", _planted_colours(dark, lines)) == problems
