"""Site paths, and the markup, colour-contrast and wording checks the site's page tests share."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from math import dist
from pathlib import Path
from urllib.parse import urljoin

from tests.demo_design_helpers import (
    CONTRAST_OFFSET,
    CVD_MATRICES,
    LUMINANCE_WEIGHTS,
    MIN_STEP_DISTANCE,
    SITE,
    _linear_colour,
    _multiply,
    _oklab,
    _token_modes,
)

ROOT = Path(__file__).resolve().parents[1]

DESIGN = ROOT / "dev/demo-design"

# why: the brief's "The chosen look" names the transit-map look, kept in this folder. Change
# this when the person chooses another look.
LOOK_TOKENS = DESIGN / "prototypes/flat-transit/tokens.css"

SHARED_TOKENS = DESIGN / "tokens.css"

SITE_STYLES = ("/css/tokens.css", "/css/base.css", "/css/layout.css")

VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())

# The phrases that no page or script of the site may hold, each with what to write instead.
# why: the proofread of 2026-11-28 ruled both out for the whole site. A reader can't tell who
# "a person" is. And a page gives the reason for a limit in tokens, never what a token is.
BARRED_PHRASES = {
    "a person": "name who it is, such as a billing specialist, or use the passive",
    "piece of a word": "a page never explains what a token is",
}

# The two kinds of line a page's stylesheet writes, in a comment, for a colour it sets itself.
PAIR = re.compile(r"pair: (--[\w-]+) on (--[\w-]+), (\d+(?:\.\d+)?)")

APART = re.compile(r"apart: (--[\w-]+) from (--[\w-]+)")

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

def _site_pages() -> list[Path]:
    """Return the site's pages, including the home page and any nested pages."""
    return sorted(SITE.rglob("*.html"))
