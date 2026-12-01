"""Check the demo site's design files against the code they describe and the rules their tasks set.

The design lives in `dev/demo-design/`. Later tasks plan the site from these files, so each
test here fails when a fact a design file names no longer holds in the code, or when a file
breaks a rule its task in the milestone guide sets.
"""

from __future__ import annotations

import json
import re
import subprocess
import tomllib
import types
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import is_dataclass
from html.parser import HTMLParser
from itertools import combinations
from math import cbrt, dist
from pathlib import Path
from typing import Annotated, Any, Literal, Union, get_args, get_origin, get_type_hints

import pytest
from pydantic import BaseModel

from deploydesk import schema
from deploydesk.offline.demo_recording import DemoRecording
from tests.test_plain_language import _PATTERNS

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INVENTORY = PROJECT_ROOT / "dev/demo-design/inventory.md"
# A backticked model name with at least one lowercase letter, then dotted field names.
# `[]` after a field means each item of a list or dict. File names such as `README.md` don't match.
FIELD_PATH = re.compile(r"`([A-Z][A-Za-z]*[a-z][A-Za-z]*(?:\.[a-z_]+(?:\[\])?)+)`")
# why: The inventory exists to compare these three records; finding none of their fields means
# the pattern stopped matching, not that every field is fine.
COMPARED_MODELS = ("AnswerTrace", "SavedAnswer", "CaseResult")

RESEARCH = PROJECT_ROOT / "dev/demo-design/research.md"
SCREENSHOTS = "dev/demo-design/research/screenshots"
# why: Decision 2 in the milestone guide names the three kinds of site the research must cover.
RESEARCH_KINDS = ("explorable explanation", "product site", "AI explanation")
SCORE_COLUMNS = ("Motion explains", "Text reads", "Next step", "3D helps", "Phone",
                 "Reduced motion and keyboard")
# why: The rubric asks question 4 only of a site that uses 3D, so only that column may read n/a.
THREE_D_COLUMN = "3D helps"
# why: The milestone guide's research task asks for 10 to 15 sites, at least 2 of each kind;
# change it there first.
SITE_COUNTS = range(10, 16)
SITES_PER_KIND = 2
SCORE_HEADER = "| Site | Kind | Seen | " + " | ".join(SCORE_COLUMNS) + " |"
SITE_LINK = re.compile(r"\[[^\]]+\]\(https://[^)\s]+\)")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

TOKENS = PROJECT_ROOT / "dev/demo-design/tokens.css"
SITE = PROJECT_ROOT / "site"
SITE_TOKENS = SITE / "css/tokens.css"
# Each variation of the flat prototype has its own colours, in a token file of its own.
VARIATION_TOKENS = sorted((PROJECT_ROOT / "dev/demo-design/prototypes").glob("flat-*/tokens.css"))
TOKEN_FILES = [TOKENS, *VARIATION_TOKENS, SITE_TOKENS]
STORYBOARD = PROJECT_ROOT / "dev/demo-design/storyboard.toml"
STEP_EVENTS = PROJECT_ROOT / "dev/demo-design/step-events.toml"
WIREFRAMES = PROJECT_ROOT / "dev/demo-design/wireframes"
STEP_COLOURS = ("--plan", "--work", "--check", "--end")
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
PAIR_LINE = re.compile(
    r"pair(?: \((?P<mode>light|dark)\))?: (?P<foreground>--[\w-]+) on "
    r"(?P<background>--[\w-]+), (?P<minimum>\d+(?:\.\d+)?)"
)


def _schema_model(name: str) -> type[BaseModel] | None:
    """Return the Pydantic model that `schema.py` itself defines under this name, or None.

    A model `schema.py` only imports, such as `LLMUsage`, returns None: its fields live elsewhere.
    """

    candidate = getattr(schema, name, None)
    if (isinstance(candidate, type) and issubclass(candidate, BaseModel)
            and candidate.__module__ == schema.__name__):
        return candidate
    return None


def _held_model(annotation: Any) -> type[BaseModel] | None:
    """Return the one model a field holds, looking inside optional, list and dict types."""

    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation
    origin, args = get_origin(annotation), get_args(annotation)
    if origin in (Union, types.UnionType):
        held = {model for model in map(_held_model, args) if model is not None}
        return held.pop() if len(held) == 1 else None
    if origin is list and args:
        return _held_model(args[0])
    if origin is dict and len(args) == 2:
        return _held_model(args[1])
    return None


def _missing_field(path: str) -> str | None:
    """Return why a field path doesn't exist in `schema.py`, or None when every part exists.

    Args:
        path: A model name and field names joined by dots, such as
            `SavedAnswer.trace.tool_calls[].outcome`.

    Returns:
        One line naming the path and its first part that doesn't exist.
    """

    model_name, *fields = path.split(".")
    model = _schema_model(model_name)
    if model is None:
        return f"{path}: schema.py defines no model named {model_name}"
    for position, field in enumerate(fields):
        name = field.removesuffix("[]")
        info = model.model_fields.get(name)
        if info is None:
            return f"{path}: {model.__name__} has no field {name}"
        if position + 1 == len(fields):
            break
        held = _held_model(info.annotation)
        if held is None:
            return f"{path}: {model.__name__}.{name} holds no model with a field {fields[position + 1]}"
        model = held
    return None


def test_inventory_fields_exist_in_schema() -> None:
    """Every field the inventory names exists, so later tasks plan on fields DeployDesk saves."""

    paths = sorted(set(FIELD_PATH.findall(INVENTORY.read_text(encoding="utf-8"))))
    named = {path.split(".")[0] for path in paths}
    assert set(COMPARED_MODELS) <= named, (
        f"the inventory names no field of {sorted(set(COMPARED_MODELS) - named)}"
    )
    problems = [problem for path in paths if (problem := _missing_field(path)) is not None]
    assert not problems, "Fields the inventory names that schema.py lacks:\n" + "\n".join(problems)


def test_field_pattern_finds_model_fields_and_skips_file_names() -> None:
    """Find a field path inside prose, and skip file names, commands and bare model names."""

    text = ("`README.md`, `AGENTS.md`, `make check`, `Answer` and `LLMUsage.input_tokens` "
            "beside `SavedAnswer.trace.tool_calls[].outcome`.")
    assert FIELD_PATH.findall(text) == ["LLMUsage.input_tokens", "SavedAnswer.trace.tool_calls[].outcome"]


@pytest.mark.parametrize(
    ("path", "reason"),
    [
        ("AnswerTrace.final_decison", "AnswerTrace has no field final_decison"),
        ("SavedAnswer.trace.reviews[].verdcit", "AnswerReview has no field verdcit"),
        ("Chunk.text", "schema.py defines no model named Chunk"),
        ("LLMUsage.input_tokens", "schema.py defines no model named LLMUsage"),
        ("SavedAnswer.question.text", "SavedAnswer.question holds no model with a field text"),
    ],
)
def test_field_check_names_the_first_missing_part(path: str, reason: str) -> None:
    """Reject a misspelled field, a model from another file, and a field read from text.

    Args:
        path: A planted field path that must fail.
        reason: The part of the report that names what is missing.
    """

    problem = _missing_field(path)
    assert problem is not None, f"{path} should fail"
    assert reason in problem


class _ModelFromAnotherFile(BaseModel):
    """A model defined outside `schema.py`, as one `schema.py` might import."""

    text: str


def test_field_check_rejects_a_model_schema_only_imports(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a field of an imported model: its fields are defined in another file."""

    monkeypatch.setattr(schema, "ImportedModel", _ModelFromAnotherFile, raising=False)
    problem = _missing_field("ImportedModel.text")
    assert problem is not None, "a field of an imported model should fail"
    assert "schema.py defines no model named ImportedModel" in problem


@pytest.mark.parametrize(
    "path",
    [
        "SavedAnswer.trace.retrieval_steps[].hits[].text",
        "AnswerTrace.model_calls[].application_calls",
        "AnswerTrace.deficiency.kind",
        "CaseResult.wanted_chunk_ranks[].rank",
        "Answer.proposal_id",
    ],
)
def test_field_check_follows_lists_dicts_and_optional_fields(path: str) -> None:
    """Accept a field reached through a list, an optional dict's values, or an optional model.

    Args:
        path: A field path that exists in `schema.py`.
    """

    assert _missing_field(path) is None


def _score_rows(text: str) -> list[list[str]] | None:
    """Return the cells of each row in the research note's score table, or None without one."""

    lines = text.splitlines()
    if SCORE_HEADER not in lines:
        return None
    rows = []
    # why: The header is followed by the `| --- |` line, so the rows start two lines below it.
    for line in lines[lines.index(SCORE_HEADER) + 2:]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def _research_problems(text: str) -> list[str]:
    """Return each way the research note's score table breaks the research task's rules; empty when none do.

    Args:
        text: The research note, or a planted table in the same form.

    Returns:
        One line per problem, naming the site and the cell, or the count that is wrong.
    """

    rows = _score_rows(text)
    if rows is None:
        return [f"research.md has no score table with the header {SCORE_HEADER}"]
    problems = []
    for row in rows:
        if len(row) != 3 + len(SCORE_COLUMNS):
            problems.append(f"{row[0]}: {len(row)} cells, not {3 + len(SCORE_COLUMNS)}")
            continue
        site, kind, seen, *scores = row
        if not SITE_LINK.fullmatch(site):
            problems.append(f"{site}: no link to the site over https")
        if kind not in RESEARCH_KINDS:
            problems.append(f"{site}: kind {kind!r} is none of {RESEARCH_KINDS}")
        if not DATE.fullmatch(seen):
            problems.append(f"{site}: date seen {seen!r} isn't YYYY-MM-DD")
        for column, score in zip(SCORE_COLUMNS, scores, strict=True):
            allowed = {"1", "2", "3", "n/a"} if column == THREE_D_COLUMN else {"1", "2", "3"}
            if score not in allowed:
                problems.append(f"{site}: {column} is {score!r}, not one of {sorted(allowed)}")
    if len(rows) not in SITE_COUNTS:
        problems.append(f"sites: {len(rows)}, where the research task asks for {SITE_COUNTS[0]} to {SITE_COUNTS[-1]}")
    for kind in RESEARCH_KINDS:
        count = sum(1 for row in rows if len(row) > 1 and row[1] == kind)
        if count < SITES_PER_KIND:
            problems.append(f"{kind}: {count} sites, where the research task asks for at least {SITES_PER_KIND}")
    return problems


def test_research_scores_every_site_on_the_rubric() -> None:
    """The research note scores 10 to 15 linked sites, at least 2 of each kind, on every question."""

    problems = _research_problems(RESEARCH.read_text(encoding="utf-8"))
    assert not problems, "The research note's score table breaks the research task's rules:\n" + "\n".join(problems)


def _planted_table(rows: list[list[str]]) -> str:
    """Return a score table in the research note's form, holding the given rows."""

    lines = [SCORE_HEADER, "| " + " | ".join("---" for _ in range(3 + len(SCORE_COLUMNS))) + " |"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def _valid_rows() -> list[list[str]]:
    """Return 12 rows that pass every rule: 4 sites of each kind, one with no 3D."""

    rows = []
    for number in range(12):
        kind = RESEARCH_KINDS[number % len(RESEARCH_KINDS)]
        three_d = "n/a" if number == 0 else "2"
        rows.append([f"[Site {number}](https://example.org/{number})", kind, "2026-11-11",
                     "3", "2", "1", three_d, "3", "2"])
    return rows


def _set_cell(row: int, column: int, value: str) -> Callable[[list[list[str]]], None]:
    """Return a change that puts one value in one cell of the planted rows."""

    def change(rows: list[list[str]]) -> None:
        rows[row][column] = value

    return change


def _keep_rows(count: int) -> Callable[[list[list[str]]], None]:
    """Return a change that keeps only the first rows of the planted table."""

    def change(rows: list[list[str]]) -> None:
        del rows[count:]

    return change


def _one_product_site(rows: list[list[str]]) -> None:
    """Change every product site but one into an explorable explanation."""

    product_rows = [row for row in rows if row[1] == "product site"]
    for row in product_rows[1:]:
        row[1] = "explorable explanation"


def test_research_check_accepts_the_planted_valid_table() -> None:
    """The planted rows pass, so each failure below comes from its one change."""

    assert _research_problems(_planted_table(_valid_rows())) == []


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (_set_cell(1, 3, "4"), "Motion explains is '4'"),
        (_set_cell(1, 4, "n/a"), "Text reads is 'n/a'"),
        (_set_cell(1, 0, "Site 1"), "Site 1: no link to the site over https"),
        (_set_cell(1, 1, "blog"), "kind 'blog' is none of"),
        (_set_cell(1, 2, "11 Nov"), "date seen '11 Nov' isn't YYYY-MM-DD"),
        (_keep_rows(9), "sites: 9, where the research task asks for 10 to 15"),
        (_one_product_site, "product site: 1 sites, where the research task asks for at least 2"),
    ],
)
def test_research_check_names_each_broken_rule(
    change: Callable[[list[list[str]]], None], reason: str
) -> None:
    """Reject a score out of range, n/a outside the 3D column, a missing link, kind or date, and wrong counts.

    Args:
        change: One planted error, applied to rows that otherwise pass.
        reason: The part of the report that names it.
    """

    rows = _valid_rows()
    change(rows)
    problems = _research_problems(_planted_table(rows))
    assert any(reason in problem for problem in problems), problems


def test_research_check_needs_the_score_table() -> None:
    """Report a note whose table header changed, instead of passing with no rows read."""

    problems = _research_problems(_planted_table(_valid_rows()).replace("| Kind |", "| Type |"))
    assert problems == [f"research.md has no score table with the header {SCORE_HEADER}"]


def test_research_screenshots_stay_out_of_git() -> None:
    """Other sites' screenshots are ignored by Git, and none is tracked, because they aren't ours."""

    planted = f"{SCREENSHOTS}/example.png"
    ignored = subprocess.run(["git", "check-ignore", "-q", planted], cwd=PROJECT_ROOT, check=False)
    assert ignored.returncode == 0, f"Git doesn't ignore {planted}"
    tracked = subprocess.run(
        ["git", "ls-files", "--", SCREENSHOTS], cwd=PROJECT_ROOT, check=True,
        capture_output=True, text=True,
    ).stdout.split()
    assert not tracked, f"screenshots of other sites are tracked: {tracked}"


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


def _contrast_problems(css: str) -> list[str]:
    """Check every pair listed in CSS comments, returning its mode and ratio when below its pass mark."""

    modes = _token_modes(css)
    comments = "\n".join(re.findall(r"/\*(.*?)\*/", css, flags=re.DOTALL))
    lines = [line.strip().removeprefix("*").strip() for line in comments.splitlines()]
    pairs = [line for line in lines if line.startswith("pair")]
    assert pairs, "tokens.css lists no colour pairs"
    problems = []
    for line in pairs:
        pair = PAIR_LINE.fullmatch(line)
        assert pair is not None, f"unreadable colour pair: {line}"
        foreground, background = pair["foreground"], pair["background"]
        minimum = float(pair["minimum"])
        for mode, tokens in modes.items():
            if pair["mode"] and pair["mode"] != mode:
                continue
            luminances = [sum(channel * weight for channel, weight in zip(
                _linear_colour(name, tokens), LUMINANCE_WEIGHTS, strict=True
            )) for name in (foreground, background)]
            ratio = ((max(luminances) + CONTRAST_OFFSET)
                     / (min(luminances) + CONTRAST_OFFSET))
            if ratio < minimum:
                problems.append(f"{mode}: {foreground} on {background}: {ratio:.3f}:1 < {minimum:g}:1")
    return problems


def _multiply(matrix: Matrix, colour: Colour) -> Colour:
    """Multiply a matrix by a colour, one row at a time."""

    return tuple(sum(coefficient * channel for coefficient, channel in zip(row, colour, strict=True))
                 for row in matrix)


def _oklab(colour: Colour) -> Colour:
    """Convert a linear sRGB colour, or a clamped simulation of one, to OKLab."""

    return _multiply(LMS_TO_OKLAB, tuple(cbrt(channel) for channel in _multiply(LINEAR_RGB_TO_LMS, colour)))


def _step_colour_problems(modes: dict[str, dict[str, str]]) -> list[str]:
    """Return each step pair too close in OKLab, naming the mode, vision, tokens and distance."""

    problems = []
    visions = {"normal": None} | CVD_MATRICES
    for mode, tokens in modes.items():
        for vision, matrix in visions.items():
            colours = {}
            for name in STEP_COLOURS:
                linear = _linear_colour(name, tokens)
                if matrix is not None:
                    # why: a simulated colour can fall outside what a screen can show, so each channel
                    # is clamped to 0–1 before it is measured.
                    linear = tuple(max(0.0, min(1.0, channel)) for channel in _multiply(matrix, linear))
                colours[name] = _oklab(linear)
            for first, second in combinations(STEP_COLOURS, 2):
                distance = dist(colours[first], colours[second])
                if distance < MIN_STEP_DISTANCE:
                    problems.append(f"{mode}, {vision}: {first} and {second}: "
                                    f"distance {distance:.4f} < {MIN_STEP_DISTANCE}")
    return problems


def _token_file_id(file: Path) -> str:
    """Name a token file in a test's id by its folder, such as demo-design or flat-transit."""

    return "site" if file == SITE_TOKENS else file.parent.name


def _pair_lines(css: str) -> set[str]:
    """Return the colour-pair lines that a token file lists in its comments."""

    comments = "\n".join(re.findall(r"/\*(.*?)\*/", css, flags=re.DOTALL))
    lines = (line.strip().removeprefix("*").strip() for line in comments.splitlines())
    return {line for line in lines if line.startswith("pair")}


@pytest.mark.parametrize("tokens", TOKEN_FILES, ids=_token_file_id)
def test_token_colour_pairs_meet_contrast(tokens: Path) -> None:
    """Every listed pair meets its WCAG ratio, with matching automatic and explicit dark tokens."""

    problems = _contrast_problems(tokens.read_text(encoding="utf-8"))
    assert not problems, f"{tokens}: colour pairs below their contrast pass mark:\n" + "\n".join(problems)


@pytest.mark.parametrize("tokens", TOKEN_FILES, ids=_token_file_id)
def test_step_colours_stay_apart_for_colour_blind_readers(tokens: Path) -> None:
    """All step pairs clear the brief's OKLab distance in both modes and every simulated vision."""

    problems = _step_colour_problems(_token_modes(tokens.read_text(encoding="utf-8")))
    assert not problems, f"{tokens}: step colours too close:\n" + "\n".join(problems)


@pytest.mark.parametrize("tokens", VARIATION_TOKENS, ids=_token_file_id)
def test_variation_tokens_list_every_pair_of_the_shared_tokens(tokens: Path) -> None:
    """A variation is held to every colour pair that tokens.css lists; it may add pairs of its own."""

    missing = _pair_lines(TOKENS.read_text(encoding="utf-8")) - _pair_lines(tokens.read_text(encoding="utf-8"))
    assert not missing, f"{tokens}: colour pairs from tokens.css that this file leaves out:\n" + "\n".join(sorted(missing))


def test_pair_reader_finds_each_pair_line_and_nothing_else() -> None:
    """The pair reader returns the pair lines of a comment, with or without a mode, and skips prose."""

    css = _planted_tokens("--bg: #FFFFFF;", "--bg: #000000;",
                          "Ratios follow WCAG 2.\n * pair: --text on --bg, 4.5\n * pair (dark): --highlight on --bg, 4.5")
    assert _pair_lines(css) == {"pair: --text on --bg, 4.5", "pair (dark): --highlight on --bg, 4.5"}


def _planted_tokens(light: str, dark: str, pairs: str) -> str:
    """Return CSS with the given declarations and pair comments, and matching dark blocks."""

    return (f"/* {pairs} */\n:root {{ {light} }}\n"
            '@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { '
            f'{dark} }} }}\n:root[data-theme="dark"] {{ {dark} }}')


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_contrast_check_rejects_planted_faint_text_then_accepts_darker_text(mode: str) -> None:
    """Reject grey just below the text pass mark, and accept its nearest darker byte in either mode."""

    # why: WCAG gives these adjacent grey bytes on white ratios below and above 4.5:1.
    # Recompute those ratios before changing the planted colours or expected report.
    good = "--text: #767676; --bg: #FFFFFF;"
    bad = good.replace("#767676", "#777777")
    declarations = {"light": good, "dark": good}
    declarations[mode] = bad
    pairs = "pair: --text on --bg, 4.5"
    problems = _contrast_problems(_planted_tokens(**declarations, pairs=pairs))
    assert problems == [f"{mode}: --text on --bg: 4.478:1 < 4.5:1"]
    assert _contrast_problems(_planted_tokens(good, good, pairs)) == []


def test_contrast_check_observes_mode_specific_pairs_and_aliases() -> None:
    """Each highlight rule applies only in its named mode, including a colour reached through var()."""

    # why: Black and white reach WCAG's maximum contrast; reverse them to expose a wrong mode choice.
    css = _planted_tokens(
        "--text: #000000; --highlight: #FFFFFF; --bg: var(--highlight);",
        "--text: #FFFFFF; --highlight: #FFFFFF; --bg: #000000;",
        "pair (light): --text on --highlight, 4.5\npair (dark): --highlight on --bg, 4.5",
    )
    assert _contrast_problems(css) == []


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_step_colour_check_rejects_planted_orange_and_green(mode: str) -> None:
    """An orange and green pass in normal vision but fail under deuteranopia; restoring the tokens passes."""

    modes = _token_modes(TOKENS.read_text(encoding="utf-8"))
    # why: Re-measure this orange/green pair's normal and simulated OKLab distances before replacing it.
    modes[mode] |= {"--check": "#D08000", "--end": "#00A000"}
    problems = _step_colour_problems(modes)
    assert any(f"{mode}, deuteranopia: --check and --end: distance" in problem for problem in problems), problems
    assert not any(f"{mode}, normal: --check and --end:" in problem for problem in problems), problems
    assert _step_colour_problems(_token_modes(TOKENS.read_text(encoding="utf-8"))) == []


@pytest.mark.parametrize("vision", ["normal", *CVD_MATRICES])
def test_step_colour_check_names_identical_colours_in_every_vision(vision: str) -> None:
    """Identical step tokens fail every vision check and report which pair collapsed."""

    modes = _token_modes(TOKENS.read_text(encoding="utf-8"))
    modes["dark"]["--plan"] = modes["dark"]["--work"]
    problems = _step_colour_problems(modes)
    assert any(f"dark, {vision}: --plan and --work: distance 0.0000" in problem for problem in problems), problems


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda css: css.replace(':root[data-theme="dark"]', ":root[data-theme=night]"),
         "explicit dark: expected one token block"),
        (lambda css: css.replace("prefers-color-scheme: dark", "prefers-color-scheme: light"),
         "automatic dark: expected one token block"),
        (lambda css: css + ":root { --bg: #FFFFFF; }", "light: expected one token block"),
        (lambda css: css.replace("--bg: #000000;", ""), "token block is empty"),
        (lambda css: css.replace(':root[data-theme="dark"] { --bg: #000000;',
                                 ':root[data-theme="dark"] { --bg: #FFFFFF;'),
         "dark token blocks differ"),
    ],
)
def test_token_reader_rejects_missing_empty_duplicate_or_different_blocks(
    change: Callable[[str], str], reason: str,
) -> None:
    """Unreadable or mismatched token blocks fail before any colour checks can silently skip them."""

    css = _planted_tokens("--bg: #FFFFFF;", "--bg: #000000;", "")
    with pytest.raises(AssertionError, match=reason):
        _token_modes(change(css))


@pytest.mark.parametrize("pairs", ["", "pair: --text against --bg, 4.5"])
def test_contrast_check_requires_readable_pairs(pairs: str) -> None:
    """Missing pair comments and malformed pair lines fail instead of silently checking no colours."""

    css = _planted_tokens("--text: #000000; --bg: #FFFFFF;", "--bg: #FFFFFF;", pairs)
    with pytest.raises(AssertionError, match="lists no colour pairs|unreadable colour pair"):
        _contrast_problems(css)


@pytest.mark.parametrize(
    ("tokens", "reason"),
    [
        ({}, "missing colour token"),
        ({"--text": "var(--text)"}, "colour alias cycle"),
        ({"--text": "not-a-colour"}, "unsupported colour"),
    ],
)
def test_colour_reader_names_missing_cyclic_and_unsupported_values(
    tokens: dict[str, str], reason: str,
) -> None:
    """A colour that cannot be resolved fails clearly before either measurement uses it."""

    with pytest.raises(AssertionError, match=f"--text: {reason}"):
        _linear_colour("--text", tokens)


def _diagram_text(text: str) -> str:
    """Read a Mermaid line break as a space, joining any other whitespace too."""

    return " ".join(re.sub(r"<br\s*/?>", " ", text).split())


def _readme_diagram(readme: str) -> tuple[set[tuple[str, str]], set[tuple[str, str, str]]]:
    """Read the decision diagram's node names and arrow labels; fail if it is missing or empty."""

    blocks = [block for block in re.findall(r"```mermaid\n(.*?)\n```", readme, re.DOTALL)
              if re.search(r"^title: How DeployDesk decides, step by step$", block, re.MULTILINE)]
    # why: Only the titled diagram describes the loop; other README diagrams serve other purposes.
    assert len(blocks) == 1, "README must have one Mermaid diagram titled How DeployDesk decides, step by step"
    block, = blocks
    nodes = {
        (match["id"], _diagram_text(match["text"]))
        for match in re.finditer(
            r'^[ \t]*(?P<id>\w+)\(?\["(?P<text>[^"\n]+)"\]\)?[ \t]*$',
            block, re.MULTILINE,
        )
    }
    arrows = {
        (match["from"], match["to"], _diagram_text(match["label"] or ""))
        for match in re.finditer(
            r'^[ \t]*(?P<from>\w+)[ \t]+(?:'
            r'(?:-\.|--)[ \t]+"(?P<label>[^"\n]*)"[ \t]+(?:\.->|-->)'
            r'|-->)'  # why: The draft-to-check arrow has no label.
            r'[ \t]+(?P<to>\w+)[ \t]*$', block, re.MULTILINE,
        )
    }
    assert nodes, "README decision diagram has no readable nodes"
    assert arrows, "README decision diagram has no readable arrows"
    return nodes, arrows


def _readme_left_out(readme: str) -> list[str]:
    """Read leaf items under the left-out list, joining wrapped lines and dropping final punctuation."""

    _, marker, following = readme.partition("To stay readable, the picture leaves out:")
    assert marker, "README has no list of paths the picture leaves out"
    items = []
    parts: list[str] = []
    indentation = ""
    for line in following.splitlines():
        bullet = re.fullmatch(r"(?P<indent>[ \t]*)- (?P<text>.*)", line)
        if bullet:
            next_indentation = bullet["indent"]
            # why: An item followed by a deeper list is a heading, rather than a path to match.
            if parts and len(next_indentation) <= len(indentation):
                items.append(" ".join(parts).rstrip(".;:"))
            indentation = next_indentation
            parts = [bullet["text"].strip()]
        elif line.strip():
            if not line.startswith((" ", "\t")):
                break
            if parts:
                parts.append(line.strip())
    if parts:
        items.append(" ".join(parts).rstrip(".;:"))
    assert items, "README left-out list has no readable items"
    return items


def _storyboard_problems(storyboard: dict[str, Any], readme: str) -> list[str]:
    """Return every mismatch with the README and every broken example, naming the entries involved.

    Args:
        storyboard: Parsed TOML, either the design file or a copy with a planted error.
        readme: Markdown containing the titled diagram and its list of left-out paths.

    Returns:
        One message per missing entry, changed name or label, extra entry, or broken example link.
    """

    nodes, arrows = _readme_diagram(readme)
    steps = {(step["id"], step["name"]) for step in storyboard.get("step", [])}
    # why: Keep labels in the comparison so an extra arrow with the same endpoints cannot disappear.
    drawn = {(arrow["from"], arrow["to"], arrow["label"])
             for arrow in storyboard.get("arrow", [])}
    problems = []
    for node, text in sorted(nodes - steps):
        problems.append(f"node {node} ({text!r}): no storyboard step with this id and name")
    for node, text in sorted(steps - nodes):
        problems.append(f"step {node} ({text!r}): no README node with this id and name")
    for start, end, label in sorted(arrows - drawn):
        problems.append(f"arrow {start} -> {end} ({label!r}): no storyboard arrow with this label")
    for start, end, label in sorted(drawn - arrows):
        problems.append(f"arrow {start} -> {end} ({label!r}): no README arrow with this label")
    covered_paths = {path["readme"] for path in storyboard.get("path", [])}
    for item in _readme_left_out(readme):
        if item not in covered_paths:
            problems.append(f"left-out item {item!r}: no storyboard path")
    by_id = {arrow["id"]: arrow for arrow in storyboard.get("arrow", [])}
    for example in storyboard["example"]:
        previous = None
        for arrow_id in example["arrows"]:
            arrow = by_id.get(arrow_id)
            if arrow is None:
                problems.append(f"example {example['id']}: unknown arrow id {arrow_id!r}")
            elif previous is not None and arrow["from"] != previous["to"]:
                problems.append(
                    f"example {example['id']}: arrow {previous['id']} ends at {previous['to']}, "
                    f"but arrow {arrow_id} starts at {arrow['from']}"
                )
            previous = arrow
    return problems


def test_storyboard_covers_every_step_and_arrow() -> None:
    """The storyboard matches the README's diagram and left-out paths, and its examples join up."""

    storyboard = tomllib.loads(STORYBOARD.read_text(encoding="utf-8"))
    problems = _storyboard_problems(storyboard, (PROJECT_ROOT / "README.md").read_text(encoding="utf-8"))
    assert not problems, "Storyboard problems:\n" + "\n".join(problems)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda data: data["arrow"].remove(next(iter(data["arrow"]))),
         "arrow read -> plan ('A question'): no storyboard arrow with this label"),
        (lambda data: next(iter(data["example"]))["arrows"].append("unknown-arrow"),
         "example cited-answer-with-look-up: unknown arrow id 'unknown-arrow'"),
        (lambda data: data["step"].remove(next(iter(data["step"]))),
         "node read ('Read the question'): no storyboard step with this id and name"),
        (lambda data: next(iter(data["step"])).update(name="Changed name"),
         "step read ('Changed name'): no README node with this id and name"),
        (lambda data: data["step"].append({"id": "extra", "name": "Extra step"}),
         "step extra ('Extra step'): no README node with this id and name"),
        (lambda data: data["step"].insert(
            # why: Inserting before the correct entry exposes comparisons that silently keep only the last name.
            0, {"id": "read", "name": "Extra name"}),
         "step read ('Extra name'): no README node with this id and name"),
        (lambda data: next(iter(data["arrow"])).update(label="Changed label"),
         "arrow read -> plan ('Changed label'): no README arrow with this label"),
        (lambda data: data["arrow"].append(
            {"id": "extra", "from": "read", "to": "answer", "label": "Extra arrow"}),
         "arrow read -> answer ('Extra arrow'): no README arrow with this label"),
        (lambda data: data["arrow"].insert(
            # why: The wrong label must remain visible when a later arrow uses the same endpoints correctly.
            0, {"id": "extra", "from": "read", "to": "plan", "label": "Extra label"}),
         "arrow read -> plan ('Extra label'): no README arrow with this label"),
        (lambda data: data.update(path=[path for path in data["path"]
                                       if path["id"] != "no-time-left"]),
         'left-out item \'the decline when no time is left for a model call, which takes the arrow "Evidence still missing"\': no storyboard path'),
        (lambda data: next(iter(data["example"])).update(arrows=["read-plan", "draft-check"]),
         "example cited-answer-with-look-up: arrow read-plan ends at plan, but arrow draft-check starts at draft"),
    ],
)
def test_storyboard_check_names_each_planted_problem(
    change: Callable[[dict[str, Any]], None], reason: str,
) -> None:
    """Each planted change fails with the missing entry or the example and broken arrow named.

    Args:
        change: An error to plant in a fresh copy of the storyboard.
        reason: The message that must identify that error.
    """

    storyboard = tomllib.loads(STORYBOARD.read_text(encoding="utf-8"))
    change(storyboard)
    problems = _storyboard_problems(storyboard, (PROJECT_ROOT / "README.md").read_text(encoding="utf-8"))
    assert reason in problems, problems


def test_readme_left_out_reader_joins_lines_and_skips_list_headings() -> None:
    """Wrapped items match as whole sentences, and only leaves count even when several share a heading."""

    readme = """To stay readable, the picture leaves out:

- a path that wraps
  onto another line;
- the other questions that the first step hands off:
  - blank questions;
  - questions that ask for a tool
    DeployDesk doesn't have;
  - requests for a change hidden in encoded text.

## Next section
- unrelated item.
"""
    assert _readme_left_out(readme) == [
        "a path that wraps onto another line",
        "blank questions",
        "questions that ask for a tool DeployDesk doesn't have",
        "requests for a change hidden in encoded text",
    ]


@pytest.mark.parametrize(
    ("reader", "text", "reason"),
    [
        (_readme_diagram, "No diagram here.", "must have one Mermaid diagram titled"),
        (_readme_diagram,
         "```mermaid\ntitle: How DeployDesk decides, step by step\nread --> plan\n```\n"
         "```mermaid\ntitle: How DeployDesk decides, step by step\nread --> plan\n```",
         "must have one Mermaid diagram titled"),
        (_readme_diagram,
         "```mermaid\ntitle: How DeployDesk decides, step by step\nread --> plan\n```",
         "decision diagram has no readable nodes"),
        (_readme_diagram,
         '```mermaid\ntitle: How DeployDesk decides, step by step\nread["Read the question"]\n```',
         "decision diagram has no readable arrows"),
        (_readme_left_out, "No left-out list here.", "has no list of paths the picture leaves out"),
        (_readme_left_out, "To stay readable, the picture leaves out:\n\n## Next section",
         "left-out list has no readable items"),
    ],
)
def test_readme_readers_reject_missing_duplicate_or_empty_input(
    reader: Callable[[str], Any], text: str, reason: str,
) -> None:
    """A missing or unreadable source fails clearly instead of silently skipping part of the comparison.

    Args:
        reader: The diagram or left-out list reader to exercise.
        text: A README fragment that cannot supply the required records.
        reason: The diagnostic that must identify the missing source.
    """

    with pytest.raises(AssertionError, match=reason):
        reader(text)


def _missing_record_field(path: str, model: type[BaseModel] = schema.SavedAnswer) -> str | None:
    """Follow a dotted path through the fields a record declares, and say where it breaks.

    A list leads into its item type, and an optional field into the type it holds besides None.
    A dictionary can be entered only by one of the keys its Literal type names. Pydantic models
    and dataclasses declare the fields to follow. A path may end at a dictionary whose keys
    nothing declares, but can't continue into it.

    Returns:
        None when every name in the path exists; otherwise a message naming the path and the
        first name that doesn't.
    """

    annotation: Any = model
    for name in path.split("."):
        while get_origin(annotation) in (list, Union, types.UnionType):
            choices = tuple(arg for arg in get_args(annotation) if arg is not type(None))
            # why: a list or an optional field leads to one type. A choice of two types has no
            # single set of fields to follow, so the path fails instead of picking one.
            if len(choices) != 1:
                return f"{path}: cannot choose a field type for {name} from {annotation}"
            annotation, = choices
        if get_origin(annotation) is dict:
            keys, value = get_args(annotation)
            if get_origin(keys) is not Literal or name not in get_args(keys):
                return f"{path}: dictionary has no declared key {name}"
            annotation = value
        elif isinstance(annotation, type) and issubclass(annotation, BaseModel):
            field = annotation.model_fields.get(name)
            if field is None:
                return f"{path}: {annotation.__name__} has no field {name}"
            annotation = field.annotation
        elif isinstance(annotation, type) and is_dataclass(annotation):
            fields = get_type_hints(annotation)
            if name not in fields:
                return f"{path}: {annotation.__name__} has no field {name}"
            annotation = fields[name]
        else:
            return f"{path}: {annotation} has no field {name}"
    return None


def _step_event_problems(
    design: dict[str, Any], storyboard: dict[str, Any],
) -> list[str]:
    """Return messages for fields and entries that disagree with the event or saved records.

    Args:
        design: The parsed step-event design, or a copy with a planted mistake.
        storyboard: The parsed storyboard. Each step, arrow and left-out path needs one entry.
    """

    entries = [entry for table in ("field", "result", "carries") for entry in design.get(table, [])]
    paths = {path for entry in entries for source in ("saved", "rebuilt_from")
             for path in entry.get(source, [])}
    problems = [problem for path in sorted(paths)
                if (problem := _missing_record_field(path)) is not None]
    expected_steps = {step["id"] for step in storyboard["step"]}
    expected_arrows = {arrow["id"] for table in ("arrow", "path") for arrow in storyboard[table]}
    for table, key, expected, model in (
        ("result", "step", expected_steps, schema.StepFinishedEvent),
        ("carries", "arrow", expected_arrows, schema.ArrowTakenEvent),
    ):
        counts = Counter(entry[key] for entry in design.get(table, []))
        for entry_id in sorted(expected):
            # why: the player shows one result for each step and one tag for each arrow. With
            # none it has nothing to show, and with two it can't tell which one to show.
            if counts[entry_id] != 1:
                problems.append(f"{table} {key} {entry_id}: entries: {counts[entry_id]}; expected one")
        for entry_id in sorted(counts.keys() - expected):
            kind = "step" if table == "result" else "arrow or path"
            problems.append(f"{table} {key} {entry_id}: no storyboard {kind}")
        for entry in design.get(table, []):
            for path in entry.get("sent", []):
                if (problem := _missing_record_field(path, model)) is not None:
                    problems.append(f"{table} {key} {entry[key]}: {problem}")
    for table, key in (("event", "name"), ("field", "name"), ("result", "step"), ("carries", "arrow")):
        for entry in design.get(table, []):
            if "gaps" in entry:
                problems.append(f"{table} {key} {entry[key]}: remove gaps")
    scored = design["scored_eval_row"]
    if "gaps" in scored:
        problems.append("scored_eval_row: remove gaps")
    for source, names in (("same", scored["same"]), ("renamed", scored["renamed"])):
        for path in names:
            problem = _missing_record_field(path)
            if problem is not None:
                problems.append(f"scored_eval_row.{source}: {problem}")
    for source, names in (("same", scored["same"]), ("renamed", scored["renamed"].values())):
        for name in names:
            if name not in schema.CaseResult.model_fields:
                problems.append(f"scored_eval_row.{source}: CaseResult has no field {name}")
    for path in scored["lacks"]:
        problem = _missing_record_field(path)
        if problem is not None:
            problems.append(f"scored_eval_row.lacks: {problem}")
        if _missing_record_field(path, schema.CaseResult) is None:
            problems.append(f"scored_eval_row.lacks: CaseResult has field {path}")
    for table, key in (("field", "name"), ("result", "step"), ("carries", "arrow")):
        for entry in design.get(table, []):
            needs_flag = any(
                path == missing_path or path.startswith(f"{missing_path}.")
                for source in ("saved", "rebuilt_from") for path in entry.get(source, [])
                for missing_path in scored["lacks"]
            )
            if entry.get("eval_row_lacks", False) is not needs_flag:
                expected_flag = "true" if needs_flag else "false"
                problems.append(f"{table} {key} {entry[key]}: eval_row_lacks must be {expected_flag}")
    return problems


def test_step_event_design_matches_records_and_storyboard() -> None:
    """Require real event and saved fields, with one entry for each storyboard step and route."""

    draft = tomllib.loads(STEP_EVENTS.read_text(encoding="utf-8"))
    storyboard = tomllib.loads(STORYBOARD.read_text(encoding="utf-8"))
    problems = _step_event_problems(draft, storyboard)
    assert not problems, "Step-event problems:\n" + "\n".join(problems)


def _step_event_models(event_type: object) -> dict[str, type[BaseModel]]:
    if get_origin(event_type) is Annotated:
        event_type = get_args(event_type)[0]
    return {
        event: model
        for model in get_args(event_type)
        for event in get_args(model.model_fields["event"].annotation)
    }


def test_sent_step_event_fields_match_models() -> None:
    """Require each wire field on exactly the events the design lists for it."""

    design = tomllib.loads(STEP_EVENTS.read_text(encoding="utf-8"))
    sent = [field for field in design["field"] if field.get("sent") is True]
    assert len({field["name"] for field in sent}) == len(sent)
    assert all(not {"saved", "rebuilt_from", "rule"} & field.keys() for field in sent)
    models = _step_event_models(schema.StepEvent)
    assert Counter(event["name"] for event in design["event"]) == Counter(models.keys())
    events_by_field: dict[str, list[str]] = defaultdict(list)
    for event, model in models.items():
        for name, field in model.model_fields.items():
            events_by_field[field.serialization_alias or name].append(event)
    assert {field["name"]: sorted(field["events"]) for field in sent} == {
        name: sorted(events) for name, events in events_by_field.items()
    }


def test_recording_covers_saved_and_sent_step_event_paths() -> None:
    """Require every path the design uses to be available during replay."""

    design = tomllib.loads(STEP_EVENTS.read_text(encoding="utf-8"))
    (event_type,) = get_args(DemoRecording.model_fields["events"].annotation)
    models = _step_event_models(event_type)
    saved_paths = {
        path for table in ("field", "result", "carries") for entry in design[table]
        for path in entry.get("saved", [])
    }
    problems = [
        problem for path in sorted(saved_paths)
        if (problem := _missing_record_field(path, DemoRecording)) is not None
    ]
    for table, event in (("result", "step_finished"), ("carries", "arrow_taken")):
        assert event in models, f"DemoRecording.events has no {event} event"
        for entry in design[table]:
            for path in entry.get("sent", []):
                if (problem := _missing_record_field(path, models[event])) is not None:
                    problems.append(f"{event}: {problem}")
    wire_fields = {
        event: {field.serialization_alias or name for name, field in model.model_fields.items()}
        for event, model in models.items()
    }
    for field in design["field"]:
        if field.get("sent") is True:
            for event in field["events"]:
                if field["name"] not in wire_fields.get(event, set()):
                    problems.append(f"{event}: no field {field['name']} in DemoRecording.events")
    assert not problems, "Recording step-event paths:\n" + "\n".join(problems)


@pytest.mark.parametrize("table", ["field", "result", "carries"])
@pytest.mark.parametrize("source", ["saved", "rebuilt_from"])
def test_step_event_check_names_a_misspelled_field_in_each_source(table: str, source: str) -> None:
    """A misspelled field fails in each table and each kind of source, and the message names it."""

    draft = tomllib.loads(STEP_EVENTS.read_text(encoding="utf-8"))
    next(iter(draft[table])).setdefault(source, []).append("trace.retrieval_steps.hits.chunkid")
    problems = _step_event_problems(draft, tomllib.loads(STORYBOARD.read_text(encoding="utf-8")))
    assert "trace.retrieval_steps.hits.chunkid: RetrievedChunk has no field chunkid" in problems


@pytest.mark.parametrize(
    "path",
    [
        "case_id", "trace.retrieval_steps.hits.chunk_id", "trace.deficiency.kind",
        "trace.model_calls.draft.input_tokens", "trace.model_calls.repair.application_calls",
        "trace.model_calls.review.output_tokens", "usage.input_tokens",
        "trace.reviews.usage.output_tokens", "tool_evidence", "trace.tool_calls.args",
    ],
)
def test_record_field_reader_follows_lists_optional_values_keys_and_dataclasses(path: str) -> None:
    """Paths resolve through lists, optional fields, declared dictionary keys and the token-count
    dataclass, and a path may end at the look-up records."""

    assert _missing_record_field(path) is None


@pytest.mark.parametrize(
    ("path", "reason"),
    [
        ("questoin", "SavedAnswer has no field questoin"),
        ("trace.retrieval_steps.hits.chunkid", "RetrievedChunk has no field chunkid"),
        ("trace.deficiency.unknown", "Deficiency has no field unknown"),
        ("trace.model_calls.drafft.input_tokens", "dictionary has no declared key drafft"),
        ("trace.model_calls.input_tokens", "dictionary has no declared key input_tokens"),
        ("usage.input_toknes", "LLMUsage has no field input_toknes"),
        ("tool_evidence.plan", "dictionary has no declared key plan"),
        ("trace.tool_calls.args.plan", "dictionary has no declared key plan"),
        ("question.text", "has no field text"),
    ],
)
def test_record_field_reader_names_the_path_and_first_missing_name(path: str, reason: str) -> None:
    """Reject typos, unknown keys, and paths into values with no declared fields."""

    problem = _missing_record_field(path)
    assert problem is not None, f"{path} should fail"
    assert problem.startswith(f"{path}: ")
    assert reason in problem


def test_record_field_reader_rejects_a_choice_of_value_types() -> None:
    """A path through a union of value types must fail rather than choosing one arbitrarily."""

    class Record(BaseModel):
        """A planted record whose value has no single type to follow."""

        value: schema.Answer | str

    assert "cannot choose a field type for text" in (_missing_record_field("value.text", Record) or "")


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda data: data["result"].remove(next(iter(data["result"]))),
         "result step read: entries: 0; expected one"),
        (lambda data: data["result"].append(dict(next(iter(data["result"])))),
         "result step read: entries: 2; expected one"),
        (lambda data: data["result"].append({"step": "unknown"}),
         "result step unknown: no storyboard step"),
        (lambda data: data["carries"].remove(next(iter(data["carries"]))),
         "carries arrow read-plan: entries: 0; expected one"),
        (lambda data: data["carries"].append(dict(next(iter(data["carries"])))),
         "carries arrow read-plan: entries: 2; expected one"),
        (lambda data: data["carries"].append({"arrow": "unknown"}),
         "carries arrow unknown: no storyboard arrow or path"),
        (lambda data: data.update(carries=[entry for entry in data["carries"]
                                         if entry["arrow"] != "blank-question"]),
         "carries arrow blank-question: entries: 0; expected one"),
        (lambda data: data["scored_eval_row"]["same"].append("questoin"),
         "scored_eval_row.same: CaseResult has no field questoin"),
        (lambda data: data["scored_eval_row"]["renamed"].update({"answer.text": "answer_txt"}),
         "scored_eval_row.renamed: CaseResult has no field answer_txt"),
        (lambda data: data["scored_eval_row"]["renamed"].update(
            {"answer.txt": data["scored_eval_row"]["renamed"].pop("answer.text")}),
         "scored_eval_row.renamed: answer.txt: Answer has no field txt"),
        (lambda data: data["scored_eval_row"]["same"].append("answer_text"),
         "scored_eval_row.same: answer_text: SavedAnswer has no field answer_text"),
        (lambda data: next(entry for entry in data["result"] if entry["step"] == "account").pop("eval_row_lacks"),
         "result step account: eval_row_lacks must be true"),
        (lambda data: next(entry for entry in data["result"] if entry["step"] == "search").update(eval_row_lacks=True),
         "result step search: eval_row_lacks must be false"),
        *[
            (lambda data, table=table, key=key: data[table].append(
                {key: "planted", "rebuilt_from": ["tool_evidence"]}),
             f"{table} {key} planted: eval_row_lacks must be true")
            for table, key in (("field", "name"), ("result", "step"), ("carries", "arrow"))
        ],
        (lambda data: data["scored_eval_row"]["lacks"].append("answer"),
         "result step draft: eval_row_lacks must be true"),
        (lambda data: data.update(
            field=[*data["field"], {"name": "prefix-only", "saved": ["answer_provider"],
                                    "eval_row_lacks": True}],
            scored_eval_row=data["scored_eval_row"] | {"lacks": ["answer"]}),
         "field name prefix-only: eval_row_lacks must be false"),
        (lambda data: data["scored_eval_row"]["lacks"].append("answer.missing"),
         "scored_eval_row.lacks: answer.missing: Answer has no field missing"),
        (lambda data: data["scored_eval_row"]["lacks"].append("question"),
         "scored_eval_row.lacks: CaseResult has field question"),
        (lambda data: data["scored_eval_row"]["lacks"].append("trace.final_decision"),
         "scored_eval_row.lacks: CaseResult has field trace.final_decision"),
    ],
)
def test_step_event_check_names_each_planted_disagreement(
    change: Callable[[dict[str, Any]], None], reason: str,
) -> None:
    """Report a missing, repeated or unknown entry, a field that
    `[scored_eval_row]` names wrongly, and a wrong `eval_row_lacks` flag."""

    draft = tomllib.loads(STEP_EVENTS.read_text(encoding="utf-8"))
    change(draft)
    problems = _step_event_problems(draft, tomllib.loads(STORYBOARD.read_text(encoding="utf-8")))
    assert reason in problems, problems


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda design: design["event"][0].update(gaps=[]), "event name step_started: remove gaps"),
        (lambda design: design["field"][0].update(gaps=[]), "field name event: remove gaps"),
        (lambda design: design["result"][0].update(gaps=["old"]), "result step read: remove gaps"),
        (lambda design: design["carries"][0].update(gaps=[]), "carries arrow read-plan: remove gaps"),
        (lambda design: design["scored_eval_row"].update(gaps=[]), "scored_eval_row: remove gaps"),
        (lambda design: design["result"][0]["sent"].append("result.ticket_request.detail"),
         "result step read: result.ticket_request.detail: TicketRequestContent has no field detail"),
        (lambda design: design["carries"][0].update(sent=["result.review_on"]),
         "carries arrow read-plan: result.review_on: ArrowTakenEvent has no field result"),
    ],
)
def test_step_event_check_rejects_planted_gaps_and_unknown_sent_fields(
    change: Callable[[dict[str, Any]], None], reason: str,
) -> None:
    """Reject every gaps key and resolve each sent path through the event that carries it."""

    design = tomllib.loads(STEP_EVENTS.read_text(encoding="utf-8"))
    change(design)
    problems = _step_event_problems(design, tomllib.loads(STORYBOARD.read_text(encoding="utf-8")))
    assert reason in problems, problems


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


def _wireframe_style_problems(file: str, html: str) -> list[str]:
    """Name page styles that escape the shared stylesheet, allowing only custom properties inline."""

    markup = _WireframeMarkup()
    markup.feed(html)
    problems = []
    if markup.has_style:
        problems.append(f"{file}: has a <style> element")
    for style in markup.inline_styles:
        declarations = re.sub(r"/\*.*?\*/", "", style, flags=re.DOTALL).split(";")
        for declaration in filter(str.strip, declarations):
            name, colon, _ = declaration.partition(":")
            if not colon or not re.fullmatch(r"--[\w-]+", name.strip()):
                problems.append(f"{file}: inline style sets more than custom properties: {style!r}")
                break
    if not markup.links_shared_stylesheet:
        problems.append(f"{file}: does not link wireframes.css")
    return problems


def test_wireframes_use_no_width_media_query() -> None:
    """Every wireframe and the imported tokens let content decide when the layout wraps."""

    files = sorted(file for file in WIREFRAMES.rglob("*") if file.suffix in {".css", ".html"})
    assert files, "No wireframe HTML or CSS files found"
    problems = [problem for file in [*files, TOKENS]
                for problem in _width_media_problems(str(file), file.read_text(encoding="utf-8"))]
    assert not problems, "Width media queries:\n" + "\n".join(problems)


def test_wireframes_keep_layout_in_the_shared_stylesheet() -> None:
    """Every page links the shared stylesheet and leaves layout declarations there."""

    files = sorted(WIREFRAMES.rglob("*.html"))
    assert files, "No wireframe HTML files found"
    problems = [problem for file in files
                for problem in _wireframe_style_problems(str(file), file.read_text(encoding="utf-8"))]
    assert not problems, "Page styles outside the shared stylesheet:\n" + "\n".join(problems)


@pytest.mark.parametrize(
    ("file", "text", "query"),
    [
        ("planted.css", "@media (min-width: 40rem) { .box { display: block; } }", "(min-width: 40rem)"),
        ("planted.css", "@media (width >= 40rem) {}", "(width >= 40rem)"),
        ("planted.css", "@media (20rem < width < 40rem) {}", "(20rem < width < 40rem)"),
        ("planted.css", '@import "tokens.css" screen and (max-width: 40rem);', "screen and (max-width: 40rem)"),
        ("planted.css", "@import url('tokens.css') (min-device-width: 40rem);", "(min-device-width: 40rem)"),
        ("planted.css", "@media (device-width: 40rem) {}", "(device-width: 40rem)"),
        ("planted.css", "@media (max-device-width: 40rem) {}", "(max-device-width: 40rem)"),
        ("planted.html", '<link rel="stylesheet" href="wireframes.css" media="(width: 40rem)">', "(width: 40rem)"),
    ],
)
def test_width_media_check_names_each_planted_query(file: str, text: str, query: str) -> None:
    """Reject width features and ranges in every place a page can choose a stylesheet by width."""

    assert _width_media_problems(file, text) == [f"{file}: width media query {query!r}"]


@pytest.mark.parametrize(
    "text",
    [
        "@media (prefers-reduced-motion: reduce) {}",
        "@media (prefers-color-scheme: dark) {}",
        "@media print {}",
        '@import url("min-width.css") print;',
        '<link rel="stylesheet" href="wireframes.css" media="print">',
        "/* @media (min-width: 40rem) {} */",
    ],
)
def test_width_media_check_accepts_other_media_and_ignores_comments(text: str) -> None:
    """Motion, colour scheme and print queries pass, as do filenames and comments that mention width."""

    assert _width_media_problems("planted.html", text) == []


@pytest.mark.parametrize(
    ("html", "reason"),
    [
        ('<link rel="stylesheet" href="wireframes.css"><style>.box { width: 4rem; }</style>', "has a <style> element"),
        ('<link rel="stylesheet" href="wireframes.css"><div style="--space: 1rem; width: 4rem"></div>',
         "inline style sets more than custom properties"),
        ('<link rel="stylesheet" href="other.css">', "does not link wireframes.css"),
        ('<link rel="preload" href="wireframes.css">', "does not link wireframes.css"),
        ('<link rel="stylesheet" href="wireframes.css"><div style="--space"></div>',
         "inline style sets more than custom properties"),
    ],
)
def test_wireframe_style_check_names_each_planted_page_style(html: str, reason: str) -> None:
    """Inline rules, non-custom declarations and missing stylesheet links all identify the page."""

    problems = _wireframe_style_problems("planted.html", html)
    assert any(problem.startswith("planted.html: ") and reason in problem for problem in problems), problems


def test_wireframe_style_check_accepts_custom_properties() -> None:
    """A page can select primitive settings with custom properties and use the shared stylesheet."""

    html = '<link rel="stylesheet" href="./wireframes.css"><div style="--space: var(--s2); --measure: 60ch;"></div>'
    assert _wireframe_style_problems("planted.html", html) == []


# The four ways a page can name code. A deep dive is written for a reader who doesn't write code.
CODE_MENTIONS = {
    "backtick": r"`",
    "file name": r"\b[\w-]+\.[A-Za-z]+(?!\w)",
    "decision-record number": r"\bADR(?:-|\s+)\d+\b",
    "word joined by underscores": r"\b[^\W_]+(?:_[^\W_]+)+\b",
}
# The attributes that hold a picture's text alternative, or other words a visitor can meet.
TEXT_ATTRIBUTES = ("alt", "aria-label", "title", "placeholder")
# In a deep dive's data file, code names sit under these keys, and the page never prints them.
CODE_NAME_KEYS = ("ids", "source")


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

    That is the text between tags, and the attributes in `TEXT_ATTRIBUTES`. The contents of
    `script` and `style` elements are left out: a visitor never reads them.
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
        self.lines[line - 1] += [" ".join(value.split()) for name, value in attrs
                                 if name in TEXT_ATTRIBUTES and value]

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


def _data_code_problems(file: str, value: Any) -> list[str]:
    """Return each code mention among the strings of a parsed JSON value.

    Strings under a key in `CODE_NAME_KEYS` are left out. Each problem names the file, the
    kind, the matched text, and the start of the string that holds it.
    """

    if isinstance(value, dict):
        return [problem for key, item in value.items() if key not in CODE_NAME_KEYS
                for problem in _data_code_problems(file, item)]
    if isinstance(value, list):
        return [problem for item in value for problem in _data_code_problems(file, item)]
    if not isinstance(value, str):
        return []
    return [f"{file}: {kind} {match.group()!r} in {value[:40]!r}"
            for kind, pattern in CODE_MENTIONS.items() for match in re.finditer(pattern, value)]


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


def _site_deep_dive_code_problems(site: Path) -> list[str]:
    """Return each code mention on the deep dives of a site folder, with its page and line.

    The deep dives are the pages that `_site_deep_dives` returns. Each is read as a
    visitor meets it: its text, and the attributes in `TEXT_ATTRIBUTES`. Its `data-`
    attributes, scripts and styles are left out. A `data-chunk` attribute holds a chunk's id,
    and a `data-history` attribute a field of the history file. A visitor meets neither. A
    page is named by its path from the folder that holds `site`.
    """

    return [
        problem
        for page in _site_deep_dives(site)
        for problem in _deep_dive_code_problems(
            page.relative_to(site.parent).as_posix(), _page_text(page.read_text(encoding="utf-8")),
        )
    ]


def test_deep_dive_names_no_code() -> None:
    """Every deep-dive page names no code; failures identify the page and line.

    A Markdown page is read as it is written. A web page is read as a visitor meets it: its
    text, its pictures' text alternatives, and the words its script takes from a data file
    beside it. The site's own deep dives are read the same way, without a data file: the
    pages under `site/steps/`, whose scripts take their data from `site/data/`, and the prompt
    loop's page, `site/prompt-loop/index.html`.
    """

    design = PROJECT_ROOT / "dev/demo-design"
    # why: Discover deep-dive pages by name and folder, so the ten later pages join this
    # check without adding their names to a list in code.
    pages = sorted(design.rglob("*deep-dive*.md"))
    assert pages, "No deep-dive Markdown pages found"
    web_pages = sorted((design / "deep-dive").rglob("*.html"))
    assert web_pages, "No deep-dive web pages found"
    problems = [
        problem
        for page in pages
        for problem in _deep_dive_code_problems(
            str(page.relative_to(PROJECT_ROOT)), page.read_text(encoding="utf-8"),
        )
    ]
    for page in web_pages:
        problems += _deep_dive_code_problems(
            str(page.relative_to(PROJECT_ROOT)), _page_text(page.read_text(encoding="utf-8")),
        )
        for data in sorted(page.parent.glob("*.json")):
            problems += _data_code_problems(
                str(data.relative_to(PROJECT_ROOT)), json.loads(data.read_text(encoding="utf-8")),
            )
    for folder in DEEP_DIVE_FOLDERS:
        assert sorted((SITE / folder).rglob("index.html")), f"No deep dive found under site/{folder}/"
    problems += _site_deep_dive_code_problems(SITE)
    assert not problems, "Code mentions in deep dives:\n" + "\n".join(problems)


def _site_word_problems(file: str, html: str) -> list[str]:
    """Return code mentions and each listed word that a visitor could read."""
    text = _page_text(html)
    problems = _deep_dive_code_problems(file, text)
    for _, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            problems.append(f"{file}:{line}: listed word {' '.join(match.group().split())!r}")
    return problems


def test_site_pages_use_the_readers_words() -> None:
    """Check every page's text, including labels and text alternatives."""
    problems = [
        problem for page in sorted(SITE.rglob("*.html"))
        for problem in _site_word_problems(page.relative_to(SITE).as_posix(), page.read_text())
    ]
    assert not problems, "\n".join(problems)


def test_site_word_check_reads_labels_and_phrases_across_lines() -> None:
    """A filename in an image's label and a wrapped phrase count as words a reader can meet."""
    html = ('<!-- ADR-0018 -->\n'
            '<svg role="img" aria-label="From search.py"></svg>\n'
            '<p>Fail\nclosed.</p>')
    assert _site_word_problems("page.html", html) == [
        "page.html:2: file name 'search.py'",
        "page.html:3: listed word 'Fail closed'",
    ]


@pytest.mark.parametrize(
    ("plant", "kind"),
    [
        ("`", "backtick"),
        ("retrieve.py", "file name"),
        ("refunds-policy.md", "file name"),
        ("ADR-0018", "decision-record number"),
        ("ADR 18", "decision-record number"),
        ("chunk_id", "word joined by underscores"),
    ],
)
def test_deep_dive_code_check_names_each_plant(plant: str, kind: str) -> None:
    """Each forbidden form reports its kind and exact text on the planted line."""

    assert _deep_dive_code_problems("page.md", f"Plain first line.\nSee {plant} here.\n") == [
        f"page.md:2: {kind} {plant!r}",
    ]


def test_deep_dive_code_check_accepts_plain_text() -> None:
    """Ordinary policy prose, including numbers and punctuation, has no code mentions."""

    assert _deep_dive_code_problems(
        "page.md", "DeployDesk finds policy chunks.\nRefunds: 14 days, fewer than 25 tickets.\n",
    ) == []


def test_page_text_keeps_words_and_text_alternatives_on_their_lines() -> None:
    """A page's text and its text alternatives stay on their source lines; code doesn't count.

    Two elements on one line are read with a space between them, so "ends." and "Next" don't
    join into something that looks like a file name.
    """

    html = (
        "<title>Search the policies</title>\n"
        "<style>.box { color: red; }</style><p>It ends.</p><p>Next</p>\n"
        '<svg role="img" aria-label="A page with\n'
        'a note."><text>32</text></svg>\n'
        '<script src="page.js">const file = "retrieve.py";</script>\n'
        '<img alt="A pile of pages." title="The pile"><a href="corpus.html">Corpus</a>\n'
    )
    assert [line.strip() for line in _page_text(html).splitlines()] == [
        "Search the policies",
        "It ends. Next",
        "A page with a note.",
        "32",
        "",
        "A pile of pages. The pile Corpus",
    ]
    assert _deep_dive_code_problems("page.html", _page_text(html)) == []


@pytest.mark.parametrize(
    ("line", "html"),
    [
        (2, "<p>Plain first line.</p>\n<p>See retrieve.py here.</p>\n"),
        (3, '<p>Plain.</p>\n<figure>\n<svg role="img" aria-label="Drawn by retrieve.py."></svg>\n</figure>\n'),
        (1, '<template><span data-field="summary">From retrieve.py</span></template>\n'),
    ],
)
def test_page_text_check_names_a_planted_file_name(line: int, html: str) -> None:
    """A file name in a page's text, in a text alternative or in a template is reported."""

    assert _deep_dive_code_problems("page.html", _page_text(html)) == [
        f"page.html:{line}: file name 'retrieve.py'",
    ]


def test_deep_dive_code_check_names_a_file_on_a_planted_site_page(tmp_path: Path) -> None:
    """A file name in a site deep dive's text or text alternative is reported. A chunk's id in
    a `data-` attribute, and a file name in a script or a style, are not."""

    page = tmp_path / "site/steps/planted/index.html"
    page.parent.mkdir(parents=True)
    page.write_text(
        "<title>A planted deep dive</title>\n"
        '<script src="/js/search.js">const file = "retrieve.py";</script><style>.box::after { content: "page.css"; }</style>\n'
        '<ol><li data-chunk="refunds-policy.md::chunk-0">Who can get a refund.</li></ol>\n'
        "<p>The step is in retrieve.py.</p>\n"
        '<svg role="img" aria-label="Drawn from rankings.json."></svg>\n',
        encoding="utf-8",
    )
    assert _site_deep_dive_code_problems(tmp_path / "site") == [
        "site/steps/planted/index.html:4: file name 'retrieve.py'",
        "site/steps/planted/index.html:5: file name 'rankings.json'",
    ]


def test_deep_dive_code_check_reads_a_planted_prompt_loop_page(tmp_path: Path) -> None:
    """A question's id, a file name and a decision record's number on the prompt loop's page
    are reported. A question's id in a `data-history` attribute is not, and nor is a page in
    a folder that holds no deep dives."""

    page = tmp_path / "site/prompt-loop/index.html"
    page.parent.mkdir(parents=True)
    page.write_text(
        "<title>A planted prompt loop page</title>\n"
        '<p>Passes: <b data-history="26:targets.fresh_14.after">3</b> of 3.</p>\n'
        "<p>The one failed question tool_signed_order failed again.</p>\n"
        '<svg role="img" aria-label="Rows of history.jsonl, as ADR-0043 asks."></svg>\n',
        encoding="utf-8",
    )
    other = tmp_path / "site/policies/index.html"
    other.parent.mkdir(parents=True)
    other.write_text("<p>Read from policies.json.</p>\n", encoding="utf-8")
    assert _site_deep_dives(tmp_path / "site") == [page]
    assert _site_deep_dive_code_problems(tmp_path / "site") == [
        "site/prompt-loop/index.html:3: word joined by underscores 'tool_signed_order'",
        "site/prompt-loop/index.html:4: file name 'history.jsonl'",
        "site/prompt-loop/index.html:4: decision-record number 'ADR-0043'",
    ]


def test_data_check_reads_every_string_outside_the_code_name_keys() -> None:
    """A code name in a data file's words is reported; the ids and the source are skipped."""

    data = {
        "source": {"results_file": "run-live.jsonl"},
        "shown": {"question": "Is a refund available?"},
        "candidates": [
            {"ids": {"chunk": "refunds-policy.md::chunk-0"}, "shown": {"summary": "From chunk_id here."}},
            {"ids": {"document": "invoices.md"}, "shown": {"title": "Invoices", "chunk": 2}},
        ],
    }
    assert _data_code_problems("rankings.json", data) == [
        "rankings.json: word joined by underscores 'chunk_id' in 'From chunk_id here.'",
    ]
    data["candidates"][1]["document"] = "invoices.md"
    assert _data_code_problems("rankings.json", data)[1:] == [
        "rankings.json: file name 'invoices.md' in 'invoices.md'",
    ]
