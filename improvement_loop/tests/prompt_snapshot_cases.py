"""Render fixed inputs through the loop-owned answer-meaning prompt builder."""

from __future__ import annotations

import json
from collections.abc import Iterator

from deploydesk import answer
from deploydesk.offline import chunk_summaries, judge
from deploydesk.schema import CaseResult
from improvement_loop import judge as loop_judge


def rendered_prompt_cases() -> Iterator[tuple[str, str]]:
    """Yield ordinary text and every marker used by current prompt builders."""

    # why: The loop currently escapes only judge markers. The other marker inputs
    # record unchanged bytes that a shared prompt renderer must preserve later.
    markers = sorted(set(
        answer.REVISION_BOUNDARY_MARKERS
        + judge.PROMPT_BOUNDARY_MARKERS
        + chunk_summaries.SUMMARY_PROMPT_MARKERS
    ))
    for name, value in (
        ("ordinary", "Sample billing detail"),
        *((f"marker_{marker}", marker) for marker in markers),
    ):
        # why: The builder reads these three fields; a full eval record would make
        # the prompt record depend on unrelated scoring and trace defaults.
        source = CaseResult.model_construct(
            case_id=f"{value} case",
            question=f"{value} question",
            answer_text=f"{value} answer",
        )
        yield f"loop.meaning/{name}", loop_judge._meaning_prompt(
            source, f"{value} reviewer requirement",
        )


def serialized_prompt_cases() -> str:
    """Return sorted JSONL of the loop prompt with unique case names."""

    case_rows = list(rendered_prompt_cases())
    cases = dict(case_rows)
    if len(cases) != len(case_rows):
        raise ValueError("loop prompt snapshot case names must be unique")
    return "".join(
        json.dumps({"case": name, "prompt": cases[name]}, ensure_ascii=False) + "\n"
        for name in sorted(cases)
    )
