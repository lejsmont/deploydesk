"""Load named prompt files and escape ordinary text before filling their fields.

The answerer, reviewer, judges, and summary writer call one renderer. Only named
fields containing fixed syntax or previously escaped sections skip the escape.
``prompt_version`` hashes named prompt files, using DeployDesk's prompt files by default.
Two different values mean that a file name, its order, or its bytes changed.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

# why: A file added here changes every prompt_version, and the prompt loop will reuse this
# list as the files it may edit. Both need a reviewed diff.
ANSWER_PROMPT_FILES = (
    "answer_draft.txt", "answer_repair.txt", "answer_revision.txt", "reviewer.txt",
)


def prompt_version(
    prompt_dir: Path | None = None, *, file_names: Iterable[str] = ANSWER_PROMPT_FILES,
) -> str:
    """Return a 12-character hash of the named prompt files.

    Args:
        prompt_dir: A folder holding copies of the named files, used by tests. By default the
            function reads the packaged prompt files.
        file_names: File names in hash order; defaults to DeployDesk's prompt files.

    Returns:
        The first 12 hex characters of one SHA-256. For each file, in ``file_names``
        order, it hashes the file name, a newline, the byte length, a newline, then the bytes.

    Raises:
        OSError: If a prompt file can't be read.
    """

    directory = prompt_dir if prompt_dir is not None else files("deploydesk.prompts")
    digest = hashlib.sha256()
    for name in file_names:
        content = directory.joinpath(name).read_bytes()
        # why: The name and length mark where each file ends, so text moved from one file
        # to the next still changes the hash.
        digest.update(f"{name}\n{len(content)}\n".encode())
        digest.update(content)
    # why: 12 hex characters are 48 bits. Among 1,000 prompt versions, the chance that two
    # share a value is under 1 in 500 million. Recompute it before changing the length.
    return digest.hexdigest()[:12]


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
# why: Repairs trust the first prompt, so its data must escape the repair markers too.
PROPOSER_PROMPT_MARKERS = (
    "FAILURES_START", "FAILURES_END", "PROMPT_FILES_START", "PROMPT_FILES_END",
    "REJECTED_EDITS_START", "REJECTED_EDITS_END", "PREVIOUS_REPLY_START", "PREVIOUS_REPLY_END",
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
    "proposer": PROPOSER_PROMPT_MARKERS,
    "proposer_repair": PROPOSER_PROMPT_MARKERS,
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
    "proposer": frozenset(),
    "proposer_repair": frozenset({"prompt"}),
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
    "answer_repair": frozenset({"prompt", "raw_response", "reason"}),
    "reviewer": frozenset({"question", "context", "tools", "draft"}),
    "judge": frozenset({"case_id", "question", "needs_escalation", "answer_text",
                        "tool_calls", "retrieved_chunks", "tool_evidence"}),
    "judge_repair": frozenset({"prompt", "failure_instruction", "raw_response"}),
    "summary": frozenset({"document", "chunk"}),
    "loop_meaning": frozenset({"case_id", "question", "answer_text", "requirement"}),
    "proposer": frozenset({"kind", "topic", "edit_limit", "failures", "prompt_files", "rejected_edits"}),
    "proposer_repair": frozenset({"prompt", "raw_response"}),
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
