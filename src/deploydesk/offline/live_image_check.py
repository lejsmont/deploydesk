"""Run the live service's image on this computer with no connection to the network."""

from __future__ import annotations

import os
import subprocess
import sys
import time
import uuid
from collections.abc import Sequence

import httpx

from deploydesk.offline.live_service_check import CheckUnavailable, read_settings

IMAGE = "deploydesk:live-check"
PLACEHOLDER_SECRETS = {name: "local-check" for name in ("API_KEY", "LLM_API_KEY", "REVIEWER_API_KEY")}
# why: Allow a slow start under amd64 emulation. Re-measure the start time before changing this.
STARTUP_SECONDS = 240
# why: Re-measure health response times and Docker start times before changing these waits.
HTTP_TIMEOUT = 10
POLL_SECONDS = 2
# why: These are the four HTTP checks' expected results and the command's shell exit codes.
# Recheck the live service's replies and docs/running.md before changing them.
OK = 200
UNAUTHORIZED = 401
TOO_LONG = 422
NOT_FOUND = 404
FAILED = 1


def _ready(client: httpx.Client) -> bool:
    deadline = time.monotonic() + STARTUP_SECONDS
    while True:
        try:
            response = client.get("/health")
            if response.status_code == OK:
                return response.json().get("ready") is True
        except httpx.RequestError:
            pass
        except (ValueError, AttributeError):
            return False
        if time.monotonic() >= deadline:
            return False
        time.sleep(POLL_SECONDS)


def _refused(client: httpx.Client, path: str, body: dict[str, str], status: int, *,
             headers: dict[str, str] | None = None, reason: str | None = None) -> bool:
    try:
        response = client.post(path, json=body, headers=headers)
        return response.status_code == status and (
            reason is None or response.json().get("detail") == {"reason": reason}
        )
    except (httpx.RequestError, ValueError, AttributeError):
        return False


def _result(label: str, passed: bool, expected: str) -> bool:
    print(f"{label}: {expected if passed else 'FAILED'}.")
    return passed


def _probe() -> int:
    # why: The host runs this in the container; network=none leaves only its own loopback address.
    with httpx.Client(base_url="http://127.0.0.1:8080", timeout=HTTP_TIMEOUT, trust_env=False) as client:
        headers = {"X-API-Key": os.environ["API_KEY"]}
        results = [
            _result("Health", _ready(client), "status 200, ready true"),
            _result("Calls without API key", _refused(client, "/query/stream", {"question": " "}, UNAUTHORIZED),
                    "status 401"),
            _result("Question over the length limit", _refused(
                client, "/query/stream", {"question": "x" * (int(os.environ["QUESTION_MAX_CHARS"]) + 1)},
                TOO_LONG, headers=headers, reason="question_too_long",
            ), "status 422, question_too_long"),
            _result("Ticket request approval", _refused(
                client, "/proposals/00000000-0000-0000-0000-000000000000/approve", {"actor": "local-check"},
                NOT_FOUND, headers=headers, reason="ticket_requests_not_kept",
            ), "status 404, ticket_requests_not_kept"),
        ]
    return 0 if all(results) else FAILED


def _run_image(settings: dict[str, str]) -> int:
    subprocess.run(["docker", "build", "--platform", "linux/amd64", "--tag", IMAGE, "."], check=True)
    name = f"deploydesk-live-check-{uuid.uuid4().hex}"
    env_flags = [arg for key, value in (settings | PLACEHOLDER_SECRETS).items() for arg in ("--env", f"{key}={value}")]
    result = FAILED
    try:
        subprocess.run([
            "docker", "run", "--detach", "--platform", "linux/amd64", "--network", "none", "--name", name,
            *env_flags, IMAGE,
        ], check=True, capture_output=True)
        completed = subprocess.run([
            "docker", "exec", name, "python", "-m", "deploydesk.offline.live_image_check", "--probe",
        ], check=False)
        result = completed.returncode
    finally:
        # why: A failed probe or interrupted run must not leave the container behind.
        cleanup = subprocess.run(["docker", "rm", "--force", name], check=False, capture_output=True)
        if cleanup.returncode:
            print("Container removal: failed. Check Docker for the live check container.")
            result = FAILED
    return result


def main(argv: Sequence[str] | None = None) -> int:
    """Build and check the image, or run the probes inside it when passed --probe.

    Return 0 only when all four checks and container removal succeed, otherwise 1.
    The probes use the environment that the host read from the deploy's settings file.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--probe"]:
        return _probe()
    if args:
        print("Use make live-image-check.")
        return FAILED
    try:
        return FAILED if _run_image(read_settings()) else 0
    except CheckUnavailable as exc:
        print(str(exc))
    except (OSError, subprocess.SubprocessError):
        print("Image check: unavailable. Check Docker and the image build.")
    return FAILED


if __name__ == "__main__":
    raise SystemExit(main())
