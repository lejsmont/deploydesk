"""Render fixed inputs through every current application prompt builder.

The saved outputs live in ``prompt_snapshots.jsonl``. Keep the inputs here when
moving prompt text so the same calls can prove that the move changed no bytes.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from types import SimpleNamespace
from uuid import UUID

from deploydesk import answer, prompting, reviewer
from deploydesk.offline import chunk_summaries, judge
from deploydesk.retrieve import Chunk
from deploydesk.schema import Answer, CaseResult, Citation, JudgeCaseResult, SavedAnswer
from deploydesk.tools import ToolResult
from prompt_loop import group, propose


def _answer_inputs(value: str) -> tuple[str, list[Chunk], list[ToolResult], Answer, str]:
    """Return a question, retrieved text, account fact, first draft, and critique."""

    doc_id = f"{value} document"
    chunk_id = f"{value} chunk"
    chunk = Chunk(doc_id=doc_id, chunk_id=chunk_id, text=f"{value} policy text", score=1)
    tool = ToolResult(
        name=f"{value} lookup",
        args={"invoice_id": f"{value} invoice"},
        data={"note": f"{value} account fact"},
    )
    draft = Answer(
        text=f"{value} first answer",
        citations=[Citation(doc_id=doc_id, chunk_id=chunk_id)],
        confidence=1,
        needs_escalation=False,
    )
    return f"{value} question", [chunk], [tool], draft, f"{value} review observation"


def _judge_inputs(value: str) -> tuple[CaseResult, dict[str, tuple[str, str]], list[dict[str, str]]]:
    """Return stored case fields, retrieved text, and resolved account evidence."""

    # why: The builder reads these saved fields only; constructing a full eval run would
    # make prompt snapshots depend on unrelated trace and scoring defaults.
    chunk_id = f"{value} retrieved chunk"
    source = CaseResult.model_construct(
        case_id=f"{value} case",
        question=f"{value} question",
        answer_text=f"{value} answer",
        needs_escalation=False,
        retrieved_chunk_ids=[chunk_id],
        citations=[Citation(doc_id=f"{value} document", chunk_id=chunk_id)],
        trace=SimpleNamespace(tool_calls=[SimpleNamespace(
            name=f"{value} lookup", args={"invoice_id": f"{value} invoice"}, outcome="ok",
        )]),
    )
    return source, {chunk_id: (f"{value} document", f"{value} policy text")}, [
        {"note": f"{value} account fact"},
    ]


def _two_answer_items(value: str) -> tuple[str, list[Chunk], list[ToolResult], Answer, str]:
    """Return a cited and uncited chunk with two distinct account look-ups."""

    question, chunks, tools, draft, critique = _answer_inputs(value)
    chunks.append(Chunk(
        doc_id=f"{value} second document",
        chunk_id=f"{value} second chunk",
        text=f"{value} second policy text",
        score=1,
    ))
    tools.append(ToolResult(
        name=f"{value} second lookup",
        args={"invoice_id": f"{value} second invoice"},
        data={"note": f"{value} second account fact"},
    ))
    return question, chunks, tools, draft, critique


def _two_judge_items(
    value: str,
) -> tuple[CaseResult, dict[str, tuple[str, str]], list[dict[str, str]]]:
    """Return two retrieved chunks and tool calls, citing only the first chunk."""

    source, chunks_by_id, tool_evidence = _judge_inputs(value)
    second_id = f"{value} second retrieved chunk"
    source.retrieved_chunk_ids.append(second_id)
    chunks_by_id[second_id] = (f"{value} second document", f"{value} second policy text")
    source.trace.tool_calls.append(SimpleNamespace(
        name=f"{value} second lookup",
        args={"invoice_id": f"{value} second invoice"},
        outcome="ok",
    ))
    tool_evidence.append({"note": f"{value} second account fact"})
    return source, chunks_by_id, tool_evidence


def _proposer_inputs(value: str) -> tuple:
    """Return a fixed real failure, current prompt file and rejected edit for proposer snapshots."""
    item = group.Group(id="snapshot-group", kind="missed handoff", topic=value, failures=[0])
    failure = group.Failure(answer_index=0, question_id="snapshot-id", kinds=["missed handoff"],
                            prompt_files=["answer_draft.txt"])
    saved = SavedAnswer.model_construct(question=value, answer=Answer(text=value, citations=[Citation(doc_id=value, chunk_id=value)],
        confidence=1, needs_escalation=False), tool_evidence=[{"note": value}],
        trace=SimpleNamespace(retrieval_steps=[SimpleNamespace(hits=[SimpleNamespace(
            doc_id=value, chunk_id=value, rank=1, text=value)])]))
    judges = {0: JudgeCaseResult.model_construct(judge_needs_escalation=True, reason=value)}
    texts = {"answer_draft.txt": value}
    rows = [dict(kind="baseline", file="answer_draft.txt", text=value),
            dict(kind="suggested", change_id="change-0001", file="answer_draft.txt", old_text=value,
                 new_text=value + " edit", targets=["snapshot-id"], reason=value),
            dict(kind="fix_decision", change_id="change-0001", approved=False, reason=value)]
    return item, [failure], [saved], judges, texts, rows, {"q1": "snapshot-id"}


def rendered_prompt_cases() -> Iterator[tuple[str, str]]:
    """Yield each builder's ordinary, marker, and absent-section prompt text."""

    ordinary = "Sample billing detail"
    reason = "The response is not valid JSON."
    answer_inputs = _answer_inputs(ordinary)
    judge_inputs = _judge_inputs(ordinary)
    draft_prompt = answer._build_prompt(*answer_inputs[:3])
    revise_prompt = answer._build_revise_prompt(*answer_inputs)
    judge_prompt = judge._build_prompt(
        judge_inputs[0], chunks_by_id=judge_inputs[1], tool_evidence=judge_inputs[2],
    )
    yield "answer.draft/ordinary", draft_prompt
    yield "answer.revision/ordinary", revise_prompt
    yield "answer.repair/ordinary", answer._retry_prompt(draft_prompt, ordinary, reason)
    yield "answer.repair/revision", answer._retry_prompt(revise_prompt, ordinary, reason)
    yield "reviewer/ordinary", reviewer._build_prompt(*answer_inputs[:4])
    # why: Both prompts that take a draft get one with a ticket request id. The revision prompt
    # must leave the id out. The answer-review prompt still shows it, and its snapshot records that.
    draft_with_proposal = answer_inputs[3].model_copy(update={
        "proposal_id": UUID("00000000-0000-0000-0000-000000000001"),
    })
    proposed_revision = answer._build_revise_prompt(
        answer_inputs[0], answer_inputs[1], answer_inputs[2], draft_with_proposal,
        answer_inputs[4],
    )
    yield "answer.revision/proposal", proposed_revision
    yield "answer.repair/revision_proposal", answer._retry_prompt(proposed_revision, ordinary, reason)
    yield "reviewer/proposal", reviewer._build_prompt(*answer_inputs[:3], draft_with_proposal)
    yield "judge/ordinary", judge_prompt
    yield "judge.repair/ordinary", judge._retry_prompt(judge_prompt, ordinary)
    yield "judge.repair/cut_off", judge._retry_prompt(judge_prompt, ordinary, reply_cut_off=True)
    proposer_prompt = propose._build_prompt(*_proposer_inputs(ordinary))
    yield "proposer/ordinary", proposer_prompt
    yield "proposer.repair/ordinary", propose._retry_prompt(proposer_prompt, ordinary)
    yield "proposer.repair/cut_off", propose._retry_prompt(proposer_prompt, "")
    yield "summary/ordinary", chunk_summaries._summary_prompt(document=ordinary, chunk=ordinary)

    question, chunks, tools, draft, critique = _two_answer_items(ordinary)
    two_item_draft = answer._build_prompt(question, chunks, tools)
    two_item_revision = answer._build_revise_prompt(question, chunks, tools, draft, critique)
    yield "answer.draft/two_items", two_item_draft
    yield "answer.revision/two_items", two_item_revision
    yield "answer.repair/two_items", answer._retry_prompt(two_item_draft, ordinary, reason)
    yield "answer.repair/revision_two_items", answer._retry_prompt(two_item_revision, ordinary, reason)
    yield "reviewer/two_items", reviewer._build_prompt(question, chunks, tools, draft)

    source, chunks_by_id, tool_evidence = _two_judge_items(ordinary)
    two_item_judge = judge._build_prompt(
        source, chunks_by_id=chunks_by_id, tool_evidence=tool_evidence,
    )
    yield "judge/two_items", two_item_judge
    yield "judge.repair/two_items", judge._retry_prompt(two_item_judge, ordinary)

    escalated_source, chunks_by_id, tool_evidence = _judge_inputs(ordinary)
    escalated_source.needs_escalation = True
    escalated_judge = judge._build_prompt(
        escalated_source, chunks_by_id=chunks_by_id, tool_evidence=tool_evidence,
    )
    yield "judge/needs_escalation", escalated_judge
    yield "judge.repair/needs_escalation", judge._retry_prompt(escalated_judge, ordinary)

    # why: Empty retrieved and tool sections take separate formatting branches.
    for section, chunks, tools in (
        ("no_chunks", [], answer_inputs[2]),
        ("no_tools", answer_inputs[1], []),
        ("no_chunks_or_tools", [], []),
    ):
        base = answer._build_prompt(ordinary, chunks, tools)
        revised = answer._build_revise_prompt(ordinary, chunks, tools, answer_inputs[3], ordinary)
        yield f"answer.draft/{section}", base
        yield f"answer.revision/{section}", revised
        yield f"answer.repair/{section}", answer._retry_prompt(base, ordinary, reason)
        yield f"answer.repair/revision_{section}", answer._retry_prompt(revised, ordinary, reason)
        yield f"reviewer/{section}", reviewer._build_prompt(ordinary, chunks, tools, answer_inputs[3])

    for section in ("no_chunks", "no_tool_calls", "no_tool_evidence", "no_evidence"):
        source, chunks_by_id, tool_evidence = _judge_inputs(ordinary)
        if section in {"no_chunks", "no_evidence"}:
            source.retrieved_chunk_ids = []
            chunks_by_id = {}
        if section in {"no_tool_calls", "no_evidence"}:
            source.trace.tool_calls = []
        if section in {"no_tool_evidence", "no_evidence"}:
            tool_evidence = []
        judged = judge._build_prompt(
            source, chunks_by_id=chunks_by_id, tool_evidence=tool_evidence,
        )
        yield f"judge/{section}", judged
        yield f"judge.repair/{section}", judge._retry_prompt(judged, ordinary)

    # why: Every free-text input receives each marker, including nested ids and tool data.
    # Comparing whole outputs catches a single field that stops escaping its marker.
    markers = sorted(set(
        answer.REVISION_BOUNDARY_MARKERS
        + judge.PROMPT_BOUNDARY_MARKERS
        + chunk_summaries.SUMMARY_PROMPT_MARKERS
        + prompting.PROMPT_MARKERS["proposer_repair"]
    ))
    for marker in markers:
        question, chunks, tools, draft, critique = _answer_inputs(marker)
        source, chunks_by_id, tool_evidence = _judge_inputs(marker)
        base = answer._build_prompt(question, chunks, tools)
        revised = answer._build_revise_prompt(question, chunks, tools, draft, critique)
        judged = judge._build_prompt(source, chunks_by_id=chunks_by_id, tool_evidence=tool_evidence)
        proposer_prompt = propose._build_prompt(*_proposer_inputs(marker))
        yield f"proposer/marker_{marker}", proposer_prompt
        yield f"proposer.repair/marker_{marker}", propose._retry_prompt(proposer_prompt, marker)
        yield f"answer.draft/marker_{marker}", base
        yield f"answer.revision/marker_{marker}", revised
        yield f"answer.repair/marker_{marker}", answer._retry_prompt(base, marker, marker)
        yield f"answer.repair/revision_marker_{marker}", answer._retry_prompt(revised, marker, marker)
        yield f"reviewer/marker_{marker}", reviewer._build_prompt(question, chunks, tools, draft)
        yield f"judge/marker_{marker}", judged
        yield f"judge.repair/marker_{marker}", judge._retry_prompt(judged, marker)
        yield f"summary/marker_{marker}", chunk_summaries._summary_prompt(
            document=marker, chunk=marker,
        )


def serialized_prompt_cases() -> str:
    """Return sorted JSONL with exact rendered prompt strings and case names."""

    case_rows = list(rendered_prompt_cases())
    cases = dict(case_rows)
    if len(cases) != len(case_rows):
        raise ValueError("prompt snapshot case names must be unique")
    return "".join(
        json.dumps({"case": name, "prompt": cases[name]}, ensure_ascii=False) + "\n"
        for name in sorted(cases)
    )
