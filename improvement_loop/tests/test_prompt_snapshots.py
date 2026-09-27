"""Pin the loop-owned answer-meaning prompt without loading it in the agent gate."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from deploydesk import answer
from deploydesk.offline import chunk_summaries, judge
from improvement_loop import judge as loop_judge
from improvement_loop.tests.prompt_snapshot_cases import serialized_prompt_cases

SNAPSHOTS = Path(__file__).with_name("prompt_snapshots.jsonl")


def _assert_saved_prompts_match(actual: str) -> None:
    """Compare every byte of the loop prompt record with current output."""

    assert actual == SNAPSHOTS.read_text(encoding="utf-8")


def test_loop_prompt_matches_saved_text() -> None:
    """Keep the ordinary and marker prompts equal to the recorded file."""

    _assert_saved_prompts_match(serialized_prompt_cases())


def test_loop_prompt_snapshots_cover_every_marker() -> None:
    """Require the ordinary case and every marker used by prompt builders."""

    names = {
        json.loads(line)["case"]
        for line in SNAPSHOTS.read_text(encoding="utf-8").splitlines()
    }
    markers = set(
        answer.REVISION_BOUNDARY_MARKERS
        + judge.PROMPT_BOUNDARY_MARKERS
        + chunk_summaries.SUMMARY_PROMPT_MARKERS
    )
    assert names == {"loop.meaning/ordinary"} | {
        f"loop.meaning/marker_{marker}" for marker in markers
    }


def test_one_changed_loop_prompt_character_fails_snapshot_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Show that the loop's own gate detects one changed instruction character."""

    original = loop_judge._meaning_prompt

    def changed_prompt(*args: object, **kwargs: object) -> str:
        """Change one instruction character while keeping all inputs fixed."""

        return original(*args, **kwargs).replace("You are an independent", "you are an independent", 1)

    monkeypatch.setattr(loop_judge, "_meaning_prompt", changed_prompt)
    with pytest.raises(AssertionError):
        _assert_saved_prompts_match(serialized_prompt_cases())
