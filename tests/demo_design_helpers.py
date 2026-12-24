"""Colour arithmetic (contrast, Oklab, colour-blindness simulation) and page checks."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from math import cbrt
from pathlib import Path

from tests.plain_language_helpers import _PATTERNS

PROJECT_ROOT = Path(__file__).resolve().parents[1]

SITE = PROJECT_ROOT / "site"

SITE_TOKENS = SITE / "css/tokens.css"

# why: The brief's "Telling the step colours apart" records the measured confusing pairs.
# Re-measure those pairs and review the brief before changing this pass mark.
MIN_STEP_DISTANCE = 0.12

# why: Machado, Oliveira and Fernandes (2009) at severity 1.0, the model the brief names. Check the
# paper's tables before changing any coefficient.
CVD_MATRICES = {
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}

Colour = tuple[float, ...]

Matrix = tuple[Colour, ...]

# why: Ottosson's linear-sRGB conversion defines these coefficients; recheck his reference
# implementation at https://bottosson.github.io/posts/oklab/ before changing them.
LINEAR_RGB_TO_LMS: Matrix = (
    (0.4122214708, 0.5363325363, 0.0514459929),
    (0.2119034982, 0.6806995451, 0.1073969566),
    (0.0883024619, 0.2817188376, 0.6299787005),
)

LMS_TO_OKLAB: Matrix = (
    (0.2104542553, 0.7936177850, -0.0040720468),
    (1.9779984951, -2.4285922050, 0.4505937099),
    (0.0259040371, 0.7827717662, -0.8086757660),
)

# why: WCAG's relative-luminance formula defines these weights and the contrast offset.
# Recheck https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html before changing them.
LUMINANCE_WEIGHTS = (0.2126, 0.7152, 0.0722)

CONTRAST_OFFSET = 0.05

def _token_modes(css: str) -> dict[str, dict[str, str]]:
    """Return each mode's tokens: the light ones, and the dark ones laid over the light ones.

    Fails if a token block is missing, repeated or empty, or if the two dark copies differ.
    """

    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    patterns = {
        "light": r":root\s*\{([^{}]*)\}",
        "automatic dark": (
            r'@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*'
            r':root:not\(\[data-theme="light"\]\)\s*\{([^{}]*)\}\s*\}'
        ),
        "explicit dark": r':root\[data-theme="dark"\]\s*\{([^{}]*)\}',
    }
    blocks = {}
    for mode, pattern in patterns.items():
        matches = re.findall(pattern, css)
        # why: Each selector has one definition; multiple definitions would need CSS cascade handling.
        assert len(matches) == 1, f"{mode}: expected one token block, found {len(matches)}"
        block, = matches
        blocks[mode] = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;{}]+);", block))
        blocks[mode] = {name: value.strip() for name, value in blocks[mode].items()}
        assert blocks[mode], f"{mode}: token block is empty"
    assert blocks["automatic dark"] == blocks["explicit dark"], "dark token blocks differ"
    return {"light": blocks["light"], "dark": blocks["light"] | blocks["explicit dark"]}

def _linear_channel(channel: int) -> float:
    """Decode an sRGB byte into linear light using WCAG's transfer function."""

    # why: WCAG defines the byte maximum, transfer threshold, divisor, offset and exponent here.
    # Recheck its relative-luminance definition before changing any of these constants.
    encoded = channel / 255
    return encoded / 12.92 if encoded <= 0.04045 else ((encoded + 0.055) / 1.055) ** 2.4

def _linear_colour(name: str, tokens: dict[str, str]) -> Colour:
    """Resolve a token or var() alias to linear sRGB; fail on missing, cyclic or non-hex colours."""

    seen = set()
    while True:
        assert name not in seen, f"{name}: colour alias cycle"
        seen.add(name)
        assert name in tokens, f"{name}: missing colour token"
        value = tokens[name]
        alias = re.fullmatch(r"var\((--[\w-]+)\)", value)
        if alias is None:
            break
        name, = alias.groups()
    # why: The chosen direction uses six-digit sRGB hex colours; revisit the parser if that changes.
    assert re.fullmatch(r"#[\da-fA-F]{6}", value), f"{name}: unsupported colour {value!r}"
    return tuple(_linear_channel(channel) for channel in bytes.fromhex(value.removeprefix("#")))

def _multiply(matrix: Matrix, colour: Colour) -> Colour:
    """Multiply a matrix by a colour, one row at a time."""

    return tuple(sum(coefficient * channel for coefficient, channel in zip(row, colour, strict=True))
                 for row in matrix)

def _oklab(colour: Colour) -> Colour:
    """Convert a linear sRGB colour, or a clamped simulation of one, to OKLab."""

    return _multiply(LMS_TO_OKLAB, tuple(cbrt(channel) for channel in _multiply(LINEAR_RGB_TO_LMS, colour)))

class _WireframeMarkup(HTMLParser):
    """Collect style elements, inline declarations, shared stylesheet links and link media queries."""

    def __init__(self) -> None:
        """Start with no styles or links so a missing shared stylesheet is reported."""

        super().__init__()
        self.has_style = False
        self.inline_styles: list[str] = []
        self.links_shared_stylesheet = False
        self.media_queries: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Keep each declaration and link attribute the wireframe checks need."""

        attributes = dict(attrs)
        if tag == "style":
            self.has_style = True
        if "style" in attributes:
            self.inline_styles.append(attributes["style"] or "")
        if tag == "link":
            if ("stylesheet" in (attributes.get("rel") or "").lower().split()
                    and attributes.get("href") in {"wireframes.css", "./wireframes.css"}):
                self.links_shared_stylesheet = True
            if attributes.get("media"):
                self.media_queries.append(attributes["media"] or "")

def _width_media_problems(file: str, text: str) -> list[str]:
    """Name every width test in a media rule, import media list or HTML link's media attribute."""

    css = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    queries = re.findall(r"@media\b([^{};]+)\{", css, flags=re.IGNORECASE)
    # why: A filename can contain 'width'; only the media list after the import's URL is a query.
    queries += re.findall(
        r'''@import\s+(?:url\(\s*(?:"[^"]*"|'[^']*'|[^)]*)\s*\)|"[^"]*"|'[^']*')([^;]*);''',
        css, flags=re.IGNORECASE,
    )
    if file.endswith(".html"):
        markup = _WireframeMarkup()
        markup.feed(text)
        queries += markup.media_queries
    width = re.compile(r"(?<![\w-])(?:min-|max-)?(?:device-)?width(?![\w-])", re.IGNORECASE)
    return [f"{file}: width media query {query.strip()!r}" for query in queries if width.search(query)]

# The four ways a page can name code. A deep dive is written for a reader who doesn't write code.
CODE_MENTIONS = {
    "backtick": r"`",
    "file name": r"\b[\w-]+\.[A-Za-z]+(?!\w)",
    "decision-record number": r"\bADR(?:-|\s+)\d+\b",
    "word joined by underscores": r"\b[^\W_]+(?:_[^\W_]+)+\b",
}

# The attributes that hold a picture's text alternative, or other words a visitor can meet.
TEXT_ATTRIBUTES = ("alt", "aria-label", "title", "placeholder")

def _deep_dive_code_problems(file: str, text: str) -> list[str]:
    """Return each code mention with its page, line number, kind and matched text."""

    return [
        f"{file}:{number}: {kind} {match.group()!r}"
        for number, line in enumerate(text.splitlines(), start=1)
        for kind, pattern in CODE_MENTIONS.items()
        for match in re.finditer(pattern, line)
    ]

class _PageText(HTMLParser):
    """Collect the words a visitor can meet on a web page, each on its line of the source.

    This includes the text between tags, the page description and the attributes in
    `TEXT_ATTRIBUTES`. A visitor never reads the contents of `script` or `style` elements.
    """

    def __init__(self, line_count: int) -> None:
        """Start with one empty list of words for each line of the page's source."""

        super().__init__()
        self.lines: list[list[str]] = [[] for _ in range(line_count)]
        self._unread: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Keep a tag's text attributes, and note when a script or style element opens."""

        if tag in {"script", "style"}:
            self._unread.append(tag)
        line = self.getpos()[0]
        # why: an attribute may run over several lines. Its words go on the tag's first line,
        # so every later line keeps its number.
        text_attributes = TEXT_ATTRIBUTES
        if tag == "meta" and (dict(attrs).get("name") or "").lower() == "description":
            text_attributes += ("content",)
        self.lines[line - 1] += [" ".join(value.split()) for name, value in attrs
                                 if name in text_attributes and value]

    def handle_endtag(self, tag: str) -> None:
        """Note when a script or style element closes."""

        if self._unread and self._unread[-1] == tag:
            self._unread.pop()

    def handle_data(self, data: str) -> None:
        """Keep text on the lines it spans, unless it sits in a script or style element."""

        if self._unread:
            return
        first = self.getpos()[0]
        for offset, piece in enumerate(data.split("\n")):
            self.lines[first - 1 + offset].append(piece)

def _page_text(html: str) -> str:
    """Return a web page's words, with each kept on the line it has in `html`.

    Pieces from one line are joined by a space, so the end of one element and the start of
    the next can't read as a file name.
    """

    reader = _PageText(html.count("\n") + 1)
    reader.feed(html)
    reader.close()
    return "\n".join(" ".join(pieces) for pieces in reader.lines)

# The folders of a site folder that hold its deep dives: one page for each step of the loop,
# and the prompt loop's page.
# why: the brief's site map lists these as the site's deep dives. A new kind of deep dive
# needs its folder added here, in a reviewed change.
DEEP_DIVE_FOLDERS = ("prompt-loop", "steps")

def _site_deep_dives(site: Path) -> list[Path]:
    """Return the deep dives of a site folder: each `index.html` under `DEEP_DIVE_FOLDERS`.

    A page joins by sitting in one of those folders, so adding a page needs no edit to a list.
    """

    return sorted(page for folder in DEEP_DIVE_FOLDERS for page in (site / folder).rglob("index.html"))

def _site_word_problems(file: str, html: str) -> list[str]:
    """Return code mentions and each listed word that a visitor could read."""
    text = _page_text(html)
    problems = _deep_dive_code_problems(file, text)
    for _, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            problems.append(f"{file}:{line}: listed word {' '.join(match.group().split())!r}")
    return problems
