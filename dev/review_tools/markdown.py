"""Read visible Markdown text while keeping its source line numbers for review reports."""

from __future__ import annotations

import html
import re
from collections.abc import Iterator

INLINE_LINK = re.compile(r"\[([^\]]*)\]\((?:[^()]|\([^()]*\))*\)")
REFERENCE_DEFINITION = re.compile(r"^ {0,3}\[[^]]+\]:\s*\S+")
INLINE_CODE = re.compile(r"(?P<ticks>`+)(?!`)(?P<body>.*?)(?<!`)(?P=ticks)(?!`)", re.DOTALL)
FENCE = re.compile(r"^ {0,3}(?P<marker>`{3,}|~{3,})(?P<rest>.*)$")
# why: Code spans and escaped characters consume their pipes before table separators do.
TABLE_TOKEN = re.compile(r"\\.|" + INLINE_CODE.pattern + r"|\|", re.DOTALL)
DOUBLE_QUOTE = re.compile(r'"[^"]*"|“[^”]*”', re.DOTALL)
# why: This deliberately broad list also finds states; a person decides which findings need a rewrite.
# why: An -en ending also matches non-verbs; the explicit list avoids false findings after hidden quotes.
PASSIVE = re.compile(
    r"\b(?:am|is|are|was|were|be|being|been|get|gets|got|getting|gotten|"
    r"(?:isn|aren|wasn|weren)['’]t)\s+"
    r"(?:(?:not|never|[a-z]+ly)\s+)?"
    r"(?:[a-z]+ed|built|made|kept|sent|set|run|read|found|held|shown|done|lost|put|"
    r"left|cut|told|paid|drawn|known|split|meant|spent|brought|caught|thrown|grown|"
    r"written|given|taken|seen|chosen|frozen|broken|hidden|spoken|driven|proven|"
    r"gotten|forgotten|fallen|beaten|stolen|eaten)\b",
    re.IGNORECASE,
)


def _mermaid_text(line: str) -> str:
    """Return diagram labels and metadata text without participant ids or comments."""

    if line.lstrip().startswith("%%"):
        return ""
    for pattern in (
        r"^\s*(?:title|accDescr)\s*:\s*(.*)$",
        r"^\s*(?:participant|actor)\s+\S+\s+as\s+(.+)$",
        r"^\s*(?:\S+(?:--?>>|--?>|--?[x)])[+-]?\S+|Note\s+(?:over|left of|right of)\s+[^:]+)\s*:\s*(.*)$",
    ):
        match = re.match(pattern, line, re.IGNORECASE)
        if match:
            # why: Use the whole message instead of counting quoted words inside it a second time.
            text = match.group(1)
            break
    else:
        text = " ".join(re.findall(r'"((?:\\.|[^"\\])*)"', line))
    text = re.sub(r"<[^>]+>", " ", html.unescape(text))
    # why: Dotted names, underscored names, and paths identify code in diagram text.
    return " ".join(
        word for word in text.split()
        if not any(char in word.strip("\"'.,:;!?") for char in "._/")
    )


def _hide_text(match: re.Match[str]) -> str:
    """Replace matched text with spaces while retaining line breaks and character offsets."""

    return "".join("\n" if char == "\n" else " " for char in match.group())


def visible_lines(text: str, *, mermaid_labels: bool = False,
                  keep_code: bool = False) -> Iterator[tuple[int, str]]:
    """Yield line numbers and text, omitting fences, code spans, paths, and link destinations.

    With ``mermaid_labels``, yield visible diagram text too. With ``keep_code``, retain
    inline code and paths for sentence counts. Blank lines preserve paragraph breaks.
    """

    marker = ""
    length = 0
    language = ""
    lines: list[str] = []
    for line in text.splitlines():
        fence = FENCE.match(line)
        if fence:
            run = fence.group("marker")
            if not marker:
                marker, length = run[0], len(run)
                language = fence.group("rest").strip().lower()
            elif run[0] == marker and len(run) >= length and not fence.group("rest").strip():
                marker = ""
            lines.append("")
            continue
        if marker:
            if mermaid_labels and language == "mermaid":
                lines.append(_mermaid_text(line))
            else:
                lines.append("")
            continue
        lines.append(line)
    # why: Process spans after fences, so diagram labels survive and multiline spans keep their line numbers.
    prose = "\n".join(lines)
    prose = re.sub(r"<!--.*?-->", _hide_text, prose, flags=re.DOTALL)
    if not keep_code:
        prose = INLINE_CODE.sub(_hide_text, prose)
    for number, line in enumerate(prose.splitlines(), 1):
        if REFERENCE_DEFINITION.match(line):
            yield number, ""
            continue
        line = INLINE_LINK.sub(r"\1", line)
        line = re.sub(r"\[([^]]+)\]\[[^]]*\]", r"\1", line)
        line = re.sub(r"<[^>]+>", " ", line)
        if not keep_code:
            # why: Bare paths and filenames can contain retired words without naming a product behavior.
            line = re.sub(r"\S*[/\\]\S*|(?<!\w)[\w.-]+\.[A-Za-z][A-Za-z0-9]*\b", " ", line)
            line = re.sub(r"(?<!\w)[*_]{1,3}|[*_]{1,3}(?!\w)", "", line)
        yield number, line


def _table_cells(line: str) -> list[str] | None:
    """Split a row at visible pipes; return None when it has no table separators."""

    cells = []
    start = 0
    for match in TABLE_TOKEN.finditer(line):
        if match.group() == "|":
            cells.append(line[start:match.start()].strip())
            start = match.end()
    if not cells:
        return None
    cells.append(line[start:].strip())
    if not cells[0]:
        cells.pop(0)
    if cells and not cells[-1]:
        cells.pop()
    return cells


def _prose_paragraphs(text: str, *, omit_code: bool = False,
                      omit_quotes: bool = False) -> Iterator[list[tuple[int, str]]]:
    """Yield each prose paragraph, and each table body cell alone, as (line, text) pairs.

    With ``omit_code`` or ``omit_quotes``, blank out code spans or double-quoted text first.
    """

    lines = list(visible_lines(text, keep_code=True))
    if omit_code or omit_quotes:
        # why: Code and quotes can span paragraphs; mask complete spans before splitting the prose.
        prose = "\n".join(line for _, line in lines)
        if omit_code:
            prose = INLINE_CODE.sub(_hide_text, prose)
        if omit_quotes:
            prose = DOUBLE_QUOTE.sub(_hide_text, prose)
        lines = list(enumerate(prose.splitlines(), 1))
    ignored: set[int] = set()
    table_rows: dict[int, list[str]] = {}
    for index, (number, line) in enumerate(lines):
        cells = _table_cells(line)
        if index and cells and all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            if _table_cells(lines[index - 1][1]) is not None:
                ignored.update((lines[index - 1][0], number))
                for row_number, row in lines[index + 1:]:
                    row_cells = _table_cells(row)
                    if row_cells is None:
                        break
                    table_rows[row_number] = row_cells
        if re.fullmatch(r" {0,3}(?:=+|-+)\s*", line) and index:
            ignored.update((lines[index - 1][0], number))

    paragraph: list[tuple[int, str]] = []
    for number, line in lines:
        if number in table_rows and number not in ignored:
            if paragraph:
                yield paragraph
                paragraph = []
            for cell in table_rows[number]:
                yield [(number, cell)]
            continue
        if number in ignored or not line.strip() or re.match(r"^\s*(?:#{1,6}\s|\||[-=]{3,}\s*$)", line):
            if paragraph:
                yield paragraph
                paragraph = []
            continue
        if re.match(r"^\s*(?:[-*+]\s|\d+[.)]\s|\*\*)", line) and paragraph:
            yield paragraph
            paragraph = []
        paragraph.append((number, line))
    if paragraph:
        yield paragraph


def _sentences(text: str, *, omit_code: bool = False,
               omit_quotes: bool = False) -> Iterator[tuple[str, list[int]]]:
    """Yield visible sentences with one source line number for each character."""

    for paragraph in _prose_paragraphs(text, omit_code=omit_code, omit_quotes=omit_quotes):
        rendered = ""
        locations: list[int] = []
        for number, line in paragraph:
            # why: A bold lead-in's colon ends a sentence even though ordinary colons do not.
            line = re.sub(r"^(\s*(?:[-*+]\s+|\d+[.)]\s+)?\*\*[^*]+[.:])\*\*", r"\1\n", line)
            line = re.sub(r"^(\s*(?:[-*+]\s+|\d+[.)]\s+)?\*\*[^*]+\*\*)[.:]", r"\1\n", line)
            line = re.sub(r"^\s*(?:[-*+]\s+|\d+[.)]\s+|>\s*)", "", line)
            # why: A dot inside inline code is part of its name, not the end of a sentence.
            line = INLINE_CODE.sub(lambda m: m.group("body").replace(".", "\uE000"), line)
            line = line.replace("**", "").replace("*", "")
            rendered += line + " "
            locations.extend([number] * (len(line) + 1))
        for match in re.finditer(r"\S.*?(?:[.!?][\"’”)]*(?=\s|$)|\n|$)", rendered):
            sentence = match.group().rstrip().replace("\uE000", ".")
            yield sentence, locations[match.start():match.start() + len(sentence)]


def long_sentences(text: str) -> list[tuple[int, int, str]]:
    """Return each sentence over 25 words as its source line, word count and visible text.

    Read each table body cell separately. Skip headers, headings and fences. Join wrapped
    prose; a bold lead-in ending in a period or colon forms its own sentence. Count inline code.
    """

    findings = []
    for sentence, locations in _sentences(text):
        words = [word for word in sentence.split() if re.search(r"\w", word)]
        if len(words) > 25:
            findings.append((locations[0], len(words), sentence))
    return findings


def likely_passives(text: str) -> list[tuple[int, str, str]]:
    """Return each likely passive as its matched line, matched words and visible sentence.

    Read prose and table body cells. Skip headers, headings, fences, code spans, link targets
    and double-quoted words. States also match; a person decides which findings need a rewrite.
    """

    return [
        (locations[match.start()], " ".join(match.group().split()), " ".join(sentence.split()))
        for sentence, locations in _sentences(text, omit_code=True, omit_quotes=True)
        for match in PASSIVE.finditer(sentence)
    ]
