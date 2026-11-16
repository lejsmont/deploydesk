"""Read complete request logs into saved answers without calling a model.

Docker supplies merged text streams. Cloud Run supplies JSON entries with optional revision
names. Neither source needs model settings or a local environment file.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import subprocess
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from deploydesk.config import project_root_from
from deploydesk.llm import LLMUsage
from deploydesk.schema import Answer, AnswerTrace, SavedAnswer

logger = logging.getLogger(__name__)
DEFAULT_RESULTS_DIR = project_root_from(Path(__file__)) / "evals/results/loop"
TRACE_FIELDS = (
    "model_calls", "retrieved_chunk_ids", "act_observe_iterations", "iteration_causes",
    "validation_verdicts", "review_skipped", "review_failure_reason", "final_decision",
    "escalation_reason",
)
REQUIRED_FIELDS = (*TRACE_FIELDS, "request_id", "question_text", "answer_text", "citations",
                   "confidence", "escalated", "passages", "tool_evidence", "review_verdicts",
                   "latency_ms", "prompt_version", "answer_provider", "answer_model")
SKIP_KINDS = ("without evidence", "failed look-up join", "answer review on", "blank question", "unreadable")
# why: These limits follow Docker, Resource Manager and Cloud Run naming rules. Recheck their
# command references before changing the accepted lengths or characters.
NAME_PATTERNS = {
    "CONTAINER": r"[A-Za-z0-9][A-Za-z0-9_.-]+",
    "PROJECT": r"[a-z][a-z0-9-]{4,28}[a-z0-9]",
    "SERVICE": r"[a-z](?:[a-z0-9-]{0,47}[a-z0-9])?",
    "REGION": r"[a-z]+-[a-z]+[1-9][0-9]*",
}


def validate_name(name: str, value: str) -> None:
    """Check a Docker or Google Cloud name; raise ValueError with a setting fix if invalid."""
    if re.fullmatch(NAME_PATTERNS[name], value) is None:
        raise ValueError(f"Set {name} to a valid {'Docker container' if name == 'CONTAINER' else 'Google Cloud'} name.")


def _command(args: argparse.Namespace) -> list[str]:
    """Check the settings, then return the docker or gcloud command as a list of arguments.

    Raises:
        ValueError: If SOURCE, a name or SINCE is unusable. The message is the line to print.
    """
    if args.source not in ("docker", "cloudrun"):
        raise ValueError("Set SOURCE=docker or SOURCE=cloudrun for make loop-read-logs.")
    for name in ("CONTAINER", "PROJECT", "SERVICE"):
        validate_name(name, getattr(args, name.lower()))
    # why: SINCE is optional for Docker and required for Cloud Run. Check it before any command runs.
    if args.since or args.source == "cloudrun":
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", args.since) is None:
            raise ValueError("Set SINCE to a YYYY-MM-DD date in UTC.")
        try:
            date.fromisoformat(args.since)
        except ValueError as exc:
            raise ValueError("Set SINCE to an existing YYYY-MM-DD date in UTC.") from exc
    if args.source == "docker":
        return ["docker", "logs", *(["--since", f"{args.since}T00:00:00Z"] if args.since else []), args.container]
    # why: gcloud's default one-day freshness applies only to filters without a timestamp.
    # --order=asc keeps saved answers in request order rather than gcloud's newest-first default.
    log_filter = (f'resource.type="cloud_run_revision" AND resource.labels.service_name="{args.service}" '
                  f'AND jsonPayload.event="request_completed" AND timestamp>="{args.since}T00:00:00Z"')
    return ["gcloud", "logging", "read", log_filter, "--project", args.project,
            "--format=json", "--order=asc"]


def _require_fields(value: Any, names: tuple[str, ...]) -> None:
    """Raise KeyError for a missing field, which counts as missing evidence; ValueError if not an object."""
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    for name in names:
        if name not in value:
            raise KeyError(name)


def _objects(value: Any) -> list[dict[str, Any]]:
    """Return a list of JSON objects unchanged, or raise ValueError, which counts as unreadable."""
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError("Expected a list of JSON objects")
    return value


def _saved_answer(payload: dict[str, Any], revision: str) -> SavedAnswer:
    """Build one saved answer from one request line, or raise before saving any part of it.

    Args:
        payload: One parsed ``request_completed`` line.
        revision: The Cloud Run revision name, or ``""`` for Docker or an entry without one.

    Raises:
        KeyError: A field the saved answer needs is missing; the caller counts it as no evidence.
        ValueError: A field has the wrong shape or type; the caller counts it as unreadable.
        TypeError: Same as ValueError.
    """
    _require_fields(payload, REQUIRED_FIELDS)
    # why: Non-finite numbers would become null when saved, losing evidence or breaking the judge's reader.
    json.dumps(payload, allow_nan=False)
    request_id = payload["request_id"]
    if not isinstance(request_id, str) or not request_id.strip():
        raise ValueError("Invalid request id")
    passages = _objects(payload["passages"])
    for passage in passages:
        _require_fields(passage, ("doc_id", "chunk_id", "rank", "score", "text"))
        if not isinstance(passage["text"], str):
            raise ValueError("Missing passage text")
    for citation in _objects(payload["citations"]):
        _require_fields(citation, ("doc_id", "chunk_id"))
    tools = _objects(payload["tool_evidence"])
    for tool in tools:
        _require_fields(tool, ("name", "args", "outcome"))
        if tool["outcome"] == "ok":
            _require_fields(tool, ("data",))
            _require_fields(tool["data"], ())
    totals = payload["model_calls"]
    _require_fields(totals, ("draft", "repair", "review"))
    for total in totals.values():
        _require_fields(total, ("application_calls", "transport_attempts", "input_tokens",
                                "output_tokens", "unknown_usage_calls", "expanded_reply_calls"))
    trace = AnswerTrace.model_validate({
        **{field: payload[field] for field in TRACE_FIELDS},
        "tool_calls": [{field: tool[field] for field in ("name", "args", "outcome")} for tool in tools],
        # why: Logs keep final chunks but no search queries, review drafts, or decline detail.
        "retrieval_steps": [{"query": "", "hits": passages}] if passages else [],
        "reviews": [], "deficiency": None,
    }, strict=True)
    assert trace.model_calls is not None
    return SavedAnswer.model_validate({
        "case_id": f"log-{request_id}", "source": "log", "defect_class": "unlabeled",
        "runner": "product_live", "question": payload["question_text"],
        "answer": Answer.model_validate({
            "text": payload["answer_text"], "citations": payload["citations"],
            "confidence": payload["confidence"], "needs_escalation": payload["escalated"],
        }, strict=True),
        "trace": trace, "tool_evidence": tools,
        "usage": LLMUsage(input_tokens=sum(call.input_tokens for call in trace.model_calls.values()),
                          output_tokens=sum(call.output_tokens for call in trace.model_calls.values())),
        **{field: payload[field] for field in ("latency_ms", "prompt_version", "answer_provider", "answer_model")},
        "data_version": payload.get("data_version", ""),
        "service_revision": revision,
    }, strict=True)


def _entries(text: str, source: str, counts: Counter[str]) -> list[tuple[Any, Any]]:
    """Return (payload, revision) pairs, counting cut-off JSON lines and unusable Cloud Run entries.

    Docker output is one line per log message; Cloud Run output is one JSON list of entries.
    """
    entries: list[tuple[Any, Any]] = []
    if source == "docker":
        for line in text.splitlines():
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                # why: Uvicorn's plain text isn't a request; a cut-off JSON object is unreadable.
                if line.lstrip().startswith("{"):
                    counts["unreadable"] += 1
                continue
            entries.append((payload, ""))
        return entries
    try:
        export = json.loads(text)
        if not isinstance(export, list):
            raise ValueError("Expected a JSON list of Cloud Run entries")
        for entry in export:
            if not isinstance(entry, dict):
                counts["unreadable"] += 1
                continue
            try:
                revision = entry.get("resource", {}).get("labels", {}).get("revision_name", "")
            except AttributeError:
                counts["unreadable"] += 1
                continue
            entries.append((entry.get("jsonPayload"), revision))
    except (json.JSONDecodeError, ValueError):
        counts["unreadable"] += 1
    return entries


def _answers(
    text: str, source: str, counts: Counter[str],
    receipts: dict[str, dict[str, Any]], seen: set[str],
) -> list[SavedAnswer]:
    """Return answers with receipt labels; fill skip counts and ``seen`` with every logged request id."""
    answers: list[SavedAnswer] = []
    for payload, revision in _entries(text, source, counts):
        if not isinstance(payload, dict) or payload.get("event") != "request_completed":
            continue
        request_id = payload.get("request_id")
        if isinstance(request_id, str) and request_id.strip():
            if request_id in seen:
                counts["repeats"] += 1
                continue
            seen.add(request_id)
        if "tool_evidence_error" in payload:
            counts["failed look-up join"] += 1
            continue
        try:
            saved = _saved_answer(payload, revision)
            if not isinstance(payload["review_verdicts"], list):
                raise ValueError("Invalid answer review verdicts")
        except KeyError:
            counts["without evidence"] += 1
            continue
        except (ValueError, TypeError):
            counts["unreadable"] += 1
            continue
        # why: Check evidence first so a blank question with missing fields points to LOG_ANSWER_TEXT.
        if not saved.question.strip():
            counts["blank question"] += 1
            continue
        assert saved.trace.model_calls is not None
        # why: Every captured line has a review total, even when its call count is zero.
        if (payload["review_verdicts"] or saved.trace.review_skipped
                or saved.trace.model_calls["review"].application_calls > 0):
            counts["answer review on"] += 1
            continue
        if isinstance(request_id, str) and (receipt := receipts.get(request_id)):
            saved.case_id = receipt["case_id"]
            saved.defect_class = receipt["defect_class"]
        answers.append(saved)
    return answers


def _receipts(source: str) -> tuple[dict[str, dict[str, Any]], Path | None, list[dict[str, Any]]]:
    """Read all receipts and this source's newest rows; raise ValueError naming an unreadable file."""
    receipts: dict[str, dict[str, Any]] = {}
    newest = None
    newest_rows: list[dict[str, Any]] = []
    # why: UTC timestamps sort in run order; old receipts still identify answers in a later log read.
    for path in sorted(DEFAULT_RESULTS_DIR.glob("*-receipts.jsonl")):
        rows: list[dict[str, Any]] = []
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                _require_fields(row, ("case_id", "defect_class", "set", "source", "status", "request_id", "tries"))
                if (any(not isinstance(row[field], str) or not row[field].strip()
                        for field in ("case_id", "defect_class", "set"))
                        or row["source"] not in ("docker", "cloudrun")
                        or not isinstance(row["request_id"], str)
                        or type(row["status"]) is not int or not 100 <= row["status"] <= 599
                        or type(row["tries"]) is not int or row["tries"] < 1
                        or (row["status"] == 200 and not row["request_id"].strip())):
                    raise ValueError("Invalid receipt fields")
                rows.append(row)
                if row["request_id"]:
                    receipts[row["request_id"]] = row
        except (OSError, UnicodeError, ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"Cannot read receipts file {path.name}; check its JSON lines and receipt fields.") from exc
        # why: Only this source's newest send can be checked against this read; all files still label answers.
        if matching_rows := [row for row in rows if row["source"] == source]:
            newest = path
            newest_rows = matching_rows
    return receipts, newest, newest_rows


def main(argv: list[str] | None = None) -> int:
    """Save complete request answers from Docker or Cloud Run, with skip counts.

    Args:
        argv: Command arguments; None uses process arguments. Make settings supply defaults.

    Returns:
        0 after saving at least one answer. 1 for invalid settings, a failed command, or no answers.

    Raises:
        Exception: Unexpected errors retain their traceback. Existing output files are never replaced.
    """
    parser = argparse.ArgumentParser(description=__doc__, exit_on_error=False)
    for name, default in (("source", ""), ("container", "deploydesk"), ("project", "deploydesk"),
                          ("service", "deploydesk"), ("since", "")):
        parser.add_argument(f"--{name}", default=os.environ.get(name.upper(), default))
    try:
        args, unknown = parser.parse_known_args(argv)
        if unknown:
            raise ValueError("Unknown options; set SOURCE, CONTAINER, PROJECT, SERVICE or SINCE for make loop-read-logs.")
        command = _command(args)
        receipts, newest_receipts, newest_rows = _receipts(args.source)
    except (ValueError, argparse.ArgumentError) as exc:
        print(f"{exc}. Set SOURCE, CONTAINER, PROJECT, SERVICE and SINCE as make loop-read-logs settings."
              if isinstance(exc, argparse.ArgumentError) else str(exc))
        return 1
    try:
        # why: Docker writes request logs to stderr too. Merge at capture time to retain order.
        result = subprocess.run(command, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT if args.source == "docker" else subprocess.PIPE,
                                text=True, check=False)
    except FileNotFoundError:
        print(f"Install {command[0]} and put it on PATH, then rerun make loop-read-logs.")
        return 1
    if result.returncode:
        error = (result.stderr or result.stdout).splitlines()
        first_line = next(iter(error), "No error text returned.")
        fix = "Check CONTAINER with docker ps -a" if args.source == "docker" else "Check gcloud access, PROJECT and SERVICE"
        print(f"{command[0]} failed: {first_line}; {fix}, then rerun make loop-read-logs.")
        return 1
    counts: Counter[str] = Counter()
    seen: set[str] = set()
    answers = _answers(result.stdout, args.source, counts, receipts, seen)
    path = None
    if answers:
        DEFAULT_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%S.%fZ")
        path = DEFAULT_RESULTS_DIR / f"{timestamp}-log-{args.source}-answers.jsonl"
        # why: The judge reads the newest answers file, so one read writes one new, nonempty file.
        with path.open("x", encoding="utf-8") as stream:
            for answer in answers:
                stream.write(answer.model_dump_json() + "\n")
    logger.info("loop_logs_read", extra={"source": args.source, "answer_count": len(answers),
                                         "skip_counts": dict(counts), "results_path": str(path) if path else None})
    print(f"Answers saved: {len(answers)}.")
    if path:
        print(f"Results: {path}")
    print("Skipped lines: " + ", ".join(f"{kind} {counts[kind]}" for kind in SKIP_KINDS)
          + f". Repeated request ids dropped: {counts['repeats']}.")
    missing = [row["case_id"] for row in newest_rows
               if row["status"] == 200 and row["request_id"] not in seen]
    if missing:
        assert newest_receipts is not None
        print(f"Missing log lines: {len(missing)} from {newest_receipts.name}: {', '.join(missing)}.")
    if not answers:
        if not any(counts.values()):
            print("No request lines in these logs yet. Ask the service a question, then run make loop-read-logs again.")
        # why: Repeated copies of an evidence-free request still need the same text-setting fix.
        elif counts["without evidence"] and not any(counts[kind] for kind in SKIP_KINDS if kind != "without evidence"):
            print("Set LOG_ANSWER_TEXT=true on the service, ask it questions, then run make loop-read-logs again.")
        else:
            print("No answer could be saved; the skipped lines above say why.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
