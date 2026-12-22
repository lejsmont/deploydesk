"""Check the live Cloud Run service without reading secrets or changing cloud resources."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import httpx
import yaml  # type: ignore[import-untyped]  # why: PyYAML is locked; the check validates its output.

SETTINGS_FILE = Path("dev/live-mode/service-env.yaml")
SECRET_NAMES = {
    "API_KEY": "deploydesk-live-api-key",
    "LLM_API_KEY": "deploydesk-llm-key",
    "REVIEWER_API_KEY": "deploydesk-llm-key",
}
# why: The gateway reserves money using the defaults of these settings.
RESERVATION_LIMITS = {
    "MAX_REPAIRS", "MAX_REVISIONS", "LLM_TRUNCATION_MAX_OUTPUT_TOKENS",
    "LLM_MAX_OUTPUT_TOKENS", "REVIEWER_MAX_OUTPUT_TOKENS",
}
# why: Allow a cold start and an identity check. Re-measure their times before changing this.
COMMAND_TIMEOUT = 120
# why: These are the command's documented exit codes. Recheck the Makefile, docs/running.md
# and the tests before changing them.
FAILED = 1
UNAVAILABLE = 2


class CheckUnavailable(Exception):
    """Carry a fixed repair message when the service check cannot run."""


def read_settings() -> dict[str, str]:
    """Read the deploy's YAML strings, raising CheckUnavailable for an invalid file.

    The image and service checks both use this file. It must contain only plain settings.
    """
    try:
        settings = yaml.safe_load(SETTINGS_FILE.read_text(encoding="utf-8"))
        if (
            not isinstance(settings, dict)
            or not all(isinstance(k, str) and isinstance(v, str) for k, v in settings.items())
            or not settings.get("QUESTION_MAX_CHARS", "").isdecimal()
            or int(settings["QUESTION_MAX_CHARS"]) <= 0
            or settings.keys() & (SECRET_NAMES.keys() | RESERVATION_LIMITS | {"DATABASE_URL"})
        ):
            raise ValueError
    except (OSError, ValueError, yaml.YAMLError):
        raise CheckUnavailable("Settings file: unreadable or invalid. Check service-env.yaml.") from None
    return settings


def _gcloud(*args: str) -> str:
    # why: A command's error or a timeout can repeat its output, including an identity token.
    try:
        completed = subprocess.run(
            ["gcloud", *args], check=True, capture_output=True, text=True, timeout=COMMAND_TIMEOUT,
            env={**os.environ, "CLOUDSDK_CORE_LOG_HTTP": "false"},
        )
    except (OSError, subprocess.SubprocessError):
        raise CheckUnavailable("Google Cloud read: unavailable. Check gcloud, login, and service name.") from None
    return completed.stdout


def _object(raw: str) -> dict[str, Any]:
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError
    return value


def _result(label: str, passed: bool, detail: str = "passed") -> bool:
    print(f"{label}: {detail if passed else 'FAILED'}.")
    return passed


def _check_revision(service: dict[str, Any], settings: dict[str, str], identity: str) -> list[bool]:
    status = service.get("status", {})
    ready_revision = status.get("latestReadyRevisionName", "")
    ready = (
        any(c.get("type") == "Ready" and c.get("status") == "True" for c in status.get("conditions", []))
        and re.fullmatch(r"[a-z][a-z0-9-]*", ready_revision) is not None
    )
    results = [_result("Ready revision", ready, ready_revision)]
    traffic = status.get("traffic", [])
    # why: Describe returns the latest created revision's template. It must be the one serving.
    results.append(_result("Traffic to latest ready revision", ready and (
        ready_revision == status.get("latestCreatedRevisionName")
        and len(traffic) == 1  # why: A second target could still expose an older revision.
        and traffic[0].get("revisionName") == ready_revision
        and traffic[0].get("latestRevision") is True
        and traffic[0].get("percent") == 100  # why: All traffic must reach the checked settings.
    )))

    template = service.get("spec", {}).get("template", {})
    spec = template.get("spec", {})
    annotations = template.get("metadata", {}).get("annotations", {})
    service_annotations = service.get("metadata", {}).get("annotations", {})
    containers = spec.get("containers", [])
    one_container = len(containers) == 1  # why: The live image is the only container allowed.
    container = containers[0] if one_container else {}
    env = container.get("env", [])
    entries = {entry["name"]: entry for entry in env}
    # why: Comparing the entire list also catches extra settings and duplicate names.
    plain = {name: entry.get("value") for name, entry in entries.items() if "valueFrom" not in entry}
    results.append(_result("Plain settings match service-env.yaml", one_container and plain == settings
                           and len(entries) == len(env)))
    results.append(_result("Reservation limits use defaults", not (entries.keys() & RESERVATION_LIMITS)))
    for name, secret in SECRET_NAMES.items():
        entry = entries.get(name, {})
        reference = entry.get("valueFrom", {}).get("secretKeyRef", {})
        version = reference.get("key", "")
        matches = (
            reference.get("name") == secret and "value" not in entry
            and re.fullmatch(r"latest|[1-9][0-9]*", version) is not None
            and not annotations.get("run.googleapis.com/secrets")
        )
        results.append(_result(f"Secret {name}", matches, f"{secret}, version {version}"))
    results.append(_result("Environment names", entries.keys() == settings.keys() | SECRET_NAMES.keys()))
    results.append(_result("Minimum instances", (
        annotations.get("autoscaling.knative.dev/minScale", "0") == "0"
        and service_annotations.get("run.googleapis.com/minScale", "0") == "0"
        and service_annotations.get("run.googleapis.com/scalingMode", "automatic") == "automatic"
    ), "0"))
    results.append(_result("Maximum instances", annotations.get("autoscaling.knative.dev/maxScale") == "1", "1"))
    results.append(_result("Cloud SQL connection", (
        not annotations.get("run.googleapis.com/cloudsql-instances")
        and not spec.get("volumes") and "DATABASE_URL" not in entries
    ), "none"))
    results.append(_result("Service identity", spec.get("serviceAccountName") == identity, identity))
    probe = container.get("startupProbe") or {}
    http_get = probe.get("httpGet") or {}
    ports = container.get("ports", [])
    # why: Cloud Run uses the container's own port when the HTTP probe omits it.
    port = http_get.get("port", ports[0].get("containerPort") if len(ports) == 1 else None)
    # why: Ready must mean /health confirmed that the index works. Recheck the Dockerfile's port before changing this.
    results.append(_result("Startup probe", (
        http_get.get("path") == "/health" and port == 8080
        and "tcpSocket" not in probe and "grpc" not in probe
        # why: Startup loads the search model, so /health then answers in milliseconds, and a
        # probe each second passes within a second of startup. Before changing either value,
        # replay the probe as dev/reviews/2026-12-20-f5-cold-start.md does.
        and probe.get("periodSeconds") == 1
        and probe.get("timeoutSeconds") == 1
        # why: 240 attempts a second apart give a new copy 240 seconds to start, as before F5.
        # Measure the slowest cold start before lowering it.
        and probe.get("failureThreshold") == 240
    ), "GET /health on port 8080, periodSeconds=1, timeoutSeconds=1, failureThreshold=240"))
    return results


def _post_status(client: httpx.Client, url: str, token: str = "") -> int:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    # why: A blank question calls no model even if an authentication check is broken.
    return client.post(url + "/query/stream", headers=headers, json={"question": " "}).status_code


def _check_http(service: dict[str, Any], token: str) -> list[bool]:
    url = service.get("status", {}).get("url", "")
    # why: Send the identity token only to an HTTPS Cloud Run address, without proxies or redirects.
    if not re.fullmatch(r"https://[a-z0-9-]+(?:\.[a-z0-9-]+)*\.run\.app", url):
        raise CheckUnavailable("Service address: missing or invalid Cloud Run HTTPS address.")
    with httpx.Client(timeout=COMMAND_TIMEOUT, trust_env=False, follow_redirects=False) as client:
        anonymous = _post_status(client, url)
        authenticated = _post_status(client, url, token)
    # why: These statuses distinguish Cloud Run's identity check from DeployDesk's API key check.
    expected = (("Calls with no identity token", anonymous, 403),
                ("Calls with identity token and no API key", authenticated, 401))
    results = []
    for label, status, wanted in expected:
        print(f"{label}: status {status}{'.' if status == wanted else f' (expected {wanted}).'}")
        results.append(status == wanted)
    return results


def main() -> int:
    """Read the service, IAM policy and caller token, then make two unpaid HTTP calls.

    Return 0 when all checks pass, 1 for a failed check, or 2 if the check cannot run.
    The Make target supplies the names. No raw command replies or HTTP errors are printed.
    """
    try:
        settings = read_settings()
        project, region, name, live_identity, gateway_identity = (
            os.environ[key] for key in ("PROJECT", "REGION", "SERVICE", "LIVE_SERVICE_ACCOUNT", "GATEWAY_SERVICE_ACCOUNT")
        )
        # why: A service name is positional in gcloud. Reject one that could be read as a flag.
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
            raise CheckUnavailable("SERVICE: use a Cloud Run service name.")
        flags = (f"--project={project}", f"--region={region}", "--format=json")
        service = _object(_gcloud("run", "services", "describe", name, *flags))
        policy = _object(_gcloud("run", "services", "get-iam-policy", name, *flags))
        results = _check_revision(service, settings, live_identity)
        results.append(_result("Service access policy", policy.get("bindings") == [
            {"role": "roles/run.invoker", "members": [f"serviceAccount:{gateway_identity}"]},
        ]))
        token = _gcloud("auth", "print-identity-token", f"--project={project}").strip()
        if not token or any(char.isspace() for char in token):
            raise CheckUnavailable("Identity token: unavailable. Check gcloud login.")
        results.extend(_check_http(service, token))
    except CheckUnavailable as exc:
        print(str(exc))
        return UNAVAILABLE
    except (KeyError, ValueError, TypeError, AttributeError, httpx.HTTPError):
        print("Service check: unavailable. Check the service description and network connection.")
        return UNAVAILABLE
    return 0 if all(results) else FAILED
