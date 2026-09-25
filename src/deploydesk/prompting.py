"""Load named prompt files and escape ordinary text before filling their fields.

The answerer, reviewer, judges, and summary writer call one renderer. Only named
fields containing fixed syntax or previously escaped sections skip the escape.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from importlib.resources import files


class PromptTemplateError(ValueError):
    """A named prompt has an unknown, missing, or wrongly trusted field."""


# why: Prepared evidence and the renderer must escape the same names. Shared tuples
# let a new marker reach both paths in one source edit.
ANSWER_SECTION_MARKERS = (
    "QUESTION_START", "QUESTION_END", "CONTEXT_START", "CONTEXT_END",
    "TOOL_RESULTS_START", "TOOL_RESULTS_END",
)
ANSWER_PROMPT_MARKERS = (*ANSWER_SECTION_MARKERS,
                         "DRAFT_START", "DRAFT_END", "CRITIQUE_START", "CRITIQUE_END")
REVIEWER_PROMPT_MARKERS = (*ANSWER_SECTION_MARKERS, "DRAFT_START", "DRAFT_END")
JUDGE_PROMPT_MARKERS = (
    "JUDGE_CASE_START", "JUDGE_CASE_END", "RETRIEVED_CHUNKS_START",
    "RETRIEVED_CHUNKS_END", "TOOL_CALLS_START", "TOOL_CALLS_END",
    "TOOL_EVIDENCE_START", "TOOL_EVIDENCE_END",
)
SUMMARY_PROMPT_MARKERS = (
    "DOCUMENT_START", "DOCUMENT_END", "SELECTED_CHUNK_START", "SELECTED_CHUNK_END",
)
PROMPT_MARKERS: dict[str, tuple[str, ...]] = {
    "answer_draft": ANSWER_PROMPT_MARKERS,
    "answer_revision": ANSWER_PROMPT_MARKERS,
    "answer_repair": ANSWER_PROMPT_MARKERS,
    "reviewer": REVIEWER_PROMPT_MARKERS,
    "judge": JUDGE_PROMPT_MARKERS,
    "judge_repair": JUDGE_PROMPT_MARKERS,
    "summary": SUMMARY_PROMPT_MARKERS,
    "loop_meaning": JUDGE_PROMPT_MARKERS,
}

# why: These fields are assembled from fixed prompt syntax, already escaped data, or
# Python-created literals. A caller cannot mark a customer or model field trusted.
TRUSTED_FIELDS = frozenset({
    "json_shape",  # why: Constant Answer schema text contains no outside input.
    "context",  # why: Chunk fields are escaped before section markers are added.
    "tool_context",  # why: Tool fields are escaped before section markers are added.
    "prompt",  # why: A complete earlier prompt has already passed this renderer.
    "failure_instruction",  # why: The judge chooses one of two fixed repair sentences.
    "needs_escalation",  # why: Python converts a checked boolean to true or false.
})
# why: A field trusted in one prompt may carry raw data in another prompt.
TRUSTED_PROMPT_FIELDS = {
    "answer_draft": frozenset({"json_shape", "context", "tool_context"}),
    "answer_revision": frozenset({"json_shape", "context", "tool_context"}),
    "answer_repair": frozenset({"prompt"}),
    "reviewer": frozenset(),
    "judge": frozenset({"needs_escalation"}),
    "judge_repair": frozenset({"prompt", "failure_instruction"}),
    "summary": frozenset(),
    "loop_meaning": frozenset(),
}


@dataclass(frozen=True)
class TrustedPromptText:
    """Fixed syntax or an already escaped section approved for one named field."""

    field: str
    text: str

    def __post_init__(self) -> None:
        """Reject trust labels not reviewed in ``TRUSTED_FIELDS``."""

        if self.field not in TRUSTED_FIELDS:
            raise PromptTemplateError(f"untrusted field marked trusted: {self.field}")


# why: Adding a field to a template must also make the caller supply it in a reviewed
# code change; otherwise a new instruction could appear without an input owner.
PROMPT_FIELDS = {
    "answer_draft": frozenset({"json_shape", "question", "context", "tool_context"}),
    "answer_revision": frozenset({"json_shape", "question", "context", "tool_context",
                                  "draft", "critique"}),
    "answer_repair": frozenset({"prompt", "raw_response"}),
    "reviewer": frozenset({"question", "context", "tools", "draft"}),
    "judge": frozenset({"case_id", "question", "needs_escalation", "answer_text",
                        "tool_calls", "retrieved_chunks", "tool_evidence"}),
    "judge_repair": frozenset({"prompt", "failure_instruction", "raw_response"}),
    "summary": frozenset({"document", "chunk"}),
    "loop_meaning": frozenset({"case_id", "question", "answer_text", "requirement"}),
}
# why: JSON braces in the instructions must stay literal while only @{field} changes.
PLACEHOLDER = re.compile(r"@\{([^{}]*)\}")


def render_prompt(
    name: str, values: Mapping[str, str], *,
    trusted: Mapping[str, TrustedPromptText] | None = None,
) -> str:
    """Load a packaged prompt and fill each field, escaping ordinary text.

    Args:
        name: Reviewed template name without the ``.txt`` suffix.
        values: Customer, corpus, model, or other text to escape.
        trusted: Wrapped fixed syntax or already escaped sections, keyed by field name.

    Returns:
        The complete UTF-8 prompt with every field filled once.

    Raises:
        PromptTemplateError: Unknown template or field, missing field, or misuse of trust.
    """

    if name not in PROMPT_MARKERS:
        raise PromptTemplateError(f"unknown prompt: {name}")
    trusted = trusted or {}
    if (set(values) & set(trusted) or set(trusted) - TRUSTED_PROMPT_FIELDS[name]
            or any(not isinstance(item, TrustedPromptText) or item.field != key
                   for key, item in trusted.items())):
        raise PromptTemplateError("untrusted field marked trusted or field supplied twice")
    template = files("deploydesk.prompts").joinpath(f"{name}.txt").read_text(encoding="utf-8")
    fields = set(PLACEHOLDER.findall(template))
    supplied = set(values) | set(trusted)
    if "@{" in PLACEHOLDER.sub("", template):
        raise PromptTemplateError("malformed prompt placeholder")
    if fields - PROMPT_FIELDS[name]:
        raise PromptTemplateError(f"unknown prompt placeholders: {sorted(fields - PROMPT_FIELDS[name])}")
    if PROMPT_FIELDS[name] - fields:
        raise PromptTemplateError(f"missing template placeholders: {sorted(PROMPT_FIELDS[name] - fields)}")
    if fields - supplied:
        raise PromptTemplateError(f"unfilled prompt fields: {sorted(fields - supplied)}")
    if supplied - fields:
        raise PromptTemplateError(f"unknown prompt fields: {sorted(supplied - fields)}")
    rendered = {key: escape_prompt_boundaries(value, markers=PROMPT_MARKERS[name])
                for key, value in values.items()}
    rendered.update({key: item.text for key, item in trusted.items()})
    return PLACEHOLDER.sub(lambda match: rendered[match.group(1)], template)


def escape_prompt_boundaries(value: str, *, markers: Iterable[str]) -> str:
    """Break caller-supplied section markers in untrusted prompt text.

    Args:
        value: User, tool, corpus, or stored-result text placed in a prompt.
        markers: Exact section-marker strings reserved by the caller's prompt.

    Returns:
        ``value`` with underscores in every reserved marker replaced by spaces.

    Assumes:
        Callers use markers with underscores and do not treat the spaced form as
        a prompt delimiter.
    """

    escaped = value
    for marker in markers:
        escaped = escaped.replace(marker, marker.replace("_", " "))
    return escaped
