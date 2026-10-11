"""Read visible Markdown text while keeping its source line numbers for review reports."""

from __future__ import annotations

import html
import re
from collections.abc import Iterator

INLINE_LINK = re.compile(r"\[([^\]]*)\]\((?:[^()]|\([^()]*\))*\)")
REFERENCE_DEFINITION = re.compile(r"^ {0,3}\[[^]]+\]:\s*\S+")
INLINE_CODE = re.compile(r"(?P<ticks>`+)(?!`)(?P<body>.*?)(?<!`)(?P=ticks)(?!`)", re.DOTALL)
FENCE = re.compile(r"^ {0,3}(?P<marker>`{3,}|~{3,})(?P<rest>.*)$")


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


def visible_lines(text: str, *, mermaid_labels: bool = False,
                  keep_code: bool = False) -> Iterator[tuple[int, str]]:
    """Yield line numbers and text, omitting fences, code spans, paths, and link destinations.

    With ``mermaid_labels``, yield visible diagram text too. With ``keep_code``, retain
    inline code and paths for sentence counts. Blank lines preserve paragraph breaks.
    """

    def hide(match: re.Match[str]) -> str:
        return "".join("\n" if char == "\n" else " " for char in match.group())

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
    prose = re.sub(r"<!--.*?-->", hide, prose, flags=re.DOTALL)
    if not keep_code:
        prose = INLINE_CODE.sub(hide, prose)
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


def long_sentences(text: str) -> list[tuple[int, int, str]]:
    """Return the starting line, word count, and text of each prose sentence over 25 words.

    Skip headings, tables, and fenced blocks. Join wrapped lines; a bold lead-in ending
    in a period or colon forms its own sentence. Inline code counts as visible words.
    """

    findings: list[tuple[int, int, str]] = []
    paragraph: list[tuple[int, str]] = []

    def flush() -> None:
        if not paragraph:
            return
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
            sentence = match.group().strip().replace("\uE000", ".")
            words = [word for word in sentence.split() if re.search(r"\w", word)]
            if len(words) > 25:
                findings.append((locations[match.start()], len(words), sentence))
        paragraph.clear()

    lines = list(visible_lines(text, keep_code=True))
    table_or_title: set[int] = set()
    for index, (number, line) in enumerate(lines):
        if re.match(r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*$", line):
            table_or_title.update(range(max(1, number - 1), number + 1))
            for following_number, following_line in lines[index + 1:]:
                if "|" not in following_line or not following_line.strip():
                    break
                table_or_title.add(following_number)
        if re.fullmatch(r" {0,3}(?:=+|-+)\s*", line) and index:
            table_or_title.update((number - 1, number))
    for number, line in lines:
        if number in table_or_title or not line.strip() or re.match(r"^\s*(?:#{1,6}\s|\||[-=]{3,}\s*$)", line):
            flush()
            continue
        if re.match(r"^\s*(?:[-*+]\s|\d+[.)]\s|\*\*)", line):
            flush()
        paragraph.append((number, line))
    flush()
    return findings
