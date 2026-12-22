"""Send a question set to the service after a cost estimate, saving receipts for the log reader."""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import subprocess
from collections import Counter
from datetime import UTC, datetime
from time import sleep
from urllib.parse import urlsplit

import httpx

from deploydesk.config import (
    configured_api_key,
    configured_live_eval_input_cost_per_mtok,
    configured_live_eval_output_cost_per_mtok,
    load_local_env,
)
from deploydesk.offline.eval import PROJECT_ROOT, load_adjudication_cases
from prompt_loop.answer import (
    DEFAULT_RESULTS_DIR,
    ESTIMATED_INPUT_TOKENS,
    ESTIMATED_OUTPUT_TOKENS,
)
from prompt_loop.read_logs import validate_name

logger = logging.getLogger(__name__)
# why: The guide runs Docker with -p 8080:8080; recheck docs/running.md if that mapping changes.
DOCKER_ADDRESS = "http://localhost:8080"
# why: Leave time beyond the service's 120-second limit; re-measure its limit and network delay before changing this.
REQUEST_TIMEOUT_SECONDS = 150.0
# why: Three retries tolerate a short request-budget wait; re-measure budget refusals before increasing paid-run delays.
MAX_RETRIES = 3


def _client(source: str) -> httpx.Client:
    """Build the run's HTTP client with time for the service to return its own timeout."""
    # why: A proxy must not receive the API key sent over HTTP to the local container.
    return httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS, trust_env=source != "docker")


def _cloud_value(command: list[str]) -> str:
    """Capture one gcloud value without exposing its output in errors; raise ValueError on failure."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise ValueError("Install gcloud and put it on PATH, then run make loop-send again.") from exc
    if result.returncode or not result.stdout.strip():
        raise ValueError("gcloud failed; check gcloud auth login, PROJECT, SERVICE, REGION and permission to invoke the service.")
    return result.stdout.strip()


def _destination(args: argparse.Namespace) -> tuple[str, dict[str, str]]:
    """Return the address and Google header, or raise ValueError without printing credentials."""
    if args.source == "docker":
        return DOCKER_ADDRESS, {}
    address = _cloud_value(["gcloud", "run", "services", "describe", args.service,
                            "--project", args.project, "--region", args.region,
                            "--format=value(status.url)"])
    url = urlsplit(address)
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.query or url.fragment or url.path not in ("", "/")):
        raise ValueError("gcloud returned no usable service address; check PROJECT, SERVICE and REGION.")
    token = _cloud_value(["gcloud", "auth", "print-identity-token"])
    return address.rstrip("/"), {"Authorization": f"Bearer {token}"}


def _post(client: httpx.Client, address: str, headers: dict[str, str], question: str) -> tuple[httpx.Response, int]:
    """Post one question, waiting after budget refusals; return the last response and attempt count."""
    attempt = 0
    while True:
        attempt += 1
        response = client.post(f"{address}/query", json={"question": question}, headers=headers)
        if response.status_code != 429 or attempt > MAX_RETRIES:
            return response, attempt
        # why: The service returns Retry-After as whole seconds; refuse an unusable value instead of retrying immediately.
        wait = response.headers.get("Retry-After", "")
        if re.fullmatch(r"[0-9]+", wait) is None:
            raise ValueError("The service returned 429 without Retry-After seconds; check the service's request budget.")
        sleep(float(wait))


def main(argv: list[str] | None = None) -> int:
    """Estimate cost, then send confirmed questions in file order and save finished receipts.

    Args:
        argv: Command arguments; None reads process arguments. Make exports setting defaults.

    Returns:
        0 for an estimate or a run where every question got 200; 1 for refusals or stopped runs.
        A stopped run keeps its completed receipts and removes an empty file.

    Raises:
        OSError: Receipt storage failed. Existing files are never replaced.
    """
    parser = argparse.ArgumentParser(description=__doc__, exit_on_error=False)
    for name, default in (("source", ""), ("set", "fresh_adjudication"), ("confirm", ""),
                          ("project", "deploydesk"), ("service", "deploydesk"),
                          ("region", "europe-central2")):
        parser.add_argument(f"--{name}", default=os.environ.get(name.upper(), default))
    try:
        args, unknown = parser.parse_known_args(argv)
        if unknown:
            raise ValueError("Set SOURCE, SET, PROJECT, SERVICE, REGION or CONFIRM for make loop-send.")
        if args.source not in ("docker", "cloudrun"):
            raise ValueError("Set SOURCE=docker or SOURCE=cloudrun for make loop-send.")
        if re.fullmatch(r"[A-Za-z0-9_-]+", args.set) is None:
            raise ValueError("SET must be a question-set name without a folder or extension.")
        if args.source == "cloudrun":
            for name in ("PROJECT", "SERVICE", "REGION"):
                validate_name(name, getattr(args, name.lower()))
    except (ValueError, argparse.ArgumentError) as exc:
        print(str(exc) if isinstance(exc, ValueError) else
              "Set valid SOURCE, SET, PROJECT, SERVICE, REGION and CONFIRM values for make loop-send.")
        return 1
    load_local_env()
    try:
        cases = load_adjudication_cases(PROJECT_ROOT / "evals/datasets" / f"{args.set}.jsonl")
    except (OSError, ValueError):
        print(f"Cannot read question set evals/datasets/{args.set}.jsonl; check SET and its question rows.")
        return 1
    try:
        api_key = configured_api_key()
        input_price = configured_live_eval_input_cost_per_mtok()
        output_price = configured_live_eval_output_cost_per_mtok()
    except ValueError as exc:
        print(f"{exc}. Run make loop-check to see every missing setting.")
        return 1
    cost = len(cases) * (ESTIMATED_INPUT_TOKENS * input_price
                         + ESTIMATED_OUTPUT_TOKENS * output_price) / 1_000_000
    print(f"Estimated answer cost: ${cost:.4f} for {len(cases)} questions; the service's own answer model answers them.", flush=True)
    print(f"Estimate uses {ESTIMATED_INPUT_TOKENS} input and {ESTIMATED_OUTPUT_TOKENS} output tokens per answer; "
          f"prices: ${input_price:g} input and ${output_price:g} output per million tokens.", flush=True)
    if args.confirm != "1":
        print("No questions sent. Run with CONFIRM=1 to send them.")
        return 0
    try:
        address, google_header = _destination(args)
    except ValueError as exc:
        print(exc)
        return 1
    headers = {"X-API-Key": api_key, **google_header}
    DEFAULT_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%S.%fZ")
    path = DEFAULT_RESULTS_DIR / f"{timestamp}-{args.set}-receipts.jsonl"
    # why: Reserve a new run before sending anything, so no paid question can replace an earlier receipt.
    stream = path.open("x", encoding="utf-8")
    counts: Counter[int] = Counter()
    try:
        with stream, _client(args.source) as client:
            for case in cases:
                try:
                    response, tries = _post(client, address, headers, case.question)
                except httpx.RequestError:
                    fix = " Is the container running? Check docker ps." if args.source == "docker" else " Check the service and network."
                    print(f"Cannot reach {address}; connection failed or timed out.{fix}")
                    break
                except ValueError as exc:
                    print(exc)
                    break
                if response.status_code == 401:
                    print("API_KEY was refused; set it to the key the service uses.")
                    break
                if response.status_code == 403:
                    print("Run gcloud auth login and check permission to invoke the service.")
                    break
                request_id = response.headers.get("X-Request-Id", "")
                if response.status_code == 200 and not request_id.strip():
                    print("The service returned no X-Request-Id; run service code that returns request ids before sending more questions.")
                    break
                stream.write(json.dumps({"case_id": case.id, "defect_class": case.defect_class,
                                         "set": args.set, "source": args.source,
                                         "status": response.status_code, "request_id": request_id,
                                         "tries": tries}) + "\n")
                # why: Preserve each completed question even when a later request stops the run.
                stream.flush()
                counts[response.status_code] += 1
    finally:
        if not counts:
            path.unlink(missing_ok=True)
        print(f"Answered: {counts[200]}. Refused by the request budget: {counts[429]}. "
              f"Other statuses: {sum(counts.values()) - counts[200] - counts[429]}.")
        if counts:
            print(f"Receipts: {path}")
        logger.info("loop_questions_sent", extra={"source": args.source, "status_counts": dict(counts),
                                                  "receipts_path": str(path) if counts else None})
    return int(counts[200] != len(cases))


if __name__ == "__main__":
    raise SystemExit(main())
