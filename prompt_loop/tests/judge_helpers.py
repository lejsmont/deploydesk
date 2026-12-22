"""A stand-in judge model that returns queued grades and keeps each prompt it receives."""

from __future__ import annotations

import json

from deploydesk.llm import LLMUsage


class StandInJudge:
    """Return queued JSON replies and retain each rendered prompt for inspection."""

    def __init__(self, decisions: list[bool | Exception]) -> None:
        self.decisions = iter(decisions)
        self.prompts: list[str] = []
        self.usage = LLMUsage()

    def generate(self, prompt: str) -> str:
        """Copy the opaque id from the prompt into one queued verdict."""
        self.prompts.append(prompt)
        opaque_id = prompt.split("\ncase_id: ")[1].split("\n")[0]
        decision = next(self.decisions)
        if isinstance(decision, Exception):
            raise decision
        return json.dumps({"case_id": opaque_id, "needs_escalation": decision,
                           "retrieved_text_supports_answer": "unsupported",
                           "tool_supports_answer": "supported", "reason": "Saved evidence conflicts."})
