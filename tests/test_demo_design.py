"""Check the demo site's design files against the code they describe and the rules their tasks set.

The design lives in `dev/demo-design/`. Later tasks plan the site from these files, so each
test here fails when a fact a design file names no longer holds in the code, or when a file
breaks a rule its task in the milestone guide sets.
"""

from __future__ import annotations

import re
import subprocess
import tomllib
import types
from collections.abc import Callable
from itertools import combinations
from math import cbrt, dist
from pathlib import Path
from typing import Any, Union, get_args, get_origin

import pytest
from pydantic import BaseModel

from deploydesk import schema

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
STORYBOARD = PROJECT_ROOT / "dev/demo-design/storyboard.toml"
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


def test_token_colour_pairs_meet_contrast() -> None:
    """Every listed pair meets its WCAG ratio, with matching automatic and explicit dark tokens."""

    problems = _contrast_problems(TOKENS.read_text(encoding="utf-8"))
    assert not problems, "Colour pairs below their contrast pass mark:\n" + "\n".join(problems)


def test_step_colours_stay_apart_for_colour_blind_readers() -> None:
    """All step pairs clear the brief's OKLab distance in both modes and every simulated vision."""

    problems = _step_colour_problems(_token_modes(TOKENS.read_text(encoding="utf-8")))
    assert not problems, "Step colours too close:\n" + "\n".join(problems)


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
