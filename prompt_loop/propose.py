"""Ask the proposer for prompt edits, one call per group, for the failures a person marked real.

``make loop-propose`` prints a cost estimate, and calls the model only with ``CONFIRM=1``. Each
group gets one call, plus one repair call when the reply can't be read. The proposer sees each
question as a label such as ``q1``, not as its id. When a reply passes the check on the whole
reply, code checks each edit and records it in the history file as ``suggested`` or ``refused``.
Each group's outcome becomes one line of the proposals file. No prompt file changes here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import re
import shlex
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deploydesk.config import LLMSettings, load_local_env
from deploydesk.llm import (
    LLMClient,
    LLMTruncationError,
    build_llm_client,
    extract_json_object,
)
from deploydesk.prompting import (
    ANSWER_PROMPT_FILES,
    TrustedPromptText,
    prompt_version,
    render_prompt,
)
from deploydesk.schema import JudgeCaseResult, SavedAnswer
from prompt_loop import edit_checks, group, history, review, settings
from prompt_loop.judge import DEFAULT_RESULTS_DIR

# why: One proposer call on 2026-10-25, anthropic claude-opus-5-5, used 9,119 input tokens. Its mostly
# JSON prompt counted as about 6,880 at four characters per token. Re-measure after more calls.
CHARS_PER_TOKEN = 3
# why: Room for several short edits in JSON. Re-measure reply lengths and cut-off replies after the first
# paid run.
PROPOSER_MAX_OUTPUT_TOKENS = 4096
PROPOSER_FILES = ("proposer.txt", "proposer_repair.txt")
logger = logging.getLogger(__name__)


def _rejected_edits(rows: list[history.Row], labels: dict[str, str]) -> list[dict[str, Any]]:
    """Return the earlier rejected edits whose targets include a question in this group.

    An edit counts as rejected when its newest ``fix_decision`` says reject, or it has a
    ``rejected`` row. Reasons come from both. Targets are shown as this group's labels only.
    """
    decisions = {row["change_id"]: row for row in rows if row["kind"] == "fix_decision"}
    rejected: dict[str, list[history.Row]] = {}
    for row in rows:
        if row["kind"] == "rejected":
            rejected.setdefault(row["change_id"], []).append(row)
    result = []
    for row in rows:
        if row["kind"] != "suggested":
            continue
        targets = [label for label, question in labels.items() if question in row["targets"]]
        decision = decisions.get(row["change_id"])
        reasons = [item.get("reason", "") for item in rejected.get(row["change_id"], [])]
        if decision is not None and decision["approved"] is False:
            reasons.insert(0, decision["reason"])
        if targets and (reasons or row["change_id"] in rejected):
            result.append({key: row[key] for key in ("file", "old_text", "new_text")} | {
                "targets": targets, "rejection_reason": "\n".join(dict.fromkeys(reasons)),
            })
    return result


def _build_prompt(item: group.Group, failures: list[group.Failure], answers: list[SavedAnswer],
                  judges: dict[int, JudgeCaseResult], texts: dict[str, str],
                  rows: list[history.Row], labels: dict[str, str]) -> str:
    """Return the proposer's prompt for one group, with every value escaped by the renderer.

    It holds the group's real failures with their evidence, the text of each prompt file they used,
    and the earlier rejected edits. ``labels`` maps ``q1``, ``q2``… to question ids. The prompt names
    questions only by label; text inside the evidence goes as written.
    """
    reverse = {question: label for label, question in labels.items()}
    evidence = []
    for failure in failures:
        answer, judge = answers[failure.answer_index], judges[failure.answer_index]
        cited = {(citation.doc_id, citation.chunk_id) for citation in answer.answer.citations}
        passages = [{"document": hit.doc_id, "passage": hit.chunk_id, "rank": hit.rank,
                     "cited": (hit.doc_id, hit.chunk_id) in cited, "text": hit.text}
                    for step in answer.trace.retrieval_steps for hit in step.hits]
        evidence.append(dict(question=reverse[failure.question_id], kinds=failure.kinds,
                             question_text=answer.question, answer_text=answer.answer.text,
                             answer_handed_off=answer.answer.needs_escalation,
                             judge_says_person_needed=judge.judge_needs_escalation,
                             judge_reason=judge.reason, passages=passages,
                             look_ups=answer.tool_evidence, prompt_files_used=failure.prompt_files))
    used = {name for failure in failures for name in failure.prompt_files}
    baseline = {row["file"]: row["text"] for row in rows if row["kind"] == "baseline"}
    files = [dict(file=name, characters_left=max(0, edit_checks.MAX_FILE_GROWTH -
                                                (len(texts[name]) - len(baseline[name]))),
                  text=texts[name]) for name in ANSWER_PROMPT_FILES if name in used]
    return render_prompt("proposer", {
        "kind": item.kind, "topic": item.topic or "none", "edit_limit": str(edit_checks.MAX_EDIT_GROWTH),
        "failures": json.dumps(evidence, ensure_ascii=False),
        "prompt_files": json.dumps(files, ensure_ascii=False),
        "rejected_edits": json.dumps(_rejected_edits(rows, labels), ensure_ascii=False),
    })


def _retry_prompt(prompt: str, raw_response: str) -> str:
    """Return the repair prompt: the earlier prompt as it was sent, then the unreadable reply, escaped."""
    return render_prompt("proposer_repair", {"raw_response": raw_response}, trusted={
        "prompt": TrustedPromptText("prompt", prompt),
    })


def _generate_reply(client: LLMClient, prompt: str) -> tuple[edit_checks.ProposerReply | None, str]:
    """Return the parsed reply, or ``None`` and a one-line reason, after at most two calls.

    A cut-off reply gets the same repair call as unreadable JSON. Any other client error stops the
    group, and only the error's type name goes into the saved reason.
    """
    for repair in (False, True):
        raw_response = ""
        try:
            raw_response = client.generate(prompt)
        except LLMTruncationError:
            pass
        except Exception as exc:
            return None, f"Proposer model client error: {type(exc).__name__}."
        try:
            return edit_checks.ProposerReply.model_validate_json(extract_json_object(raw_response)), ""
        except ValueError:
            if not repair:
                prompt = _retry_prompt(prompt, raw_response)
    return None, "The reply was unreadable after one repair call."


def _map_reply(reply: edit_checks.ProposerReply, labels: dict[str, str]) -> edit_checks.ProposerReply:
    """Return question ids for target labels and known whole-word labels in reasons.

    Unknown target labels fail the reply check. Unknown labels in reasons stay as written.
    """
    def reason(text: str) -> str:
        # why: One substitution leaves inserted ids intact when they contain another label.
        return re.sub(r"\b\w+\b", lambda match: labels.get(match[0], match[0]), text)

    def question(label: str) -> str:
        # why: A model returning an actual question id must not bypass the label-only contract.
        return labels[label] if label in labels else f"unknown label: {label}"
    return edit_checks.ProposerReply(
        edits=[edit.model_copy(update={"targets": [question(label) for label in edit.targets],
                                      "reason": reason(edit.reason)}) for edit in reply.edits],
        not_addressed=[item.model_copy(update={"question": question(item.question), "reason": reason(item.reason)})
                       for item in reply.not_addressed],
    )


def _estimate(prompts: list[str], skipped: int, configuration: LLMSettings,
              input_price: float, output_price: float) -> None:
    """Print the three estimate lines, rounding each dollar amount up to four decimal places.

    Input tokens are the prompts' characters divided by ``CHARS_PER_TOKEN``. Each reply counts the
    full reply limit. The repair figure adds one repair call per group.
    """
    inputs = sum(len(prompt) / CHARS_PER_TOKEN for prompt in prompts)
    outputs = len(prompts) * PROPOSER_MAX_OUTPUT_TOKENS
    cost = (inputs * input_price + outputs * output_price) / 1_000_000
    repaired = cost + ((inputs + outputs) * input_price + outputs * output_price) / 1_000_000
    print(f"Groups to send: {len(prompts)}. Groups with no failure marked real: {skipped}.")
    print(f"Estimated cost: about ${math.ceil(cost * 10_000) / 10_000:.4f}, or "
          f"${math.ceil(repaired * 10_000) / 10_000:.4f} if every group needs its repair call; "
          f"{configuration.provider}/{configuration.model}.")
    print(f"Estimate uses about {CHARS_PER_TOKEN} characters per token for each prompt, and the full reply limit of "
          f"{PROPOSER_MAX_OUTPUT_TOKENS} tokens for each reply; prices: ${input_price:g} input and "
          f"${output_price:g} output per million tokens.")


def main(argv: list[str] | None = None) -> int:
    """Run ``make loop-propose``: refuse, or print the estimate, then call the model with ``--confirm 1``.

    Returns 0 for an estimate, or when every group sent got a usable reply. Returns 1 after a
    one-line refusal, or when any group's reply was unreadable or refused. Each group's outcome is
    saved as soon as it finishes. ``--results``, ``--history`` and ``--prompts`` let tests use copies.
    The command prints git commands for the history file, and never runs them.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", default="")
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--history", type=Path, default=history.DEFAULT_HISTORY_PATH)
    parser.add_argument("--prompts", type=Path, default=history.DEFAULT_PROMPT_DIR)
    args = parser.parse_args(argv)
    try:
        saved, groups_path = group.newest_groups(args.results)
        data = groups_path.read_bytes()
        answers, judges = review.load_sources(saved)
        choices = review.problem_answers(groups_path, args.history)
        remaining = len({failure.answer_index for failure in saved.failures} - choices.keys())
        if remaining:
            raise ValueError(f"Failures still without an answer on page 1: {remaining}. Answer them with "
                             "make loop-review, then run make loop-propose again.")
        real = {failure.answer_index: failure for failure in saved.failures if choices[failure.answer_index]}
        if not real:
            print("No failure is marked real, so no prompt edit is needed.")
            return 0
        texts = history.check_replay(args.history, args.prompts)
        rows = history.check_chain(args.history)
        draw = history.held_out_draw(rows, saved.answers_sha256)
        if draw is None:
            raise ValueError("These saved answers have no held-out draw; run make loop-split SEED=<number> before make loop-propose.")
        held_ids = set(draw["question_ids"])
        held_texts = {group.question_hash(answer.question) for answer in answers if answer.case_id in held_ids}
        real_texts = {group.question_hash(answers[failure.answer_index].question) for failure in real.values()}
        # why: A typed copy can reveal held-out text under a different question id.
        if held_ids & {failure.question_id for failure in real.values()} or held_texts & real_texts:
            raise ValueError("A held-out question is among the failures to send; stop and check the draw and groups before make loop-propose.")
        load_local_env()
        provider = settings.configured_proposer_provider()
        if provider != "anthropic":
            raise ValueError("make loop-propose supports only PROPOSER_PROVIDER=anthropic; "
                             "set it in .env, or leave it blank.")
        try:
            configuration = LLMSettings(provider=provider, model=settings.configured_proposer_model(),
                                        api_key=settings.configured_proposer_api_key(), base_url=None,
                                        max_output_tokens=PROPOSER_MAX_OUTPUT_TOKENS, extra_params={}, role="proposer")
            input_price = settings.configured_proposer_input_cost_per_mtok()
            output_price = settings.configured_proposer_output_cost_per_mtok()
        except ValueError as exc:
            raise ValueError(f"{str(exc).rstrip('.')}. Run make loop-check to see every missing setting.") from exc
        path = review.proposals_path(groups_path)
        previous = review.proposal_rows(path)
        real_groups = [item for item in saved.groups if any(index in real for index in item.failures)]
        pending = [item for item in real_groups if previous.get(item.id, {}).get("status") != "proposed"]
        if not pending:
            print("Every group already has a usable reply. Review the prompt edits with make loop-review.")
            return 0
        prepared = []
        for item in pending:
            failures = [real[index] for index in sorted(item.failures) if index in real]
            questions = list(dict.fromkeys(failure.question_id for failure in failures))
            labels = {f"q{index}": question for index, question in enumerate(questions, 1)}
            prepared.append((item, failures, labels, _build_prompt(item, failures, answers, judges, texts, rows, labels)))
    except (ValueError, OSError) as exc:
        print(str(exc).replace("\n", " "))
        return 1
    _estimate([entry[3] for entry in prepared], len(saved.groups) - len(real_groups), configuration, input_price, output_price)
    if args.confirm != "1":
        print("No prompt edits requested. Run with CONFIRM=1 to call the proposer model.")
        return 0
    client = None
    client_error = ""
    try:
        client = build_llm_client(configuration)
    except Exception as exc:
        client_error = f"Proposer model client error: {type(exc).__name__}."
    failed = wrote = suggested = False
    version = prompt_version(file_names=PROPOSER_FILES)
    for item, failures, labels, prompt in prepared:
        usage: dict[str, int | None] = dict(input_tokens=0, output_tokens=0)
        reply, detail = None, client_error
        if client is not None:
            try:
                before = client.usage
                reply, detail = _generate_reply(client, prompt)
                after = client.usage
                usage = dict(input_tokens=after.input_tokens - before.input_tokens,
                             output_tokens=after.output_tokens - before.output_tokens)
                if any(count is not None and count < 0 for count in usage.values()):
                    raise RuntimeError("Proposer model usage counters moved backwards.")
            except Exception as exc:
                reply, detail = None, f"Proposer model client error: {type(exc).__name__}."
                # why: A provider may omit usage after billing a call; zero would claim the call was free.
                usage = dict(input_tokens=None, output_tokens=None)
        status = "unreadable"
        changes: list[history.Row] = []
        not_addressed: list[dict[str, str]] = []
        if reply is not None:
            mapped = _map_reply(reply, labels)
            refusal = edit_checks.check_reply(mapped, failures)
            if refusal is not None:
                status, detail = "refused", refusal.detail
            else:
                changes = [edit_checks.record_edit(edit, failures, history_path=args.history, prompt_dir=args.prompts)
                           for edit in mapped.edits]
                not_addressed = [dict(question_id=entry.question, reason=entry.reason) for entry in mapped.not_addressed]
                status = "proposed"
        row = dict(group_id=item.id, kind=item.kind, topic=item.topic, status=status, detail=detail,
                   labels=labels, failures_sent=[failure.answer_index for failure in failures],
                   change_ids=[change["change_id"] for change in changes], not_addressed=not_addressed,
                   proposer_provider=provider, proposer_model=configuration.model, proposer_prompt_version=version,
                   groups_file=history.display_path(groups_path), groups_sha256=hashlib.sha256(data).hexdigest(),
                   usage=usage,
                   recorded_at=datetime.now(UTC).isoformat())
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        logger.info("loop_proposer_group_saved", extra={"group_id": item.id, "status": status, "proposals_path": str(path)})
        count = sum(change["kind"] == "suggested" for change in changes)
        prefix = f"{item.kind} / {item.topic or 'no topic'}."
        if status == "unreadable":
            print(f"{prefix} No usable reply.")
        elif status == "refused":
            print(f"{prefix} Reply refused: {detail}")
        else:
            print(f"{prefix} Prompt edits suggested: {count}. Prompt edits refused: {len(changes) - count}. Not addressed: {len(not_addressed)}.")
        failed |= status != "proposed"
        wrote |= bool(changes)
        suggested |= count > 0
    print(f"Proposals file: {path}")
    if wrote:
        print(shlex.join(["git", "add", "--", history.display_path(args.history)]))
        print(shlex.join(["git", "commit", "-m", f"Record suggested prompt edits for {groups_path.name}"]))
    if suggested:
        print("Next: review the prompt edits with make loop-review.")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
