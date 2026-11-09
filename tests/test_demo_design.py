"""Check the demo site's design files against the code they describe.

The design lives in `dev/demo-design/`. Later tasks plan the site from these files, so each
test here fails when a fact a design file names no longer holds in the code.
"""

from __future__ import annotations

import re
import types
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
