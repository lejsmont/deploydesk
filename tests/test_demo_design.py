"""Check the demo site's design files against the code they describe and the rules their tasks set.

The design lives in `dev/demo-design/`. Later tasks plan the site from these files, so each
test here fails when a fact a design file names no longer holds in the code, or when a file
breaks a rule its task in the milestone guide sets.
"""

from __future__ import annotations

import re
import subprocess
import types
from collections.abc import Callable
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
