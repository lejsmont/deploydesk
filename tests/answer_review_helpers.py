"""A stand-in answer model, sample draft and answer-review replies, and a one-chunk search."""

from __future__ import annotations

import json
from pathlib import Path

from deploydesk.llm import LLMUsage
from deploydesk.retrieve import Chunk


class ScriptedClient:
    """Return only scripted replies and count each model send and its known usage."""

    def __init__(self, replies: list[str | Exception]) -> None:
        """Keep replies in call order so an unexpected extra send fails the test."""

        self.replies = replies
        self.prompts: list[str] = []
        self.transport_attempts = 0
        self.usage = LLMUsage(input_tokens=0, output_tokens=0)

    def generate(self, prompt: str, **_options: object) -> str:
        """Return one reply while recording a distinct known token delta."""

        assert self.replies, "the graph made an unexpected model call"
        self.prompts.append(prompt)
        self.transport_attempts += 1
        self.usage = LLMUsage(
            input_tokens=self.usage.input_tokens + 11,
            output_tokens=self.usage.output_tokens + 7,
        )
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

def _draft(*, citation: str = "policy-a", text: str = "Payment is due in ten days.") -> str:
    """Return one structurally valid answer for a fixed retrieved chunk."""

    return json.dumps({
        "text": text,
        "citations": [{"doc_id": "policy", "chunk_id": citation}],
        "needs_escalation": False,
    })

def _review(verdict: str, *, reason: str = "The draft misses a support condition.") -> str:
    """Return a reviewer JSON reply whose decision is independent of case labels."""

    return json.dumps({"verdict": verdict, "critique": reason, "cited_chunk_ids": []})

def _retrieve(_question: str, _k: int, _path: Path) -> list[Chunk]:
    """Return the same evidence on every planned lookup."""

    return [Chunk(doc_id="policy", chunk_id="policy-a", text="Payment is due in ten days.", score=1)]
