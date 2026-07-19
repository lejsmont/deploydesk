"""Validated answer contracts for grounded support responses.

The schema module is intentionally small: Ring 1 needs typed, cited answers
that downstream CLI, eval, and observability code can consume without knowing
how answers were generated.
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator


class Citation(BaseModel):
    """Source reference for a grounded answer.

    Attributes:
        doc_id: Corpus document filename used as evidence.
        chunk_id: Stable chunk identifier returned by retrieval.
    """

    doc_id: str
    chunk_id: str


class Answer(BaseModel):
    """Validated response returned by the support answerer.

    Attributes:
        text: Customer-facing answer text grounded in cited context, or an
            escalation explanation when support is insufficient.
        citations: Source chunks that support ``text``. Escalation-only answers
            may omit citations when no relevant policy is available.
        confidence: Bounded confidence score derived from retrieval support.
        needs_escalation: Whether a human billing specialist should handle the
            request.
    """

    text: str = Field(min_length=1)
    citations: list[Citation]
    confidence: float = Field(ge=0.0, le=1.0)
    needs_escalation: bool

    @model_validator(mode="after")
    def require_citations_when_grounded(self) -> Self:
        """Validate that grounded answers identify their supporting chunks.

        Returns:
            The validated answer instance.

        Raises:
            ValueError: If a non-escalation answer has no citations.
        """

        if not self.needs_escalation and not self.citations:
            raise ValueError("grounded answers must include at least one citation")
        return self


class TraceToolCall(BaseModel):
    """Read-only tool invocation recorded for proto-observability.

    Attributes:
        name: Allowlisted tool name that ran.
        args: String arguments supplied to the tool.
    """

    name: str
    args: dict[str, str]


class AnswerTrace(BaseModel):
    """Compact execution trace for one support-answer loop.

    Attributes:
        retrieved_chunk_ids: Chunk identifiers retrieved for the model context.
        tool_calls: Read-only tool calls executed while answering.
        act_observe_iterations: Completed retrieval or tool action/observation
            pairs before generation.
        final_decision: Terminal loop decision: answered or escalated.
    """

    retrieved_chunk_ids: list[str]
    tool_calls: list[TraceToolCall]
    act_observe_iterations: int = Field(default=0, ge=0)
    final_decision: Literal["answered", "escalated"]


class AnswerRun(BaseModel):
    """Answer plus trace returned by observable support-loop callers.

    Attributes:
        answer: Validated customer-facing answer.
        trace: Compact trace of retrieval, tool calls, and final decision.
    """

    answer: Answer
    trace: AnswerTrace
