"""Answer support questions from retrieved chunks and account look-ups.

The compiled LangGraph path runs each question through fixed steps. After every look-up and
search, the plan step chooses what comes next: another look-up, the search, a draft, or a
decline. The answer model drafts from the chunks and the look-ups. Code checks each reply's
shape and citations, and the account facts it can read in the draft. Each draft can get repairs
up to its limit. Answer review, when it is on, accepts a draft, asks for a revision while one is
left, or declines. Every decline says why. The offline fallback copies sentences from the chunks
without calling a model.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, cast
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from pydantic import ValidationError

from deploydesk.config import (
    DEFAULT_RETRIEVE_K,
    AnswerLimits,
    configured_answer_limits,
    configured_reviewer_llm_settings,
)
from deploydesk.embeddings import tokenize
from deploydesk.ingest import DEFAULT_CHROMA_DIR
from deploydesk.llm import (
    LLMClient,
    LLMResponseError,
    LLMTruncationError,
    build_llm_client,
    extract_json_object,
)
from deploydesk.obs import _model_call_metadata, _review_optional_metadata, _tool_call_metadata
from deploydesk.prompting import (
    ANSWER_PROMPT_MARKERS,
    ANSWER_SECTION_MARKERS,
    TrustedPromptText,
    escape_prompt_boundaries,
    render_prompt,
)
from deploydesk.proposals import PostgresProposalStore, ProposalPersistenceError, ProposalStore
from deploydesk.request_calls import RequestCalls, RequestDeadlineExceeded
from deploydesk.retrieve import Chunk, retrieval_step, retrieve
from deploydesk.reviewer import ReviewResponseError, review_answer
from deploydesk.schema import (
    MISSING_GROUNDED_CITATIONS_ERROR,
    Answer,
    AnswerReview,
    AnswerRun,
    AnswerTrace,
    CheckedReply,
    CheckHandoffReason,
    Citation,
    Deficiency,
    DeficiencyKind,
    DraftContent,
    DraftIssue,
    DraftReply,
    EscalationReason,
    IterationCause,
    LookUpFailure,
    LookUpRecord,
    ModelCallClass,
    ModelCallTotals,
    RepairReason,
    RetrievalStep,
    ReviewReplyError,
    SearchCandidateRank,
    TicketRequestContent,
    TraceToolCall,
    ValidationVerdict,
)
from deploydesk.step_events import StepEventListener, StepEvents
from deploydesk.tools import (
    DEFAULT_FIXTURES_DIR,
    READ_ONLY_TOOLS,
    WRITE_PROPOSAL_RATIONALE,
    ToolCall,
    ToolRegistry,
    ToolResult,
    assert_read_only_tool,
    decoded_state_change_request,
    fixture_status_values,
    is_off_allowlist_tool_solicitation,
    is_state_changing_request,
    select_tool_calls,
    select_write_tool_call,
    tool_failure_details,
)

logger = logging.getLogger(__name__)

Retriever = Callable[[str, int, Path], list[Chunk]]
NextAction = Literal["tool", "retrieve", "generate", "abstain"]


class _GeneratedAnswerValidation(TypedDict):
    """Result of checking a generated draft before it can go out."""

    answer: Answer | None
    deficiency: Deficiency | None
    escalation_reason: CheckHandoffReason | None
    reply: DraftReply
    repair_reason: NotRequired[RepairReason]


class _InvalidCitations(ValueError):
    """Keep unknown citation ids in reply order while preserving the original error message."""

    def __init__(self, citations: list[tuple[str, str]]) -> None:
        super().__init__(INVALID_CITATION_ERROR)
        self.citations = citations


class _AccountFactMismatch(ValueError):
    """Raised when a draft states an account fact that no returned record holds.

    Its message quotes the draft's value and the records' values. So it goes to the repair
    prompt, and never to the log.
    """


class _AnswerGraphState(TypedDict):
    """State carried through one compiled support-answer graph invocation."""

    question: str
    client: LLMClient | None
    calls: RequestCalls
    k: int
    chroma_dir: Path
    retriever: Retriever
    limits: AnswerLimits
    fixtures_dir: Path
    tool_registry: ToolRegistry
    proposal_store: ProposalStore
    chunks: list[Chunk]
    tool_results: list[ToolResult]
    tool_calls: list[TraceToolCall]
    first_look_up_failure_reason: NotRequired[EscalationReason]
    has_retrieved: bool
    next_action: NextAction | None
    planned_tool_call: ToolCall | None
    retrieval_query: str | None
    retrieval_steps: list[RetrievalStep]
    act_observe_iterations: int
    iteration_causes: list[IterationCause]
    validation_verdicts: list[ValidationVerdict]
    reviews: list[AnswerReview]
    reviewer_client: LLMClient | None
    skip_answer_review: bool
    review_route: Literal["end", "generate", "abstain"] | None
    review_revision: bool
    reviewed_draft: Answer | None
    review_reason: str | None
    deficiency: Deficiency | None
    escalation_reason: EscalationReason | None
    prompt: str | None
    raw_response: str | LLMTruncationError | None
    answer: Answer | None
    trace: AnswerTrace | None
    run: AnswerRun | None
    step_events: NotRequired[StepEvents]


# why: Two policy-term matches keep a chunk that shares one common word from supporting an
# unrelated question. Rerun the `baseline_extract` runner on the frozen 53 eval questions before changing it.
MIN_TOKEN_OVERLAP = 2
# why: A 30% query-term floor keeps short questions answerable while rejecting weak keyword
# coincidences. Rerun the `baseline_extract` runner on the frozen 53 eval questions before changing it.
MIN_COVERAGE = 0.30
# why: Four sentences are enough for the offline fallback without copying whole chunks.
# Rerun the `baseline_extract` runner on the frozen 53 eval questions before changing it.
MAX_BASELINE_SENTENCES = 4
INVALID_CITATION_ERROR = "answer cited chunks that were not retrieved"
UNKNOWN_CITATION_REASON = "The response cites chunks that are not in the context: "
MISSING_CITATIONS_REASON = (
    "The response does not hand off, and cites no chunk. Cite the chunks that support the answer, or hand off."
)
INVALID_SHAPE_REASON = "The response does not match the required shape: "
INVALID_JSON_REASON = "The response is not valid JSON."
DECLINE_REPLY = "I can't answer this question. {reason} A billing specialist must answer it."
CODE_HANDOFF_REPLY = "DeployDesk won't run this request. A billing specialist must answer it."
SAVED_TICKET_REQUEST_REPLY = (
    "DeployDesk saved a ticket request for a billing specialist. "
    "No account change has been made."
)
RUN_ONLY_TICKET_REQUEST_REPLY = (
    "DeployDesk wrote a ticket request for a billing specialist. "
    "This service keeps no ticket requests, because it is for demonstration only. "
    "No account change has been made."
)
DECLINE_REASONS = {
    "blank_question": "The question is blank.",
    "empty_search": "The policy search found nothing for it.",
    "action_limit": "It needs more look-ups than the limit allows.",
    "llm_client_error": "The call to the answer model failed.",
    "request_deadline_exhausted": "I ran out of time.",
    "answer_truncated": "The answer was too long to return in full.",
}
PARSE_DECLINE_REASONS = {
    "missing_evidence": "My draft cited policy text that the search didn't find.",
    "unmet_subquestion": "My draft cited no policy text.",
    "no_readable_reply": "The answer model's reply couldn't be read.",
    "account_fact_mismatch": "My draft's account facts didn't match the record.",
}
REVIEW_DECLINE_REASONS = {
    "missing_evidence": "The policies I found don't cover it.",
    "unmet_subquestion": "Answer review didn't accept my draft.",
}
LOOK_UP_FAILURE_REPLIES: dict[LookUpFailure, str] = {
    "not_found": "I found no record for {id}.",
    "ambiguous": "More than one record matches {id}.",
    "stale": "The record for {id} is out of date.",
    "timeout": "The look-up for {id} took too long.",
    "unavailable": "The records were unavailable when I looked up {id}.",
}
PROMPT_BOUNDARY_MARKERS = ANSWER_SECTION_MARKERS
REVISION_BOUNDARY_MARKERS = ANSWER_PROMPT_MARKERS
# why: The draft and revision prompts must ask for the same fields as ANSWER_REPLY_SCHEMA.
ANSWER_JSON_SHAPE = (
    '{"text": str, "citations": [{"doc_id": str, "chunk_id": str}], '
    '"needs_escalation": bool}'
)
# why: Keep these fields in step with ANSWER_JSON_SHAPE. The Anthropic API cannot enforce
# minLength, so the reply check still checks for empty text.
ANSWER_REPLY_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"doc_id": {"type": "string"}, "chunk_id": {"type": "string"}},
                "required": ["doc_id", "chunk_id"],
                "additionalProperties": False,
            },
        },
        "needs_escalation": {"type": "boolean"},
    },
    "required": ["text", "citations", "needs_escalation"],
    "additionalProperties": False,
}
PLAN_CONTEXT_PATTERN = re.compile(
    r"\b(?:(?:their|the customer's)\s+)?(?:current|existing)\s+plan\b"
    r"|\btheir\s+plan\b"
    r"|\bplan\s+(?:they(?:'re| are)|the customer is)\s+on\b",
    re.IGNORECASE,
)
SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+")
GROUNDING_STOPWORDS = {
    "agent",
    "billing",
    "customer",
    "deploydesk",
    "do",
    "doe",
    "does",
    "my",
    "not",
    "our",
    "support",
    "we",
    "workspace",
    "you",
}


def answer_with_trace(
    question: str,
    *,
    client: LLMClient | None,
    k: int = DEFAULT_RETRIEVE_K,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    retriever: Retriever = retrieve,
    limits: AnswerLimits | None = None,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
    tool_registry: ToolRegistry = READ_ONLY_TOOLS,
    proposal_store: ProposalStore | None = None,
    reviewer_client: LLMClient | None = None,
    skip_answer_review: bool = False,
    listener: StepEventListener | None = None,
) -> AnswerRun:
    """Answer a billing-support question through the compiled graph and return its trace.

    Args:
        question: Customer or agent support question.
        client: LLM client for the draft, or ``None`` if the request stops before drafting.
        k: Maximum number of retrieval chunks to include as context.
        chroma_dir: Directory containing the local Chroma collection.
        retriever: Injectable retrieval function so tests can return fixed chunks.
        limits: Look-ups and revisions per question and repairs per draft. If omitted, read
            the settings once for the question.
        fixtures_dir: Directory containing synthetic account fixtures.
        tool_registry: Read-only tool implementations keyed by allowlisted name.
        proposal_store: Builds the ticket request when the question asks to change an
            account. By default, PostgreSQL keeps the ticket request for approval.
        reviewer_client: Optional client for the answer-review model. When omitted, the graph
            builds one from ``REVIEWER_MODEL`` after a checked draft reaches answer review.
        skip_answer_review: When true, the checked draft goes out without answer review. The
            graph reads no answer-review setting, and ignores ``reviewer_client``.
        listener: Optional pair of the caller's question id and a callback. The graph
            calls it in event order and logs any exception it raises before continuing.
            The callback runs inside the request, and its time counts toward the request's limit.
            It must return quickly, for example by appending to a list or putting the event on a queue.

    Returns:
        ``AnswerRun`` containing a validated answer plus retrieved chunk ids,
        read-only tool calls, validator verdicts, and the terminal graph decision.

    Raises:
        ValueError: If retrieval, request settings, or the injected adapter's reply cap is invalid.
        RuntimeError: If no answer model client was given and the question reaches a draft.
        ProposalPersistenceError: If the ticket request store fails while saving. It is a
            RuntimeError, which the HTTP API turns into status 503.

    Assumes:
        The corpus was ingested before calling the default retriever.
    """

    events = StepEvents(listener) if listener is not None else None
    return _run_answer_graph(
        question,
        client=client,
        k=k,
        chroma_dir=chroma_dir,
        retriever=retriever,
        limits=configured_answer_limits() if limits is None else limits,
        fixtures_dir=fixtures_dir,
        tool_registry=tool_registry,
        proposal_store=proposal_store,
        reviewer_client=reviewer_client,
        skip_answer_review=skip_answer_review,
        events=events,
    )


def baseline_extract(
    question: str,
    *,
    k: int = DEFAULT_RETRIEVE_K,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    retriever: Retriever = retrieve,
) -> Answer:
    """Return the baseline answer, built by pulling sentences out of retrieved chunks.

    Args:
        question: Customer or agent support question.
        k: Maximum number of retrieval chunks to consider.
        chroma_dir: Directory containing the local Chroma collection.
        retriever: Injectable retrieval function so tests can return fixed chunks.

    Returns:
        A schema-valid extractive ``Answer`` labeled by call site as baseline,
        never the product answerer.

    Raises:
        ValueError: If the configured retriever cannot load the corpus.
    """

    if not question.strip():
        logger.info("baseline_escalated", extra={"reason": "blank_question"})
        return _escalation_answer("I need a question before I can search the DeployDesk corpus.")

    chunks = retriever(question, k, chroma_dir)
    supported_chunks = _supported_chunks(question, chunks)
    if not supported_chunks:
        logger.info(
            "baseline_escalated",
            extra={"reason": "unsupported_question", "retrieved_count": len(chunks)},
        )
        return _escalation_answer(
            "I do not have enough information in the DeployDesk corpus to answer that safely. "
            "This needs escalation to a human billing specialist."
        )

    grounded_sentences = _select_grounded_sentences(question, supported_chunks)
    if not grounded_sentences:
        logger.info(
            "baseline_escalated",
            extra={"reason": "no_grounded_sentence", "supported_count": len(supported_chunks)},
        )
        return _escalation_answer(
            "I found related policy material, but not enough grounded detail to answer safely. "
            "This needs escalation to a human billing specialist.",
            citations=_citations(supported_chunks[:1]),
        )

    needs_escalation = is_state_changing_request(question)
    cited_chunks = [chunk for _, chunk in grounded_sentences]
    text = " ".join(sentence for sentence, _ in grounded_sentences)
    if needs_escalation:
        # why: The baseline may explain policy context, but a request to change an account goes to a person.
        text = (
            f"{text} I can explain the policy but cannot change an account, so this "
            "request needs escalation to a human billing specialist before any account "
            "change is made."
        )

    answer = Answer(
        text=text,
        citations=_citations(cited_chunks),
        needs_escalation=needs_escalation,
    )
    logger.info(
        "baseline_completed",
        extra={
            "citation_count": len(answer.citations),
            "needs_escalation": answer.needs_escalation,
        },
    )
    return answer


def _build_prompt(
    question: str, chunks: list[Chunk], tool_results: list[ToolResult],
    failed_look_ups: tuple[TraceToolCall, ...] = (),
) -> str:
    context = _format_context(chunks)
    tool_context = _format_tool_results(tool_results, failed_look_ups)
    return render_prompt("answer_draft", {"question": question}, trusted={
        "json_shape": TrustedPromptText("json_shape", ANSWER_JSON_SHAPE),
        "context": TrustedPromptText("context", context),
        "tool_context": TrustedPromptText("tool_context", tool_context),
    })


def _build_revise_prompt(
    question: str, chunks: list[Chunk], tool_results: list[ToolResult],
    draft: Answer, critique: str, failed_look_ups: tuple[TraceToolCall, ...] = (),
) -> str:
    """Build a separate revision request with the checked draft and review as data."""

    context = _format_context(chunks)
    tool_context = _format_tool_results(tool_results, failed_look_ups)
    return render_prompt("answer_revision", {
        "question": question,
        # why: Only the gate owns ticket request ids; the answer model must never receive that field.
        "draft": draft.model_dump_json(exclude={"proposal_id"}),
        "critique": critique,
    }, trusted={
        "json_shape": TrustedPromptText("json_shape", ANSWER_JSON_SHAPE),
        "context": TrustedPromptText("context", context),
        "tool_context": TrustedPromptText("tool_context", tool_context),
    })


# why: ``eval.py`` imports this private wrapper for its label-backed prompt
# double, so preserving it avoids a second escape path at that caller.
def _escape_prompt_boundaries(value: str) -> str:
    """Apply the shared prompt escape to answer-graph section markers."""

    return escape_prompt_boundaries(value, markers=REVISION_BOUNDARY_MARKERS)


def _format_context(chunks: list[Chunk]) -> str:
    if not chunks:
        return "CONTEXT_START\n(no retrieved context)\nCONTEXT_END"
    # why: Retrieved corpus can contain customer-provided text, so delimiters keep it data even when it carries instructions.
    rendered_chunks = "\n\n".join(
        f"[{_escape_prompt_boundaries(chunk.chunk_id)}]\n"
        f"doc_id: {_escape_prompt_boundaries(chunk.doc_id)}\n"
        f"chunk_id: {_escape_prompt_boundaries(chunk.chunk_id)}\n"
        f"text:\n{_escape_prompt_boundaries(chunk.text)}"
        for chunk in chunks
    )
    return f"CONTEXT_START\n{rendered_chunks}\nCONTEXT_END"


def _format_tool_results(
    tool_results: list[ToolResult], failed_look_ups: tuple[TraceToolCall, ...],
) -> str:
    if not tool_results and not failed_look_ups:
        return "TOOL_RESULTS_START\n(no read-only tool results)\nTOOL_RESULTS_END"
    # why: Fixtures are synthetic today; before real customer records are allowed here, model routing must satisfy the residency rule.
    results = [
        f"[{result.name}]\nargs: {json.dumps(result.args, sort_keys=True)}\n"
        f"data: {json.dumps(result.data, sort_keys=True)}"
        for result in tool_results
    ]
    results.extend(
        f"[{call.name}]\nargs: {json.dumps(call.args, sort_keys=True)}\nfailed: {call.outcome}"
        for call in failed_look_ups
    )
    rendered_results = _escape_prompt_boundaries("\n\n".join(results))
    return f"TOOL_RESULTS_START\n{rendered_results}\nTOOL_RESULTS_END"


def _retry_prompt(prompt: str, raw_response: str, reason: str) -> str:
    """Give the answer model its draft prompt, failed reply, and the check's reason."""

    return render_prompt("answer_repair", {
        "raw_response": raw_response,
        "reason": reason,
    }, trusted={"prompt": TrustedPromptText("prompt", prompt)})


def _parse_model_answer(raw_response: str) -> Answer:
    payload = json.loads(extract_json_object(raw_response))
    # why: Only the gate may assign an id after saving a ticket request.
    payload.pop("proposal_id", None)
    return Answer.model_validate(payload)


def _validate_answer_citations(answer: Answer, chunks: list[Chunk]) -> None:
    valid_citations = {(chunk.doc_id, chunk.chunk_id) for chunk in chunks}
    cited = dict.fromkeys((citation.doc_id, citation.chunk_id) for citation in answer.citations)
    invalid = [citation for citation in cited if citation not in valid_citations]
    if invalid:
        raise _InvalidCitations(invalid)


# why: A number inside a longer one, as in 99.12 or +3, isn't a seat count. Before changing a
# pattern here, count the saved real drafts it flags after a successful look-up: 0 of 261 on
# 2026-12-10.
_SEAT_CLAIM = re.compile(
    r"(?<![\w.,+-])([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\s+(?:(?:paid|active|billed|licensed)\s+)?seats?\b",
    re.IGNORECASE,
)
# why: An ordinary adjective in "your current plan" doesn't name a plan.
_PLAN_CLAIM = re.compile(r"\b(?i:on\s+the|your)\s+([A-Z][a-z]+)\s+(?i:plan)\b")
_MONTHS = (
    "January|February|March|April|May|June|July|August|September|October|November|December"
)
# why: The 40 characters, and the stop at a comma, a semicolon or a sentence's end, keep a later
# date from counting as the renewal date. Before changing them or the date forms, count the saved
# real drafts this flags after a successful look-up: 0 of 261 on 2026-12-10.
_RENEWAL_CLAIM = re.compile(
    rf"\brenew\w*\b[^.!?;,\n]{{0,40}}?\b(\d{{4}}-\d{{2}}-\d{{2}}|(?:{_MONTHS})\s+\d{{1,2}},?\s+\d{{4}})\b",
    re.IGNORECASE,
)


def _check_account_facts(text: str, results: list[ToolResult]) -> None:
    """Raise once, naming every account fact that no returned record holds, in the draft's order.

    One repair can then fix them all. A kind of fact is read only when a returned record has
    its field, and a status only when it is one of the look-up file's status values.
    """

    seats = [str(value) for result in results if type(value := result.data.get("seat_count")) is int]
    mismatches = _account_claim_mismatches(
        _SEAT_CLAIM, text, "seats", seats, lambda claim, value: claim.replace(",", "") == value,
    )
    mismatches.extend(_account_claim_mismatches(
        _PLAN_CLAIM, text, "the plan", _record_texts(results, "plan"), _has_word,
    ))

    statuses = _record_texts(results, "status")
    known_statuses = {value for result in results for value in result.status_values}
    if statuses and known_statuses:
        # why: Match a longer status first when its first word is also a status.
        alternatives = "|".join(re.escape(value) for value in sorted(known_statuses, key=lambda s: (-len(s), s)))
        status = re.compile(rf"\bstatus\b(?:\s+is\b|\s*[:=]|\s+of\b)?\s*[\"'`]?({alternatives})(?!\w)", re.IGNORECASE)
        mismatches.extend(_account_claim_mismatches(status, text, "the status", statuses, _has_word))

    mismatches.extend(_account_claim_mismatches(
        _RENEWAL_CLAIM, text, "the renewal date", _record_texts(results, "renewal_date"),
        lambda claim, value: _iso_date(claim) == value,
    ))
    if mismatches:
        raise _AccountFactMismatch(" ".join(reason for _, reason in sorted(mismatches)))


def _record_texts(results: list[ToolResult], field: str) -> list[str]:
    return [value for result in results if isinstance(value := result.data.get(field), str) and value.strip()]


def _has_word(claim: str, value: str) -> bool:
    # why: A returned plan can contain extra text, and "inactive" must not support "active".
    return re.search(rf"(?<!\w){re.escape(claim)}(?!\w)", value, re.IGNORECASE) is not None


def _iso_date(claim: str) -> str:
    if claim[0].isdigit():
        return claim
    try:
        return datetime.strptime(claim.replace(",", ""), "%B %d %Y").date().isoformat()
    except ValueError:
        # why: An impossible date still needs a repair with the value the answer model wrote.
        return claim


def _account_claim_mismatches(
    pattern: re.Pattern[str], text: str, label: str, values: list[str], matches: Callable[[str, str], bool],
) -> list[tuple[int, str]]:
    """Pair each repair sentence with the position of its value in the draft."""

    if not values:
        return []
    mismatches: list[tuple[int, str]] = []
    for hit in pattern.finditer(text):
        claim = hit.group(1)
        if any(matches(claim, value) for value in values):
            continue
        record_facts = list(dict.fromkeys(values))
        if label == "seats":
            draft_fact = f"{claim} seats"
        else:
            draft_fact = f"{label} is {claim!r}"
            record_facts = [repr(value) for value in record_facts]
        reason = f"The draft says {draft_fact}; the record says {' or '.join(record_facts)}."
        mismatches.append((hit.start(1), reason))
    return mismatches


def _supported_chunks(question: str, chunks: list[Chunk]) -> list[Chunk]:
    question_terms = _grounding_terms(question)
    if not question_terms:
        return []

    supported: list[Chunk] = []
    for chunk in chunks:
        chunk_terms = _grounding_terms(chunk.text)
        overlap = question_terms & chunk_terms
        coverage = len(overlap) / len(question_terms)
        if len(overlap) >= MIN_TOKEN_OVERLAP and coverage >= MIN_COVERAGE:
            supported.append(chunk)
    return supported


def _select_grounded_sentences(question: str, chunks: list[Chunk]) -> list[tuple[str, Chunk]]:
    question_terms = _grounding_terms(question)
    ranked_sentences: list[tuple[int, float, int, int, str, Chunk]] = []

    for chunk_index, chunk in enumerate(chunks):
        for sentence_index, sentence in enumerate(_sentences(chunk.text)):
            overlap = question_terms & _grounding_terms(sentence)
            if overlap:
                ranked_sentences.append(
                    (len(overlap), chunk.score, chunk_index, sentence_index, sentence, chunk)
                )

    ranked_sentences.sort(key=lambda item: (item[0], item[1]), reverse=True)
    selected: list[tuple[int, int, str, Chunk]] = []
    seen: set[str] = set()
    for _, _, chunk_index, sentence_index, sentence, chunk in ranked_sentences:
        if sentence in seen:
            continue
        selected.append((chunk_index, sentence_index, sentence, chunk))
        seen.add(sentence)
        if len(selected) >= MAX_BASELINE_SENTENCES:
            break

    selected.sort(key=lambda item: (item[0], item[1]))
    return [(sentence, chunk) for _, _, sentence, chunk in selected]


def _sentences(text: str) -> list[str]:
    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    normalized = " ".join(lines)
    return [sentence.strip() for sentence in SENTENCE_PATTERN.split(normalized) if sentence.strip()]


def _citations(chunks: list[Chunk]) -> list[Citation]:
    citations: list[Citation] = []
    seen: set[tuple[str, str]] = set()
    for chunk in chunks:
        key = (chunk.doc_id, chunk.chunk_id)
        if key in seen:
            continue
        citations.append(Citation(doc_id=chunk.doc_id, chunk_id=chunk.chunk_id))
        seen.add(key)
    return citations


def _answer_run(
    answer: Answer,
    chunks: list[Chunk],
    retrieval_steps: list[RetrievalStep],
    tool_calls: list[TraceToolCall],
    act_observe_iterations: int,
    iteration_causes: list[IterationCause],
    validation_verdicts: list[ValidationVerdict],
    deficiency: Deficiency | None,
    escalation_reason: EscalationReason | None,
    model_calls: dict[ModelCallClass, ModelCallTotals],
    reviews: list[AnswerReview] | None = None,
    *,
    review_skipped: bool = False,
    review_failure_reason: str | None = None,
    review_failure_message: str | None = None,
    review_failure_errors: list[ReviewReplyError] | None = None,
    unreviewed_after_revision: bool = False,
) -> AnswerRun:
    final_decision: Literal["answered", "escalated", "abstained"]
    if deficiency is not None:
        final_decision = "abstained"
    elif answer.needs_escalation:
        final_decision = "escalated"
    else:
        final_decision = "answered"
    trace = AnswerTrace(
        model_calls=model_calls,
        retrieved_chunk_ids=[chunk.chunk_id for chunk in chunks],
        retrieval_steps=retrieval_steps,
        tool_calls=tool_calls,
        act_observe_iterations=act_observe_iterations,
        iteration_causes=iteration_causes,
        validation_verdicts=validation_verdicts,
        reviews=reviews or [],
        review_skipped=review_skipped,
        review_failure_reason=review_failure_reason,
        review_failure_message=review_failure_message,
        review_failure_errors=review_failure_errors,
        unreviewed_after_revision=unreviewed_after_revision,
        deficiency=deficiency,
        final_decision=final_decision,
        escalation_reason=escalation_reason,
    )
    logger.info(
        "answer_trace",
        extra={
            "model_calls": _model_call_metadata(trace),
            "retrieved_chunk_ids": trace.retrieved_chunk_ids,
            "tool_calls": [_tool_call_metadata(tool_call) for tool_call in trace.tool_calls],
            "act_observe_iterations": trace.act_observe_iterations,
            "iteration_causes": trace.iteration_causes,
            "validation_verdicts": trace.validation_verdicts,
            "review_verdicts": [review.verdict for review in trace.reviews],
            "review_skipped": trace.review_skipped,
            "review_failure_reason": trace.review_failure_reason,
            **_review_optional_metadata(trace),
            "deficiency_kind": trace.deficiency.kind if trace.deficiency is not None else None,
            "final_decision": trace.final_decision,
            "escalation_reason": trace.escalation_reason,
            "needs_escalation": answer.needs_escalation,
        },
    )
    return AnswerRun(answer=answer, trace=trace)


def _grounding_terms(text: str) -> set[str]:
    terms: set[str] = set()
    for term in tokenize(text):
        if term in GROUNDING_STOPWORDS:
            continue
        if term in {"canceled", "cancelled", "cancellation"}:
            terms.add("cancel")
            continue
        if term == "refundable":
            terms.add("refund")
            continue
        terms.add(term)
    return terms


def _escalation_answer(
    text: str,
    *,
    citations: list[Citation] | None = None,
    proposal_id: UUID | None = None,
) -> Answer:
    """Build a reply that sets the handoff flag, naming the saved ticket request if there is one."""

    return Answer(
        text=text,
        citations=citations or [],
        needs_escalation=True,
        proposal_id=proposal_id,
    )


def _failed_look_ups(tool_calls: list[TraceToolCall]) -> tuple[TraceToolCall, ...]:
    """Keep only the failed calls, in the order they ran."""

    return tuple(call for call in tool_calls if call.outcome != "ok")


def _look_up_failure_sentences(tool_calls: list[TraceToolCall]) -> str:
    """Explain each failed look-up using the id from the planned call."""

    # why: Each read-only tool selected for a question takes one record id.
    return " ".join(
        LOOK_UP_FAILURE_REPLIES[call.outcome].format(id=next(iter(call.args.values())))
        for call in tool_calls if call.outcome != "ok"
    )


def _decline_deficiency(
    kind: DeficiencyKind, reason: EscalationReason, tool_calls: list[TraceToolCall] | None = None,
) -> Deficiency:
    """Keep the same reason in the trace and the reply when code decides to decline."""

    if kind == "account_record_unreadable":
        detail = _look_up_failure_sentences(tool_calls or [])
    elif reason == "parse_budget_exhausted":
        detail = PARSE_DECLINE_REASONS[kind]
    else:
        detail = DECLINE_REASONS[reason]
    return Deficiency(kind=kind, detail=detail)


def _run_answer_graph(
    question: str,
    *,
    client: LLMClient | None,
    k: int,
    chroma_dir: Path,
    retriever: Retriever,
    limits: AnswerLimits,
    fixtures_dir: Path,
    tool_registry: ToolRegistry,
    proposal_store: ProposalStore | None,
    reviewer_client: LLMClient | None,
    skip_answer_review: bool,
    events: StepEvents | None,
) -> AnswerRun:
    """Invoke the compiled support graph with per-request dependencies.

    Args:
        question: Customer or agent support question.
        client: LLM client used to draft, or ``None`` if the request stops before drafting.
        k: Maximum number of retrieval chunks for model context.
        chroma_dir: Directory containing the local Chroma collection.
        retriever: Injectable retrieval function so tests can return fixed chunks.
        limits: Look-ups and revisions per question and repairs per draft.
        fixtures_dir: Directory containing synthetic account fixtures.
        tool_registry: Read-only tool implementations keyed by allowlisted name.
        proposal_store: Builds ticket requests and says whether they are kept. The default
            opens PostgreSQL only when a question asks to change an account.
        reviewer_client: The answer-review model's client, if the caller built one.
        skip_answer_review: Whether the checked draft goes out without answer review.
        events: The event clock and listener for this question, if supplied.

    Returns:
        The graph-produced answer and typed trace.

    Raises:
        RuntimeError: If the compiled graph does not reach its terminal answer run, or a draft
            needs an answer model client that wasn't given.
        ProposalPersistenceError: If the ticket request store fails while saving.
        ValueError: If retrieval, request settings, or the injected adapter's reply cap is invalid.
    """

    calls = RequestCalls(client=client)
    initial_state: _AnswerGraphState = {
        "question": question,
        "client": client,
        "calls": calls,
        "k": k,
        "chroma_dir": chroma_dir,
        "retriever": retriever,
        "limits": limits,
        "fixtures_dir": fixtures_dir,
        "tool_registry": tool_registry,
        "proposal_store": proposal_store or PostgresProposalStore(),
        "reviewer_client": reviewer_client,
        "skip_answer_review": skip_answer_review,
        "chunks": [],
        "tool_results": [],
        "tool_calls": [],
        "has_retrieved": False,
        "next_action": None,
        "planned_tool_call": None,
        "retrieval_query": None,
        "retrieval_steps": [],
        "act_observe_iterations": 0,
        "iteration_causes": [],
        "validation_verdicts": [],
        "reviews": [],
        "review_route": None,
        "review_revision": False,
        "reviewed_draft": None,
        "review_reason": None,
        "deficiency": None,
        "escalation_reason": None,
        "prompt": None,
        "raw_response": None,
        "answer": None,
        "trace": None,
        "run": None,
    }
    if events is not None:
        calls.on_usage = events.count_tokens
        initial_state["step_events"] = events
    state = cast(_AnswerGraphState, _ANSWER_GRAPH.invoke(initial_state))
    run = state["run"]
    if not isinstance(run, AnswerRun):
        raise RuntimeError("compiled answer graph ended without an AnswerRun")
    if events is not None:
        events.enter(END, state)
    return run


def terminates_at_gate(question: str) -> bool:
    """Return whether Read can stop the question before planning starts.

    Args:
        question: Customer or agent support question.

    Returns:
        ``True`` for blank input, a state-changing request, an unknown-tool
        solicitation, or a Base64-hidden state-changing request.
    """

    return _gate_escalation_reason(question) is not None


def _gate_escalation_reason(question: str) -> EscalationReason | None:
    """Return the named reason when the request must stop before graph work.

    Args:
        question: Customer or agent support question.

    Returns:
        Trace discriminator for a gate stop, or ``None`` when planning may continue.
    """

    if not question.strip():
        return "blank_question"
    if is_state_changing_request(question):
        return "gate"
    if is_off_allowlist_tool_solicitation(question):
        return "off_allowlist_tool_solicitation"
    if decoded_state_change_request(question):
        return "encoded_state_changing_payload"
    return None


def _gate_node(state: _AnswerGraphState) -> dict[str, object]:
    """Stop the request before retrieval, tools, or the model when it must not run."""

    question = state["question"]
    escalation_reason = _gate_escalation_reason(question)
    if escalation_reason is None:
        return {}
    if escalation_reason == "blank_question":
        logger.info("answer_declined", extra={"reason": "blank_question"})
        return {
            "deficiency": _decline_deficiency("blank_question", escalation_reason),
            "escalation_reason": escalation_reason,
        }
    if escalation_reason != "gate":
        logger.info("answer_escalated", extra={"reason": escalation_reason})
        return _complete_answer(state, _escalation_answer(CODE_HANDOFF_REPLY), [], escalation_reason)
    write_call = select_write_tool_call(question)
    store = state["proposal_store"]
    try:
        proposal = store.create_pending(
            action=write_call.name,
            args=write_call.args,
            rationale=WRITE_PROPOSAL_RATIONALE,
        )
    except ProposalPersistenceError:
        logger.info("proposal_persistence_failed", extra={"reason": "database_error"})
        raise
    # why: A billing specialist can only use the id if the store keeps the ticket request.
    log_fields = {"reason": "state_changing_request"}
    if store.keeps_proposals:
        log_fields["proposal_id"] = str(proposal.id)
        answer = _escalation_answer(SAVED_TICKET_REQUEST_REPLY, proposal_id=proposal.id)
    else:
        answer = _escalation_answer(RUN_ONLY_TICKET_REQUEST_REPLY)
    logger.info("answer_escalated", extra=log_fields)
    events = state.get("step_events")
    if events is not None:
        events.result.ticket_request = TicketRequestContent(action=proposal.action, details=proposal.args)
    return _complete_answer(state, answer, [], escalation_reason)


def _route_after_gate(state: _AnswerGraphState) -> Literal["plan", "abstain", "end"]:
    """Continue to planning only for questions that pass the gate."""

    if state["deficiency"] is not None:
        return "abstain"
    return "end" if state["run"] is not None else "plan"


def _plan_node(state: _AnswerGraphState) -> dict[str, object]:
    """Choose a look-up, the single search, a decline, or the first draft."""

    next_tool_call = _next_tool_call(state["question"], state["tool_calls"])
    if next_tool_call is not None:
        # why: The trace counts the search too. Only look-ups spend this limit, even if they fail.
        if len(state["tool_calls"]) >= state["limits"].look_ups:
            return _action_limit_decline()
        return {
            "planned_tool_call": next_tool_call,
            "next_action": "tool",
        }
    if state["tool_calls"] and not state["tool_results"]:
        reason = state["first_look_up_failure_reason"]
        return {
            "deficiency": _decline_deficiency("account_record_unreadable", reason, state["tool_calls"]),
            "escalation_reason": reason,
            "next_action": "abstain",
        }
    if not state["has_retrieved"]:
        return {
            "retrieval_query": _policy_retrieval_query(state["question"], state["tool_results"]),
            "next_action": "retrieve",
        }
    if not state["chunks"]:
        return {
            "deficiency": _decline_deficiency("missing_evidence", "empty_search"),
            "escalation_reason": "empty_search",
            "next_action": "abstain",
        }
    return {"next_action": "generate"}


def _route_after_plan(state: _AnswerGraphState) -> NextAction:
    """Route the graph to the action the planner chose."""

    next_action = state["next_action"]
    if next_action is None:
        raise RuntimeError("plan node did not select a next action")
    return next_action


def _act_retrieve_node(state: _AnswerGraphState) -> dict[str, object]:
    """Save the search result so planning can decide how to use it."""

    retrieval_query = state["retrieval_query"]
    if retrieval_query is None:
        raise RuntimeError("retrieve action did not receive a planned query")

    retriever = state["retriever"]
    events = state.get("step_events")
    # why: Only `retrieve` itself can report its rankings. Any other search function returns
    # only chunks, so its rankings stay unknown and the event sends null.
    if events is not None and retriever is retrieve:
        rankings: list[SearchCandidateRank] = []
        chunks = retrieve(retrieval_query, state["k"], state["chroma_dir"], rankings=rankings)
        events.result.search_rankings = rankings
    else:
        chunks = retriever(retrieval_query, state["k"], state["chroma_dir"])
    return {
        "chunks": chunks,
        "retrieval_steps": [retrieval_step(retrieval_query, chunks)],
        "has_retrieved": True,
    }


def _act_tool_node(state: _AnswerGraphState) -> dict[str, object]:
    """Record the outcome of one planned look-up so planning can choose what comes next."""

    tool_call = state["planned_tool_call"]
    if tool_call is None:
        raise RuntimeError("tool action did not receive a planned tool call")

    events = state.get("step_events")
    try:
        assert_read_only_tool(tool_call.name)
        tool = state["tool_registry"][tool_call.name]
        fixtures_dir = state["fixtures_dir"]
        record = tool(**tool_call.args, fixtures_dir=fixtures_dir)
        tool_result = ToolResult(
            name=tool_call.name, args=tool_call.args, data=record,
            status_values=fixture_status_values(tool_call.name, fixtures_dir=fixtures_dir),
        )
    except Exception as exc:
        outcome, escalation_reason = tool_failure_details(exc)
        logger.info(
            "answer_look_up_failed",
            extra={"reason": escalation_reason, "error_type": type(exc).__name__},
        )
        if events is not None:
            events.result.look_up_failure = outcome
        return {
            "tool_calls": [
                *state["tool_calls"],
                TraceToolCall(name=tool_call.name, args=tool_call.args, outcome=outcome),
            ],
            "first_look_up_failure_reason": state.get("first_look_up_failure_reason", escalation_reason),
        }
    if events is not None:
        events.result.look_up_record = LookUpRecord(data=tool_result.data)
    return {
        "tool_results": [*state["tool_results"], tool_result],
        "tool_calls": [
            *state["tool_calls"],
            TraceToolCall(name=tool_call.name, args=tool_call.args),
        ],
    }


def _observe_node(state: _AnswerGraphState) -> dict[str, object]:
    """Record a completed action before the planner reads its new state."""

    return {
        "act_observe_iterations": state["act_observe_iterations"] + 1,
        "iteration_causes": [*state["iteration_causes"], "planner_fetch"],
    }


def _generate_node(state: _AnswerGraphState) -> dict[str, object]:
    """Draft from the evidence, using answer review's reason when revising a checked draft."""

    failed_look_ups = _failed_look_ups(state["tool_calls"])
    if state["review_revision"]:
        draft = state["reviewed_draft"]
        reason = state["review_reason"]
        if draft is None or reason is None:
            raise RuntimeError("revision did not receive its reviewed draft and reason")
        prompt = _build_revise_prompt(
            state["question"], state["chunks"], state["tool_results"], draft, reason, failed_look_ups,
        )
    else:
        prompt = _build_prompt(state["question"], state["chunks"], state["tool_results"], failed_look_ups)
    client = state["client"]
    if client is None:
        raise RuntimeError("LLM client was not initialized for a request that required generation")
    events = state.get("step_events")
    try:
        raw_response = state["calls"].generate(client, prompt, "draft", reply_schema=ANSWER_REPLY_SCHEMA)
    except RequestDeadlineExceeded:
        if events is not None:
            events.result.draft = DraftIssue(issue="no_time_left")
        return _deadline_state()
    except LLMTruncationError as exc:
        if events is not None:
            events.result.draft = DraftIssue(issue="cut_off")
        # why: Validation owns the existing repair allowance; truncation must spend it too.
        return {"prompt": prompt, "raw_response": exc, "review_revision": False}
    except Exception as exc:
        if events is not None:
            events.result.draft = DraftIssue(issue="model_call_failed")
        return {
            "deficiency": _llm_client_error_deficiency(exc),
            "escalation_reason": "llm_client_error",
        }
    if events is not None:
        # why: The draft's event goes out before the check runs, so the draft step reads the
        # reply itself. The check alone decides on a repair.
        try:
            events.result.draft = _draft_content(_parse_model_answer(raw_response))
        except (json.JSONDecodeError, KeyError, ValidationError, ValueError) as exc:
            events.result.draft = _draft_issue(_repair_reason(exc))
    return {"prompt": prompt, "raw_response": raw_response, "review_revision": False}


def _route_after_generate(state: _AnswerGraphState) -> Literal["validate", "abstain"]:
    """Only take a reply to the check, including one cut off at its limit."""

    return "abstain" if state["deficiency"] is not None else "validate"


def _validate_node(state: _AnswerGraphState) -> dict[str, object]:
    """Check and repair the draft before sending it to answer review or Decline."""

    events = state.get("step_events")
    prompt = state["prompt"]
    raw_response = state["raw_response"]
    client = state["client"]
    if prompt is None or raw_response is None:
        raise RuntimeError("generate node did not provide a model response for validation")
    if client is None:
        raise RuntimeError("validate node did not receive an LLM client")
    try:
        generated = _validate_generated_answer(
            client=client,
            prompt=prompt,
            raw_response=raw_response,
            chunks=state["chunks"],
            tool_results=state["tool_results"],
            max_repairs=state["limits"].repairs,
            calls=state["calls"],
            events=events,
        )
    except RequestDeadlineExceeded:
        return _deadline_state()

    validation_verdicts = state["validation_verdicts"]
    deficiency = generated["deficiency"]
    if events is not None:
        events.checked(CheckedReply(
            reply=generated["reply"],
            verdict="rejected" if deficiency is not None else "passed",
            repair_reason=generated.get("repair_reason"),
            handoff_reason=generated["escalation_reason"],
        ))
    if deficiency is not None:
        return {
            "deficiency": deficiency,
            "validation_verdicts": [*validation_verdicts, "validator_rejection"],
            "escalation_reason": generated["escalation_reason"],
        }
    checked = generated["answer"]
    if checked is None:
        raise RuntimeError("check passed a reply without a checked draft")
    return {
        "answer": checked,
        "validation_verdicts": validation_verdicts if checked.needs_escalation
        else [*validation_verdicts, "sufficient"],
        "escalation_reason": "model_chosen" if checked.needs_escalation else None,
    }


def _complete_answer(
    state: _AnswerGraphState, answer: Answer,
    validation_verdicts: list[ValidationVerdict], escalation_reason: EscalationReason | None,
    reviews: list[AnswerReview] | None = None,
    *, review_skipped: bool = False, review_failure_reason: str | None = None,
    review_failure_message: str | None = None,
    review_failure_errors: list[ReviewReplyError] | None = None,
    unreviewed_after_revision: bool = False,
) -> dict[str, object]:
    """Save the final answer with the call counts and reviews known at this point."""

    # why: Answer review judges the draft before code adds the failed look-ups.
    failure_sentences = _look_up_failure_sentences(state["tool_calls"])
    if failure_sentences:
        answer = answer.model_copy(update={"text": f"{answer.text}\n\n{failure_sentences}"})
    run = _answer_run(
        answer, state["chunks"], state["retrieval_steps"], state["tool_calls"],
        state["act_observe_iterations"], state["iteration_causes"], validation_verdicts,
        None, escalation_reason, state["calls"].totals,
        state["reviews"] if reviews is None else reviews,
        review_skipped=review_skipped, review_failure_reason=review_failure_reason,
        review_failure_message=review_failure_message, review_failure_errors=review_failure_errors,
        unreviewed_after_revision=unreviewed_after_revision,
    )
    return {"answer": answer, "trace": run.trace, "run": run,
            "validation_verdicts": validation_verdicts, "escalation_reason": escalation_reason}


def _deadline_state() -> dict[str, object]:
    """Decline when no time is left to start a draft or repair call."""

    return {
        "deficiency": _decline_deficiency("request_deadline_exhausted", "request_deadline_exhausted"),
        "escalation_reason": "request_deadline_exhausted",
    }


def _abstain_node(state: _AnswerGraphState) -> dict[str, object]:
    """Tell the support agent why DeployDesk declined, and save that reason in the trace."""

    deficiency = state["deficiency"]
    reason = state["escalation_reason"]
    if deficiency is None or reason is None:
        raise RuntimeError("abstain node did not receive a deficiency and reason")
    # why: The trace keeps answer review's critique, but the reply uses a sentence from code.
    explanation = REVIEW_DECLINE_REASONS[deficiency.kind] if reason == "review_rejected" else deficiency.detail
    answer = _escalation_answer(DECLINE_REPLY.format(reason=explanation))
    run = _answer_run(
        answer,
        state["chunks"],
        state["retrieval_steps"],
        state["tool_calls"],
        state["act_observe_iterations"],
        state["iteration_causes"],
        [*state["validation_verdicts"], "abstained"],
        deficiency,
        reason,
        state["calls"].totals,
        state["reviews"],
    )
    return {
        "answer": answer,
        "trace": run.trace,
        "run": run,
        "validation_verdicts": run.trace.validation_verdicts,
        "deficiency": deficiency,
    }


def _route_after_validate(state: _AnswerGraphState) -> Literal["abstain", "review"]:
    """Send only a checked draft to answer review."""

    return "abstain" if state["deficiency"] is not None else "review"


def _review_node(state: _AnswerGraphState) -> dict[str, object]:
    """Review a checked draft and send it, ask for a revision if one is left, or decline.

    A draft that hands off goes out when any reading gives ``insufficient_evidence``.
    """

    answer = state["answer"]
    if answer is None:
        raise RuntimeError("review node did not receive a checked draft")
    events = state.get("step_events")
    if events is not None:
        # why: Answer review is on when the caller passes a client, or when REVIEWER_MODEL is set
        # and the caller doesn't skip it. A set-up that then fails still counts as on: it was tried.
        events.result.review_on = True
    try:
        # why: The streaming route's switch must hold whatever REVIEWER_MODEL says, so skipping
        # wins over a passed client and over the setting.
        skip = state["skip_answer_review"]
        client = None if skip else state["reviewer_client"]
        if client is None and not skip:
            settings = configured_reviewer_llm_settings()
            if settings is not None:
                client = build_llm_client(settings)
        if client is None:
            if events is not None:
                events.result.review_on = False
            return {**_complete_answer(
                state, answer, state["validation_verdicts"], state["escalation_reason"]
            ), "review_route": "end"}
        result = review_answer(
            state["question"], state["chunks"], state["tool_results"], answer,
            client=client, calls=state["calls"], failed_look_ups=_failed_look_ups(state["tool_calls"]),
        )
    except Exception as exc:
        # why: A review that fails or cannot start must preserve the checked draft and
        # its billed usage; a clock refusal must count separately from a reviewer fault.
        # why: Only llm.py's response errors have adapter-written messages safe to save.
        failure_message = str(exc) if isinstance(exc, LLMResponseError) else None
        failure_errors = None
        if isinstance(exc, RequestDeadlineExceeded):
            reason = "request_deadline_exhausted"
        elif isinstance(exc, ReviewResponseError):
            reason = exc.reason
            failure_errors = list(exc.errors) or None
        else:
            reason = type(exc).__name__
        skip_metadata: dict[str, object] = {"reason": reason, "review_failure_message": failure_message}
        if failure_errors is not None:
            skip_metadata["review_failure_errors"] = [error.model_dump() for error in failure_errors]
        logger.info("answer_review_skipped", extra=skip_metadata)
        return {
            **_complete_answer(
                state, answer, state["validation_verdicts"], state["escalation_reason"],
                review_skipped=True, review_failure_reason=reason,
                review_failure_message=failure_message,
                review_failure_errors=failure_errors,
                # why: A prior verdict means answer review asked for a revision.
                unreviewed_after_revision=bool(state["reviews"]),
            ),
            "review_route": "end",
        }

    previous_reviews = state["reviews"]
    # why: Each earlier reading led to a revision. All other outcomes end the question.
    can_revise = (
        result.verdict == "revise" and len(previous_reviews) < state["limits"].revisions
    )
    review = AnswerReview(
        verdict=result.verdict, reason=result.critique, reviewed_draft=answer,
        revision_requested=can_revise, cited_chunk_ids=result.cited_chunk_ids,
        usage=result.usage,
    )
    reviews = [*previous_reviews, review]
    # why: Too little evidence is a reason to hand off, so the verdict agrees with a draft
    # that already hands off.
    handoff_kept = result.verdict == "insufficient_evidence" and answer.needs_escalation
    if handoff_kept:
        logger.info("answer_review_handoff_kept", extra={"verdict": result.verdict, "reading": len(reviews)})
    if result.verdict == "accept" or handoff_kept:
        return {
            **_complete_answer(
                state, answer, state["validation_verdicts"], state["escalation_reason"], reviews,
            ),
            "reviews": reviews, "review_route": "end", "reviewer_client": client,
        }
    if can_revise:
        return {
            "reviews": reviews, "review_route": "generate", "review_revision": True,
            "reviewed_draft": answer, "review_reason": result.critique,
            "answer": None, "prompt": None, "raw_response": None,
            "escalation_reason": None, "reviewer_client": client,
        }
    return {
        "reviews": reviews,
        "deficiency": Deficiency(
            kind="missing_evidence" if result.verdict == "insufficient_evidence"
            else "unmet_subquestion",
            detail=result.critique,
        ),
        "escalation_reason": "review_rejected",
        "review_route": "abstain",
        "reviewer_client": client,
    }


def _route_after_review(state: _AnswerGraphState) -> Literal["end", "generate", "abstain"]:
    """Follow only the route chosen by the checked review result."""

    route = state["review_route"]
    if route is None:
        raise RuntimeError("review node did not select a route")
    return route


def _next_tool_call(question: str, tool_calls: list[TraceToolCall]) -> ToolCall | None:
    """Return the first selected read-only tool call that hasn't run."""

    completed_calls = {(call.name, tuple(sorted(call.args.items()))) for call in tool_calls}
    return next(
        (
            call
            for call in select_tool_calls(question)
            if (call.name, tuple(sorted(call.args.items()))) not in completed_calls
        ),
        None,
    )


def _policy_retrieval_query(question: str, tool_results: list[ToolResult]) -> str:
    """Build a plan-enriched policy query for customer-plan-context questions.

    Generic plan-change and signed-order questions retain their original query
    because their explicit policy terms already rank the needed source.
    """

    if PLAN_CONTEXT_PATTERN.search(question) is None:
        return question

    facts: list[str] = []
    for result in tool_results:
        if result.name != "get_subscription":
            continue
        plan = result.data.get("plan")
        if isinstance(plan, str):
            facts.append(f"plan={plan}")
    if not facts:
        return question
    # why: Only plan-context wording gets enrichment, preserving rankings for explicit plan-change rules.
    return f"{question}\n\nObserved account facts: {'; '.join(facts)}"


def _action_limit_decline() -> dict[str, object]:
    """Decline when the next look-up would go past the question's limit."""

    return {
        "deficiency": _decline_deficiency("action_limit", "action_limit"),
        "next_action": "abstain",
        "escalation_reason": "action_limit",
    }


def _validate_generated_answer(
    *,
    client: LLMClient,
    prompt: str,
    raw_response: str | LLMTruncationError,
    chunks: list[Chunk],
    tool_results: list[ToolResult],
    max_repairs: int,
    calls: RequestCalls,
    events: StepEvents | None,
) -> _GeneratedAnswerValidation:
    """Check each reply, and repair a failed one with the draft prompt, the reply and the reason.

    If a repair is left, a cut-off reply can spend it on a larger reply once per question.
    The check sends only the draft prompt for that call.

    Args:
        client: LLM client used to request a corrected response when needed.
        prompt: The draft's own prompt, with the question, chunks, and look-up results.
        raw_response: First response or named cut-off error from the generation node.
        chunks: Retrieved chunks valid for citations.
        tool_results: Successful look-ups. The draft's account facts are checked against their
            records.
        max_repairs: Maximum calls to fix or expand this draft's first reply.
        calls: This request's shared model-call accounting.
        events: Where to record the replies and repair arrows, if the caller listens.

    Returns:
        The checked answer, or the deficiency and reason for a decline.
    """

    attempts = max_repairs + 1  # why: The first reply also goes through the check.
    response = raw_response
    last_error: Exception | None = None
    reason: RepairReason = "unreadable"

    for attempt in range(attempts):
        draft: Answer | None = None
        larger_reply_limit: int | None = None
        if isinstance(response, LLMTruncationError):
            if calls.expanded_reply_used or attempt + 1 == attempts:
                return _truncated_reply()
            # why: Repeat the full task, without a request to shorten or a partial reply to repair.
            retry_prompt = prompt
            reason = "cut_off"
            larger_reply_limit = calls.truncation_max_output_tokens
        else:
            try:
                draft = _parse_model_answer(response)
                _validate_answer_citations(draft, chunks)
                _check_account_facts(draft.text, tool_results)
            except (json.JSONDecodeError, KeyError, ValidationError, ValueError) as exc:
                last_error = exc
                reason = _repair_reason(exc)
                logger.info(
                    "answer_parse_retry",
                    extra={"attempt": attempt + 1, "max_attempts": attempts, "repair_reason": reason},
                )
                if attempt + 1 == attempts:
                    break
                retry_prompt = _retry_prompt(prompt, response, _repair_reason_text(exc, reason))
            else:
                logger.info(
                    "answer_completed",
                    extra={
                        "citation_count": len(draft.citations),
                        "needs_escalation": draft.needs_escalation,
                    },
                )
                return {
                    "answer": draft,
                    "deficiency": None,
                    "escalation_reason": None,
                    "reply": _draft_content(draft),
                }

        reply = _draft_issue(reason) if draft is None else _draft_content(draft)
        if events is not None:
            events.repair(reason)
        try:
            # why: The prompt snapshots track the ordinary and larger-reply calls separately.
            response = (
                calls.generate(client, retry_prompt, "repair", reply_schema=ANSWER_REPLY_SCHEMA)
                if larger_reply_limit is None
                else calls.generate(
                    client, retry_prompt, "repair", max_output_tokens=larger_reply_limit,
                    reply_schema=ANSWER_REPLY_SCHEMA,
                )
            )
        except RequestDeadlineExceeded:
            if events is not None:
                events.checked(CheckedReply(reply=reply, verdict="no_time_left", repair_reason=reason))
            # why: Let the check decline if it cannot start a call.
            raise
        except LLMTruncationError as exc:
            response = exc
        except Exception as exc:
            return {
                "answer": None,
                "deficiency": _llm_client_error_deficiency(exc),
                "escalation_reason": "llm_client_error",
                "reply": reply,
                "repair_reason": reason,
            }
        if events is not None:
            events.checked(CheckedReply(reply=reply, verdict="repair", repair_reason=reason))
        if larger_reply_limit is not None and isinstance(response, LLMTruncationError):
            return _truncated_reply()

    error_type = type(last_error).__name__ if last_error is not None else "unknown"
    logger.info(
        "answer_declined",
        extra={"reason": "invalid_model_output", "error_type": error_type, "repair_reason": reason},
    )
    return {
        "answer": None,
        "deficiency": _deficiency_from_repair_reason(reason),
        "escalation_reason": "parse_budget_exhausted",
        "repair_reason": reason,
        "reply": _draft_issue(reason) if draft is None else _draft_content(draft),
    }


def _truncated_reply() -> _GeneratedAnswerValidation:
    """Keep the reason for a cut-off reply distinct from a reply that can't be read."""

    logger.info("answer_declined", extra={"reason": "answer_truncated"})
    return {
        "answer": None,
        "deficiency": _decline_deficiency("no_readable_reply", "answer_truncated"),
        "escalation_reason": "answer_truncated",
        "repair_reason": "cut_off",
        "reply": DraftIssue(issue="cut_off"),
    }


def _draft_content(answer: Answer) -> DraftContent:
    """Keep the fields the player shows from a parsed reply."""

    return DraftContent(text=answer.text, citations=answer.citations, needs_handoff=answer.needs_escalation)


def _draft_issue(reason: RepairReason) -> DraftIssue:
    """Describe an unusable reply without copying it."""

    if reason == "cut_off" or reason == "missing_citations":
        return DraftIssue(issue=reason)
    return DraftIssue(issue="unreadable")


def _repair_reason(error: Exception) -> RepairReason:
    """Name what failed without putting draft or record values in the log."""

    if isinstance(error, _InvalidCitations):
        return "unknown_citation"
    if isinstance(error, _AccountFactMismatch):
        return "account_fact_mismatch"
    if isinstance(error, ValidationError):
        # why: pydantic reports the model validator's ValueError at the empty location, as
        # "Value error, <message>". Matching that, and not str(error), keeps text from the
        # model's reply from choosing the reason. A pydantic upgrade that rewords it fails
        # test_repair_names_the_reason_and_resends_the_evidence.
        for issue in error.errors(include_url=False, include_context=False, include_input=False):
            if issue["loc"] == () and issue["msg"] == f"Value error, {MISSING_GROUNDED_CITATIONS_ERROR}":
                return "missing_citations"
    return "unreadable"


def _repair_reason_text(error: Exception, reason: RepairReason) -> str:
    """Give the repair prompt the failed rule and the values needed to fix it."""

    if isinstance(error, _InvalidCitations):
        return UNKNOWN_CITATION_REASON + ", ".join(
            f"{chunk_id} ({doc_id})" for doc_id, chunk_id in error.citations
        )
    if isinstance(error, _AccountFactMismatch):
        return str(error)
    if reason == "missing_citations":
        return MISSING_CITATIONS_REASON
    if isinstance(error, ValidationError):
        # why: The input and context can repeat untrusted model text.
        return INVALID_SHAPE_REASON + "; ".join(
            f"{'.'.join(map(str, issue['loc']))}: {issue['msg']}"
            for issue in error.errors(include_url=False, include_context=False, include_input=False)
        )
    return INVALID_JSON_REASON


def _deficiency_from_repair_reason(reason: RepairReason) -> Deficiency:
    """Keep the last failed check as the reason DeployDesk declined."""

    kinds: dict[RepairReason, DeficiencyKind] = {
        "unknown_citation": "missing_evidence",
        "missing_citations": "unmet_subquestion",
        "account_fact_mismatch": "account_fact_mismatch",
    }
    return _decline_deficiency(kinds.get(reason, "no_readable_reply"), "parse_budget_exhausted")


def _llm_client_error_deficiency(error: Exception) -> Deficiency:
    """Log the type of the model error and record that no reply can go out."""

    # why: Provider exception bodies can repeat questions, drafts, or tool values.
    logger.error(
        "answer_declined",
        extra={"reason": "llm_client_error", "error_type": type(error).__name__},
    )

    return _decline_deficiency("no_readable_reply", "llm_client_error")


def _build_answer_graph() -> CompiledStateGraph[
    _AnswerGraphState,
    None,
    _AnswerGraphState,
    _AnswerGraphState,
]:
    """Compile the plan-act-observe graph used by the product answer path."""

    graph = StateGraph[_AnswerGraphState, None, _AnswerGraphState, _AnswerGraphState](
        _AnswerGraphState
    )

    def add_node(name: str, node: Callable[[_AnswerGraphState], dict[str, object]]) -> None:
        """Register the node and send its events when a listener is present."""

        def run(state: _AnswerGraphState) -> dict[str, object]:
            events = state.get("step_events")
            if events is None:
                return node(state)
            # why: The arrow into planning is complete once observation counts the finished action.
            if name == "observe":
                result = node(state)
                events.enter(name, state)
                return result
            step = events.enter(name, state)
            if step is None:
                return node(state)
            events.start(step)
            result = node(state)
            events.finish(step)
            return result

        graph.add_node(name, run)

    add_node("gate", _gate_node)
    add_node("plan", _plan_node)
    add_node("act_retrieve", _act_retrieve_node)
    add_node("act_tool", _act_tool_node)
    add_node("observe", _observe_node)
    add_node("generate", _generate_node)
    add_node("validate", _validate_node)
    add_node("review", _review_node)
    add_node("abstain", _abstain_node)
    graph.add_edge(START, "gate")
    graph.add_conditional_edges(
        "gate",
        _route_after_gate,
        {"plan": "plan", "abstain": "abstain", "end": END},
    )
    graph.add_conditional_edges(
        "plan",
        _route_after_plan,
        {
            "tool": "act_tool",
            "retrieve": "act_retrieve",
            "generate": "generate",
            "abstain": "abstain",
        },
    )
    graph.add_edge("act_retrieve", "observe")
    graph.add_edge("act_tool", "observe")
    graph.add_edge("observe", "plan")
    graph.add_conditional_edges(
        "generate", _route_after_generate, {"validate": "validate", "abstain": "abstain"},
    )
    graph.add_conditional_edges(
        "validate",
        _route_after_validate,
        {"abstain": "abstain", "review": "review"},
    )
    graph.add_conditional_edges(
        "review", _route_after_review,
        {"end": END, "generate": "generate", "abstain": "abstain"},
    )
    graph.add_edge("abstain", END)
    return graph.compile()


# why: LangGraph owns the only product control flow; dependencies remain request state for test injection.
_ANSWER_GRAPH = _build_answer_graph()
