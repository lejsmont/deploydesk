"""Check the live routes without sending a real access code or printing private details."""

import json
import os
import re
import secrets
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from upload import DOMAIN_NAME

# why: The expected JSON replies hold one field. Review their size before raising this limit.
_BODY_LIMIT = 4096


def gateway_origin() -> str:
    """Return the gateway's HTTPS address, or raise ValueError with a fixed repair message."""
    origin = os.environ.get("DEMO_GATEWAY_URL", "")
    host = origin.removeprefix("https://")
    # why: Another service's address could refuse too, and the check would pass.
    if (
        not origin.startswith("https://") or not DOMAIN_NAME.fullmatch(host)
        or not host.startswith("deploydesk-gateway-") or not host.endswith(".run.app")
    ):
        raise ValueError("Set DEMO_GATEWAY_URL in .env to https://deploydesk-gateway-<...>.run.app.")
    return origin


@dataclass(frozen=True)
class _Reply:
    """Keep the status, parsed JSON and elapsed seconds. Status zero means no status was read."""

    status: int = 0
    body: object = None
    seconds: float = 0.0

    @property
    def reason(self) -> object:
        """Return the JSON reason, or the word none if the reply has no reason field."""
        return self.body.get("reason", "none") if isinstance(self.body, dict) else "none"


def _json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value = dict(pairs)
    # why: Two switch values could choose different run checks depending on which a decoder keeps.
    if len(value) != len(pairs):
        raise ValueError("Repeated JSON field")
    return value


def _invalid_constant(_: str) -> None:
    raise ValueError("Invalid JSON number")


def _request(
    url: str, *, curl_args: list[str], environment: dict[str, str],
    origin: str = "", body: dict[str, object] | None = None,
) -> _Reply:
    args = [*curl_args, "--max-filesize", str(_BODY_LIMIT), "--write-out", "%{http_code} %{time_total}"]
    if origin:
        args += ["-H", f"Origin: {origin}"]
    if body is not None:
        args += ["-H", "Content-Type: application/json", "--data-binary", "@-"]
    # why: A second try could count the same wrong code twice against the visitor's address.
    try:
        with tempfile.TemporaryDirectory() as folder:
            # why: Older curl versions can download more than --max-filesize when no size was
            # sent in the headers. Read at most 4 KiB from a file in a private temporary folder.
            file = Path(folder) / "reply"
            file.touch()
            result = subprocess.run(
                [*args, "--output", str(file), "--url", url],
                input=json.dumps(body).encode() if body is not None else b"",
                env=environment, capture_output=True, check=False, timeout=35,
            )
            match = re.fullmatch(rb"(\d{3}) (\d+\.\d+)", result.stdout)
            if match is None:
                return _Reply()
            status, seconds = int(match[1]), float(match[2])
            if result.returncode or file.stat().st_size > _BODY_LIMIT:
                return _Reply(status)
            with file.open("rb") as source:
                raw = source.read(_BODY_LIMIT)
    except (OSError, subprocess.TimeoutExpired):
        return _Reply()
    try:
        return _Reply(status, json.loads(raw, object_pairs_hook=_json_object, parse_constant=_invalid_constant), seconds)
    except (ValueError, RecursionError):
        return _Reply(status)


def check_live(site: str, gateway: str, *, curl_args: list[str], environment: dict[str, str]) -> int:
    """Check the live routes with curl once each, and return the number of failed checks.

    Both addresses have already been checked. If the status reply fails, skip the three run
    checks that depend on the switch. Count replies with reason code_not_accepted as failed attempts.
    """
    wrong_code, address_code = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
    replies: list[_Reply] = []

    def request(url: str, *, origin: str = "", body: dict[str, object] | None = None) -> _Reply:
        reply = _request(url, curl_args=curl_args, environment=environment, origin=origin, body=body)
        replies.append(reply)
        return reply

    def report(label: str, passed: bool, reply: _Reply) -> int:
        print(f"{label}: {'passed' if passed else 'FAILED'}.")
        if not passed:
            reason = reply.reason
            # why: A faulty reply could repeat one of the submitted tokens in its reason.
            shown = reason if (
                isinstance(reason, str) and re.fullmatch(r"[a-z_]{1,40}", reason)
                and wrong_code not in reason and address_code not in reason
            ) else "other"
            print(f"Reply: status {reply.status}, reason {shown}.")
        return int(not passed)

    def refusal(reply: _Reply, status: int, reason: str) -> int:
        return report(f"Status {status}, {reason}", reply.status == status and reply.reason == reason, reply)

    print("\nCheck: https://<site>/live/status.")
    status = request(site + "/live/status")
    live = status.body.get("live") if isinstance(status.body, dict) else None
    valid_status = status.status == 200 and isinstance(live, bool) and status.body == {"live": live}
    failed = report("Status 200", valid_status, status)
    if valid_status:
        print(f"Live mode: {'on' if live else 'off'}.")
        print(f"Seconds to reply: {status.seconds:.1f}.")

    print("\nCheck: https://<site>/live/status from another origin.")
    failed += refusal(request(site + "/live/status", origin="https://example.com"), 403, "origin_not_allowed")

    if valid_status:
        run = site + "/live/run"
        question: dict[str, object] = {"question": "Hosting check.", "answer_review": False}
        for label, url, body, expected in (
            ("without a code", run, question, (403, "code_not_accepted")),
            ("with a wrong code", run, question | {"code": wrong_code}, (403, "code_not_accepted")),
            ("with a code in the address", run + "?code=" + address_code, {}, (400, "code_in_address")),
        ):
            print(f"\nCheck: https://<site>/live/run {label}.")
            reply = request(url, origin=site, body=body)
            failed += refusal(reply, *(expected if live else (503, "switched_off")))
    else:
        print("\nRun checks: skipped, because the status route failed.")

    print("\nCheck: <gateway>/live/status without the Worker's secret.")
    failed += refusal(request(gateway + "/live/status"), 403, "forbidden")
    if any(reply.reason == "too_many_attempts" for reply in replies):
        print("\nThe gateway has blocked your address. make live-blocks lists the block, and make live-unblock lifts it.")
    attempts = sum(reply.reason == "code_not_accepted" for reply in replies)
    print(f"\nFailed attempts this check added for your address: {attempts}.")
    return failed
