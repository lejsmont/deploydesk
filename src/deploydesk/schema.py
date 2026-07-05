"""Validated answer contracts for grounded support responses.

The schema module is intentionally small: Ring 1 needs typed, cited answers
that downstream CLI, eval, and observability code can consume without knowing
how answers were generated.
"""

from __future__ import annotations

from typing import Self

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
