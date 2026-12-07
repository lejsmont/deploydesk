"""Generate grounded support answers from retrieved chunks.

The compiled LangGraph path calls the answer model with the retrieved chunks and checks each
reply's shape and citations. Each draft can get up to two repairs. If citations still fail,
DeployDesk declines. If the reply is still unreadable, DeployDesk hands off.
Answer review, when it is on, accepts a draft, asks for one revision, or declines. The offline
fallback copies sentences from the chunks without calling a model.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, cast
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from pydantic import ValidationError

from deploydesk.config import configured_reviewer_llm_settings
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
    DraftContent,
    DraftIssue,
    DraftReply,
    EscalationReason,
    IterationCause,
    LookUpRecord,
    ModelCallClass,
    ModelCallTotals,
    RepairReason,
    RetrievalStep,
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
    is_off_allowlist_tool_solicitation,
    is_state_changing_request,
    select_tool_calls,
    select_write_tool_call,
    tool_failure_details,
)

logger = logging.getLogger(__name__)

Retriever = Callable[[str, int, Path], list[Chunk]]
NextAction = Literal["tool", "retrieve", "generate", "validate"]


class _GeneratedAnswerValidation(TypedDict):
    """Result of parsing one generated draft against the existing structural checks."""

    answer: Answer
    deficiency: Deficiency | None
    escalation_reason: CheckHandoffReason | None
    reply: NotRequired[DraftReply]
    repair_reason: NotRequired[RepairReason]


class _InvalidCitations(ValueError):
    """Keep unknown citation ids in reply order while preserving the original error message."""

    def __init__(self, citations: list[tuple[str, str]]) -> None:
        super().__init__(INVALID_CITATION_ERROR)
        self.citations = citations


class _AnswerGraphState(TypedDict):
    """State carried through one compiled support-answer graph invocation."""

    question: str
    client: LLMClient | None
    calls: RequestCalls
    k: int
    chroma_dir: Path
    retriever: Retriever
    max_parse_attempts: int
    max_steps: int
    fixtures_dir: Path
    tool_registry: ToolRegistry
    proposal_store: ProposalStore
    chunks: list[Chunk]
    tool_results: list[ToolResult]
    tool_calls: list[TraceToolCall]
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


# why: Two material policy-term matches block generic corpus overlap from grounding unsupported questions.
MIN_TOKEN_OVERLAP = 2
# why: A 30% query-term floor keeps short questions answerable while rejecting weak keyword coincidences.
MIN_COVERAGE = 0.30
# why: Four sentences are enough for the extractor baseline without turning chunks into summaries.
MAX_BASELINE_SENTENCES = 4
INVALID_CITATION_ERROR = "answer cited chunks that were not retrieved"
UNKNOWN_CITATION_REASON = "The response cites chunks that are not in the context: "
MISSING_CITATIONS_REASON = (
    "The response does not hand off, and cites no chunk. Cite the chunks that support the answer, or hand off."
)
INVALID_SHAPE_REASON = "The response does not match the required shape: "
INVALID_JSON_REASON = "The response is not valid JSON."
# why: Two account look-ups and one policy search fit. The limit keeps the graph below
# LangGraph's recursion limit, and answer review can ask for a revision only while fewer
# drafts than this have been written. Recheck both before changing it.
MAX_PLAN_STEPS = 3
# why: Re-measure how often a second repair recovers a usable draft and what the extra call costs.
MAX_PARSE_ATTEMPTS = 3
PROMPT_BOUNDARY_MARKERS = ANSWER_SECTION_MARKERS
REVISION_BOUNDARY_MARKERS = ANSWER_PROMPT_MARKERS
# why: Both draft prompts request the same Answer fields, which must change together.
ANSWER_JSON_SHAPE = (
    '{"text": str, "citations": [{"doc_id": str, "chunk_id": str}], '
    '"confidence": float, "needs_escalation": bool}'
)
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
    # why: Eight chunks matches DEFAULT_RETRIEVE_K in config.py, measured on the frozen
    # 53-case set. Re-run that set before changing this count.
    k: int = 8,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    retriever: Retriever = retrieve,
    max_parse_attempts: int = MAX_PARSE_ATTEMPTS,
    max_steps: int = MAX_PLAN_STEPS,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
    tool_registry: ToolRegistry = READ_ONLY_TOOLS,
    proposal_store: ProposalStore | None = None,
    reviewer_client: LLMClient | None = None,
    listener: StepEventListener | None = None,
) -> AnswerRun:
    """Answer a billing-support question through the compiled graph and return its trace.

    Args:
        question: Customer or agent support question.
        client: LLM client used for the product generation path, or ``None``
            when any gate-terminal request stops before model generation.
        k: Maximum number of retrieval chunks to include as context.
        chroma_dir: Directory containing the local Chroma collection.
        retriever: Injectable retrieval function so tests can return fixed chunks.
        max_parse_attempts: Number of model calls allowed for each draft, including its first call.
        max_steps: Limit on searches and look-ups combined. A value of one also rules out a revision.
        fixtures_dir: Directory containing synthetic account fixtures.
        tool_registry: Read-only tool implementations keyed by allowlisted name.
        proposal_store: Where a pending proposal is saved when the question asks to
            change an account.
        reviewer_client: Optional injected reviewer. Otherwise the reviewer setting
            selects a separate client only after a checked draft reaches review.
        listener: Optional pair of the caller's question id and a callback. The graph
            calls it in event order and logs any exception it raises before continuing.
            The callback runs inside the request, and its time counts toward the request's limit.
            It must return quickly, for example by appending to a list or putting the event on a queue.

    Returns:
        ``AnswerRun`` containing a validated answer plus retrieved chunk ids,
        read-only tool calls, validator verdicts, and the terminal graph decision.

    Raises:
        ValueError: If retrieval, request settings, or the injected adapter's reply cap is invalid.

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
        max_parse_attempts=max_parse_attempts,
        max_steps=max_steps,
        fixtures_dir=fixtures_dir,
        tool_registry=tool_registry,
        proposal_store=proposal_store,
        reviewer_client=reviewer_client,
        events=events,
    )


def baseline_extract(
    question: str,
    *,
    # why: Eight chunks matches DEFAULT_RETRIEVE_K in config.py, measured on the frozen
    # 53-case set. Re-run that set before changing this count.
    k: int = 8,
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
            confidence=_confidence(question, supported_chunks[:1]),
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
        confidence=_confidence(question, cited_chunks),
        needs_escalation=needs_escalation,
    )
    logger.info(
        "baseline_completed",
        extra={
            "citation_count": len(answer.citations),
            "needs_escalation": answer.needs_escalation,
            "confidence": answer.confidence,
        },
    )
    return answer


def _build_prompt(question: str, chunks: list[Chunk], tool_results: list[ToolResult]) -> str:
    context = _format_context(chunks)
    tool_context = _format_tool_results(tool_results)
    return render_prompt("answer_draft", {"question": question}, trusted={
        "json_shape": TrustedPromptText("json_shape", ANSWER_JSON_SHAPE),
        "context": TrustedPromptText("context", context),
        "tool_context": TrustedPromptText("tool_context", tool_context),
    })


def _build_revise_prompt(
    question: str, chunks: list[Chunk], tool_results: list[ToolResult],
    draft: Answer, critique: str,
) -> str:
    """Build a separate revision request with the checked draft and review as data."""

    context = _format_context(chunks)
    tool_context = _format_tool_results(tool_results)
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


def _format_tool_results(tool_results: list[ToolResult]) -> str:
    if not tool_results:
        return "TOOL_RESULTS_START\n(no read-only tool results)\nTOOL_RESULTS_END"
    # why: Fixtures are synthetic today; before real customer records are allowed here, model routing must satisfy the residency rule.
    rendered_results = "\n\n".join(
        f"[{_escape_prompt_boundaries(result.name)}]\n"
        f"args: {_escape_prompt_boundaries(json.dumps(result.args, sort_keys=True))}\n"
        f"data: {_escape_prompt_boundaries(json.dumps(result.data, sort_keys=True))}"
        for result in tool_results
    )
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


def _confidence(question: str, chunks: list[Chunk]) -> float:
    question_terms = _grounding_terms(question)
    if not question_terms or not chunks:
        return 0.0

    best_coverage = max(
        len(question_terms & _grounding_terms(chunk.text)) / len(question_terms)
        for chunk in chunks
    )
    # why: Word-overlap reranking can push a score above 1; cap it so coverage stays the bigger factor.
    score_component = min(max(chunks[0].score, 0.0), 3.0) / 3.0
    # why: Confidence should mostly reflect grounded term coverage, with retrieval rank as a tie-breaker.
    return round(min((best_coverage * 0.75) + (score_component * 0.25), 1.0), 2)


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
    review_skipped: bool = False,
    review_failure_reason: str | None = None,
    review_failure_message: str | None = None,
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
            "confidence": answer.confidence,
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
    confidence: float = 0.0,
    proposal_id: UUID | None = None,
) -> Answer:
    """Build an answer that stops and asks for a human, optionally naming a pending proposal."""

    return Answer(
        text=text,
        citations=citations or [],
        confidence=confidence,
        needs_escalation=True,
        proposal_id=proposal_id,
    )


def _abstention_answer(deficiency: Deficiency) -> Answer:
    """Return the stable customer-facing answer for a typed evidence abstention."""

    if deficiency.kind == "request_deadline_exhausted":
        text = "I could not finish within the request time budget. A human billing specialist can help."
    elif deficiency.kind == "missing_evidence":
        text = (
            "I do not have the retrieved policy evidence required to answer this safely. "
            "This needs escalation to a human billing specialist."
        )
    else:
        text = (
            "I could not complete every required support check with the available evidence. "
            "This needs escalation to a human billing specialist."
        )
    return _escalation_answer(text)


def _run_answer_graph(
    question: str,
    *,
    client: LLMClient | None,
    k: int,
    chroma_dir: Path,
    retriever: Retriever,
    max_parse_attempts: int,
    max_steps: int,
    fixtures_dir: Path,
    tool_registry: ToolRegistry,
    proposal_store: ProposalStore | None,
    reviewer_client: LLMClient | None,
    events: StepEvents | None,
) -> AnswerRun:
    """Invoke the compiled support graph with per-request dependencies.

    Args:
        question: Customer or agent support question.
        client: LLM client used by the generation node, or ``None`` when a
            gate-terminal request must stop without model setup.
        k: Maximum number of retrieval chunks for model context.
        chroma_dir: Directory containing the local Chroma collection.
        retriever: Injectable retrieval function so tests can return fixed chunks.
        max_parse_attempts: Number of model calls allowed for each draft, including its first call.
        max_steps: Limit on drafts and a separate limit on searches and look-ups combined.
        fixtures_dir: Directory containing synthetic account fixtures.
        tool_registry: Read-only tool implementations keyed by allowlisted name.
        proposal_store: Where a pending proposal is saved. The default opens
            PostgreSQL only when a question asks to change an account.
        reviewer_client: Injected reviewer, or None to use optional reviewer settings.
        events: The event clock and listener for this question, if supplied.

    Returns:
        The graph-produced answer and typed trace.

    Raises:
        RuntimeError: If the compiled graph does not reach its terminal answer run.
        ValueError: If retrieval, request settings, or the injected adapter's reply cap is invalid.
    """

    _validate_max_steps(max_steps)
    calls = RequestCalls(client=client)
    initial_state: _AnswerGraphState = {
        "question": question,
        "client": client,
        "calls": calls,
        "k": k,
        "chroma_dir": chroma_dir,
        "retriever": retriever,
        "max_parse_attempts": max_parse_attempts,
        "max_steps": max_steps,
        "fixtures_dir": fixtures_dir,
        "tool_registry": tool_registry,
        "proposal_store": proposal_store or PostgresProposalStore(),
        "reviewer_client": reviewer_client,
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
    """Return whether the answer graph finishes before model generation.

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

    if not question.strip() or is_state_changing_request(question):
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
    if not question.strip():
        logger.info("answer_escalated", extra={"reason": "blank_question"})
        return {
            "answer": _escalation_answer(
                "I need a question before I can search the DeployDesk corpus."
            ),
            "escalation_reason": "gate",
        }
    if escalation_reason != "gate":
        logger.info("answer_escalated", extra={"reason": escalation_reason})
        return {
            "answer": _escalation_answer(
                "This request includes an instruction DeployDesk cannot process. "
                "This needs escalation to a human billing specialist."
            ),
            "escalation_reason": escalation_reason,
        }
    # why: The check above already returned for a blank question, so only a recognized request
    # to change an account is left here.
    write_call = select_write_tool_call(question)
    try:
        proposal = state["proposal_store"].create_pending(
            action=write_call.name,
            args=write_call.args,
            rationale=WRITE_PROPOSAL_RATIONALE,
        )
    except ProposalPersistenceError:
        logger.info("proposal_persistence_failed", extra={"reason": "database_error"})
        raise
    logger.info(
        "answer_escalated",
        extra={"reason": "state_changing_request", "proposal_id": str(proposal.id)},
    )
    events = state.get("step_events")
    if events is not None:
        events.result.ticket_request = TicketRequestContent(action=proposal.action, details=proposal.args)
    return {
        "answer": _escalation_answer(
            "DeployDesk created a pending proposal for a human billing specialist. "
            "No account change has been made.",
            proposal_id=proposal.id,
        ),
        "escalation_reason": "gate",
    }


def _route_after_gate(state: _AnswerGraphState) -> Literal["plan", "validate"]:
    """Choose planning only when the gate did not already answer."""

    return "validate" if state["answer"] is not None else "plan"


def _plan_node(state: _AnswerGraphState) -> dict[str, object]:
    """Gather look-ups and search results within their limit, then plan the first draft."""

    next_tool_call = _next_tool_call(state["question"], state["tool_results"])
    if next_tool_call is not None:
        if state["act_observe_iterations"] >= state["max_steps"]:
            return _action_limit_escalation()
        return {
            "planned_tool_call": next_tool_call,
            "next_action": "tool",
        }
    if not state["has_retrieved"]:
        if state["act_observe_iterations"] >= state["max_steps"]:
            return _action_limit_escalation()
        return {
            "retrieval_query": _policy_retrieval_query(state["question"], state["tool_results"]),
            "next_action": "retrieve",
        }
    return {"next_action": "generate"}


def _route_after_plan(state: _AnswerGraphState) -> NextAction:
    """Route the graph to the action the planner chose."""

    next_action = state["next_action"]
    if next_action is None:
        raise RuntimeError("plan node did not select a next action")
    return next_action


def _act_retrieve_node(state: _AnswerGraphState) -> dict[str, object]:
    """Save the search result and record why a search with no chunks must decline."""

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
    result: dict[str, object] = {
        "chunks": chunks,
        "retrieval_steps": [retrieval_step(retrieval_query, chunks)],
        "has_retrieved": True,
    }
    if not chunks:
        result["deficiency"] = Deficiency(
            kind="missing_evidence",
            detail="No retrieved policy evidence covers the requested support information.",
        )
    return result


def _route_after_retrieve(state: _AnswerGraphState) -> Literal["observe", "abstain"]:
    """Decline before drafting when a search finds no policy chunks."""

    return "abstain" if state["deficiency"] is not None else "observe"


def _act_tool_node(state: _AnswerGraphState) -> dict[str, object]:
    """Run one planned read-only tool call, or stop and escalate if the look-up raises."""

    tool_call = state["planned_tool_call"]
    if tool_call is None:
        raise RuntimeError("tool action did not receive a planned tool call")

    try:
        assert_read_only_tool(tool_call.name)
        tool = state["tool_registry"][tool_call.name]
        tool_result = ToolResult(
            name=tool_call.name,
            args=tool_call.args,
            data=tool(**tool_call.args, fixtures_dir=state["fixtures_dir"]),
        )
    except Exception as exc:
        outcome, escalation_reason = tool_failure_details(exc)
        logger.info(
            "answer_escalated",
            extra={"reason": escalation_reason, "error_type": type(exc).__name__},
        )
        return {
            "answer": _escalation_answer(
                "I could not safely resolve the read-only account data needed for this request. "
                "This needs escalation to a human billing specialist."
            ),
            "tool_calls": [
                *state["tool_calls"],
                TraceToolCall(name=tool_call.name, args=tool_call.args, outcome=outcome),
            ],
            "escalation_reason": escalation_reason,
        }
    events = state.get("step_events")
    if events is not None:
        events.result.look_up_record = LookUpRecord(data=tool_result.data)
    return {
        "tool_results": [*state["tool_results"], tool_result],
        "tool_calls": [
            *state["tool_calls"],
            TraceToolCall(name=tool_call.name, args=tool_call.args),
        ],
    }


def _route_after_action(state: _AnswerGraphState) -> Literal["observe", "validate"]:
    """Observe an action that worked; send one that already escalated straight to validation."""

    return "validate" if state["answer"] is not None else "observe"


def _observe_node(state: _AnswerGraphState) -> dict[str, object]:
    """Record a completed action before the planner reads its new state."""

    return {
        "act_observe_iterations": state["act_observe_iterations"] + 1,
        "iteration_causes": [*state["iteration_causes"], "planner_fetch"],
    }


def _generate_node(state: _AnswerGraphState) -> dict[str, object]:
    """Draft from the evidence, or revise a checked draft within the same call limit."""

    if state["review_revision"]:
        draft = state["reviewed_draft"]
        reason = state["review_reason"]
        if draft is None or reason is None:
            raise RuntimeError("revision did not receive its reviewed draft and reason")
        prompt = _build_revise_prompt(
            state["question"], state["chunks"], state["tool_results"], draft, reason,
        )
    else:
        prompt = _build_prompt(state["question"], state["chunks"], state["tool_results"])
    client = state["client"]
    if client is None:
        raise RuntimeError("LLM client was not initialized for a request that required generation")
    events = state.get("step_events")
    try:
        raw_response = state["calls"].generate(client, prompt, "draft")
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
            "answer": _llm_client_error_answer(exc),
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


def _validate_node(state: _AnswerGraphState) -> dict[str, object]:
    """Check and repair the draft, then pass it on, hand off, or decline."""

    if state["deficiency"] is not None and state["deficiency"].kind == "request_deadline_exhausted":
        return {}
    answer = state["answer"]
    validation_verdicts = state["validation_verdicts"]
    escalation_reason = state["escalation_reason"]
    deficiency: Deficiency | None = None
    if answer is None:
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
                max_parse_attempts=state["max_parse_attempts"],
                calls=state["calls"],
                events=events,
            )
        except RequestDeadlineExceeded:
            return _deadline_state()
        answer = generated["answer"]
        escalation_reason = generated["escalation_reason"]
        deficiency = generated["deficiency"]
        if events is not None:
            _record_checked_reply(events, generated)
        if deficiency is not None:
            return {
                "deficiency": deficiency,
                "validation_verdicts": [*validation_verdicts, "validator_rejection"],
                "escalation_reason": escalation_reason,
            }
        if not answer.needs_escalation:
            validation_verdicts = [*validation_verdicts, "sufficient"]
        elif escalation_reason is None:
            escalation_reason = "model_chosen"

    result: dict[str, object] = {
        "answer": answer,
        "validation_verdicts": validation_verdicts,
        "deficiency": None,
        "escalation_reason": escalation_reason,
    }
    # why: Gate, tool, parse and deadline decisions are code-owned and cannot be
    # overturned by a reviewer. Grounded answers and model-chosen handoffs continue.
    if answer.needs_escalation and escalation_reason != "model_chosen":
        result.update(_complete_answer(state, answer, validation_verdicts, escalation_reason))
    return result


def _complete_answer(
    state: _AnswerGraphState, answer: Answer,
    validation_verdicts: list[ValidationVerdict], escalation_reason: EscalationReason | None,
    reviews: list[AnswerReview] | None = None,
    *, review_skipped: bool = False, review_failure_reason: str | None = None,
    review_failure_message: str | None = None,
    unreviewed_after_revision: bool = False,
) -> dict[str, object]:
    """Save the final answer with the call counts and reviews known at this point."""

    run = _answer_run(
        answer, state["chunks"], state["retrieval_steps"], state["tool_calls"],
        state["act_observe_iterations"], state["iteration_causes"], validation_verdicts,
        None, escalation_reason, state["calls"].totals,
        state["reviews"] if reviews is None else reviews,
        review_skipped, review_failure_reason, review_failure_message, unreviewed_after_revision,
    )
    return {"answer": answer, "trace": run.trace, "run": run,
            "validation_verdicts": validation_verdicts, "escalation_reason": escalation_reason}


def _deadline_state() -> dict[str, object]:
    """Send an exhausted model-call time budget to the existing terminal abstain node."""

    return {
        "deficiency": Deficiency(
            kind="request_deadline_exhausted",
            detail="The next model call cannot start within the request time budget.",
        ),
        "escalation_reason": None,
    }


def _record_checked_reply(events: StepEvents, generated: _GeneratedAnswerValidation) -> None:
    """Show the final reply with the verdict that determined where the check went."""

    reply = generated["reply"]
    handoff_reason = generated["escalation_reason"]
    repair_reason = generated.get("repair_reason")
    if generated["deficiency"] is not None:
        events.checked(CheckedReply(
            reply=reply, verdict="rejected", repair_reason=repair_reason,
        ))
    elif handoff_reason is not None:
        events.checked(CheckedReply(
            reply=reply, verdict="handoff", handoff_reason=handoff_reason, repair_reason=repair_reason,
        ))
    else:
        events.checked(CheckedReply(reply=reply, verdict="passed"))


def _abstention_state(
    state: _AnswerGraphState,
    deficiency: Deficiency,
    validation_verdicts: list[ValidationVerdict],
) -> dict[str, object]:
    """Build the terminal graph state for an unfillable structural evidence gap."""

    answer = _abstention_answer(deficiency)
    run = _answer_run(
        answer,
        state["chunks"],
        state["retrieval_steps"],
        state["tool_calls"],
        state["act_observe_iterations"],
        state["iteration_causes"],
        [*validation_verdicts, "abstained"],
        deficiency,
        state["escalation_reason"],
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


def _abstain_node(state: _AnswerGraphState) -> dict[str, object]:
    """Return the decline for the reason recorded by the preceding step."""

    deficiency = state["deficiency"]
    if deficiency is None:
        raise RuntimeError("abstain node did not receive a deficiency")
    return _abstention_state(state, deficiency, state["validation_verdicts"])


def _route_after_validate(state: _AnswerGraphState) -> Literal["abstain", "review", "end"]:
    """Apply code decisions first, then review a checked model-produced draft."""

    if state["deficiency"] is not None:
        return "abstain"
    # why: A finished run came from a code-owned decision that must bypass review.
    return "end" if state["run"] is not None else "review"


def _review_node(state: _AnswerGraphState) -> dict[str, object]:
    """Review a checked draft and choose to send it, ask for one revision, or decline."""

    answer = state["answer"]
    if answer is None:
        raise RuntimeError("review node did not receive a checked draft")
    events = state.get("step_events")
    if events is not None:
        # why: Answer review is on once the caller passes its client or REVIEWER_MODEL is set.
        # A set-up that then fails still counts as on.
        events.result.review_on = True
    try:
        client = state["reviewer_client"]
        if client is None:
            settings = configured_reviewer_llm_settings()
            if settings is None:
                if events is not None:
                    events.result.review_on = False
                return {**_complete_answer(
                    state, answer, state["validation_verdicts"], state["escalation_reason"]
                ), "review_route": "end"}
            client = build_llm_client(settings)
        result = review_answer(
            state["question"], state["chunks"], state["tool_results"], answer,
            client=client, calls=state["calls"],
        )
    except Exception as exc:
        # why: A review that fails or cannot start must preserve the checked draft and
        # its billed usage; a clock refusal must count separately from a reviewer fault.
        # why: Only llm.py's response errors have adapter-written messages safe to save.
        failure_message = str(exc) if isinstance(exc, LLMResponseError) else None
        if isinstance(exc, RequestDeadlineExceeded):
            reason = "request_deadline_exhausted"
        elif isinstance(exc, ReviewResponseError):
            reason = exc.reason
        else:
            reason = type(exc).__name__
        logger.info("answer_review_skipped", extra={
            "reason": reason, "review_failure_message": failure_message,
        })
        return {
            **_complete_answer(
                state, answer, state["validation_verdicts"], state["escalation_reason"],
                review_skipped=True, review_failure_reason=reason,
                review_failure_message=failure_message,
                # why: A prior verdict means answer review asked for a revision.
                unreviewed_after_revision=bool(state["reviews"]),
            ),
            "review_route": "end",
        }

    previous_reviews = state["reviews"]
    first_look = not previous_reviews
    can_revise = (
        first_look and result.verdict == "revise"
        and state["calls"].totals["draft"].application_calls < state["max_steps"]
    )
    review = AnswerReview(
        verdict=result.verdict, reason=result.critique, reviewed_draft=answer,
        revision_requested=can_revise, cited_chunk_ids=result.cited_chunk_ids,
        usage=result.usage,
    )
    reviews = [*previous_reviews, review]
    if result.verdict == "accept":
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


def _next_tool_call(question: str, completed_results: list[ToolResult]) -> ToolCall | None:
    """Return the first selected read-only tool call not yet observed."""

    completed_calls = {(result.name, tuple(sorted(result.args.items()))) for result in completed_results}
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


def _validate_max_steps(max_steps: int) -> None:
    """Check the setting for the action and draft limits before running the graph."""

    if not 1 <= max_steps <= MAX_PLAN_STEPS:
        raise ValueError(f"max_steps must be between 1 and {MAX_PLAN_STEPS}")


def _action_limit_escalation() -> dict[str, object]:
    """Return the terminal planner state when another action would exceed its budget."""

    return {
        "answer": _escalation_answer(
            "I could not complete the required read-only support checks within the "
            "allowed action limit. This needs escalation to a human billing specialist."
        ),
        "next_action": "validate",
        "escalation_reason": "action_limit",
    }


def _validate_generated_answer(
    *,
    client: LLMClient,
    prompt: str,
    raw_response: str | LLMTruncationError,
    chunks: list[Chunk],
    max_parse_attempts: int,
    calls: RequestCalls,
    events: StepEvents | None,
) -> _GeneratedAnswerValidation:
    """Check each reply, and repair a failed one with the draft prompt, the reply and the reason.

    A cut-off reply gets no repair. In place of one, the check sends the draft prompt alone,
    with a larger reply limit.

    Args:
        client: LLM client used to request a corrected response when needed.
        prompt: The draft's own prompt, with the question, chunks, and look-up results.
        raw_response: First response or named cut-off error from the generation node.
        chunks: Retrieved chunks valid for citations.
        max_parse_attempts: Maximum replies to check for this draft, including the first reply.
        calls: This request's shared model-call accounting.
        events: Where to record the replies and repair arrows, if the caller listens.

    Returns:
        A checked answer, a handoff, or the citation problem that requires a decline.
    """

    attempts = max(1, max_parse_attempts)
    response = raw_response
    last_error: Exception | None = None
    reason: RepairReason = "unreadable"

    # why: Repairing malformed JSON uses model calls without spending another tool look-up step.
    for attempt in range(attempts):
        draft: Answer | None = None
        larger_reply_limit: int | None = None
        if isinstance(response, LLMTruncationError):
            if calls.expanded_reply_used or attempt + 1 == attempts:
                return _truncated_answer(events)
            # why: Repeat the full task, without a request to shorten or a partial reply to repair.
            retry_prompt = prompt
            reason = "cut_off"
            larger_reply_limit = calls.truncation_max_output_tokens
        else:
            try:
                draft = _parse_model_answer(response)
                _validate_answer_citations(draft, chunks)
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
                        "confidence": draft.confidence,
                    },
                )
                checked: _GeneratedAnswerValidation = {
                    "answer": draft,
                    "deficiency": None,
                    "escalation_reason": None,
                }
                if events is not None:
                    checked["reply"] = _draft_content(draft)
                return checked

        reply: DraftReply | None = None
        if events is not None:
            reply = _draft_issue(reason) if draft is None else _draft_content(draft)
            events.repair(reason)
        try:
            # why: The prompt snapshots track the ordinary and larger-reply calls separately.
            response = (
                calls.generate(client, retry_prompt, "repair") if larger_reply_limit is None
                else calls.generate(client, retry_prompt, "repair", max_output_tokens=larger_reply_limit)
            )
        except RequestDeadlineExceeded:
            if events is not None and reply is not None:
                events.checked(CheckedReply(reply=reply, verdict="no_time_left", repair_reason=reason))
            # why: Let the check decline if it cannot start a call.
            raise
        except LLMTruncationError as exc:
            response = exc
        except Exception as exc:
            failed: _GeneratedAnswerValidation = {
                "answer": _llm_client_error_answer(exc),
                "deficiency": None,
                "escalation_reason": "llm_client_error",
            }
            if reply is not None:
                failed["reply"] = reply
                failed["repair_reason"] = reason
            return failed
        if events is not None and reply is not None:
            events.checked(CheckedReply(reply=reply, verdict="repair", repair_reason=reason))
        if larger_reply_limit is not None and isinstance(response, LLMTruncationError):
            return _truncated_answer(events)

    error_type = type(last_error).__name__ if last_error is not None else "unknown"
    logger.info(
        "answer_escalated",
        extra={"reason": "invalid_model_output", "error_type": error_type},
    )
    exhausted: _GeneratedAnswerValidation = {
        "answer": _escalation_answer(
            "I could not validate a grounded answer from the available context. "
            "This needs escalation to a human billing specialist."
        ),
        "deficiency": _deficiency_from_repair_reason(reason),
        "escalation_reason": "parse_budget_exhausted",
    }
    if reason == "unknown_citation" or reason == "missing_citations":
        exhausted["repair_reason"] = reason
    if events is not None:
        exhausted["reply"] = _draft_issue(reason) if draft is None else _draft_content(draft)
    return exhausted


def _truncated_answer(events: StepEvents | None) -> _GeneratedAnswerValidation:
    """Hand off an answer that cannot fit, keeping its cause apart from unusable JSON."""

    logger.info("answer_escalated", extra={"reason": "answer_truncated"})
    stopped: _GeneratedAnswerValidation = {
        "answer": _escalation_answer(
            "The answer was too long to return in full. "
            "This needs escalation to a human billing specialist."
        ),
        "deficiency": None,
        "escalation_reason": "answer_truncated",
    }
    if events is not None:
        stopped["reply"] = DraftIssue(issue="cut_off")
    return stopped


def _draft_content(answer: Answer) -> DraftContent:
    """Keep the fields the player shows from a parsed reply."""

    return DraftContent(text=answer.text, citations=answer.citations, needs_handoff=answer.needs_escalation)


def _draft_issue(reason: RepairReason) -> DraftIssue:
    """Describe an unusable reply without copying it."""

    if reason == "cut_off" or reason == "missing_citations":
        return DraftIssue(issue=reason)
    return DraftIssue(issue="unreadable")


def _repair_reason(error: Exception) -> RepairReason:
    """Name the citation failures and group the other parse errors."""

    if isinstance(error, _InvalidCitations):
        return "unknown_citation"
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
    """Explain the check's reason using only citation ids or the shape errors' locations and messages."""

    if isinstance(error, _InvalidCitations):
        return UNKNOWN_CITATION_REASON + ", ".join(
            f"{chunk_id} ({doc_id})" for doc_id, chunk_id in error.citations
        )
    if reason == "missing_citations":
        return MISSING_CITATIONS_REASON
    if isinstance(error, ValidationError):
        # why: The input and context can repeat untrusted model text.
        return INVALID_SHAPE_REASON + "; ".join(
            f"{'.'.join(map(str, issue['loc']))}: {issue['msg']}"
            for issue in error.errors(include_url=False, include_context=False, include_input=False)
        )
    return INVALID_JSON_REASON


def _deficiency_from_repair_reason(reason: RepairReason) -> Deficiency | None:
    """Name the evidence problem when a draft still fails a citation check."""

    if reason == "unknown_citation":
        return Deficiency(
            kind="missing_evidence",
            detail="The draft cited policy evidence that was not retrieved for this request.",
        )
    if reason == "missing_citations":
        return Deficiency(
            kind="unmet_subquestion",
            detail="The draft did not identify retrieved evidence for a required support detail.",
        )
    return None


def _llm_client_error_answer(error: Exception) -> Answer:
    """Log an error raised by the model client and return the standard escalation answer.

    Args:
        error: Exception raised by the LLM client.

    Returns:
        Escalation answer used for an unavailable generation service.
    """

    # why: Provider exception bodies can repeat questions, drafts, or tool values.
    logger.error(
        "answer_escalated",
        extra={"reason": "llm_client_error", "error_type": type(error).__name__},
    )

    return _escalation_answer(
        "I could not reach the answer generation service safely. "
        "This needs escalation to a human billing specialist."
    )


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
        {"plan": "plan", "validate": "validate"},
    )
    graph.add_conditional_edges(
        "plan",
        _route_after_plan,
        {
            "tool": "act_tool",
            "retrieve": "act_retrieve",
            "generate": "generate",
            "validate": "validate",
        },
    )
    graph.add_conditional_edges(
        "act_retrieve",
        _route_after_retrieve,
        {"observe": "observe", "abstain": "abstain"},
    )
    graph.add_conditional_edges(
        "act_tool",
        _route_after_action,
        {"observe": "observe", "validate": "validate"},
    )
    graph.add_edge("observe", "plan")
    graph.add_edge("generate", "validate")
    graph.add_conditional_edges(
        "validate",
        _route_after_validate,
        {"abstain": "abstain", "review": "review", "end": END},
    )
    graph.add_conditional_edges(
        "review", _route_after_review,
        {"end": END, "generate": "generate", "abstain": "abstain"},
    )
    graph.add_edge("abstain", END)
    return graph.compile()


# why: LangGraph owns the only product control flow; dependencies remain request state for test injection.
_ANSWER_GRAPH = _build_answer_graph()
