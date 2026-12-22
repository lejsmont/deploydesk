"""Check the live service command using Cloud Run replies prepared in the tests."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from src.live_service_check import main

from deploydesk.offline import live_service_check as check

PROJECT = "deploydesk"
REGION = "europe-central2"
SERVICE = "deploydesk-live"
LIVE_IDENTITY = "deploydesk-live@deploydesk.iam.gserviceaccount.com"
GATEWAY_IDENTITY = "deploydesk-gateway@deploydesk.iam.gserviceaccount.com"
REVISION = "deploydesk-live-00001-abc"
TOKEN = "fixture-identity-token-never-print"
URL = "https://deploydesk-live-fixture.run.app"
FLAGS = (f"--project={PROJECT}", f"--region={REGION}", "--format=json")
COMMANDS = [
    ["gcloud", "run", "services", "describe", SERVICE, *FLAGS],
    ["gcloud", "run", "services", "get-iam-policy", SERVICE, *FLAGS],
    ["gcloud", "auth", "print-identity-token", f"--project={PROJECT}"],
]


def test_live_settings_match_the_agreed_values_and_contain_no_secrets():
    """The two checks and the deploy read the same strings, with no secret setting names."""
    settings = check.read_settings()
    assert settings == {
        "VECTOR_STORE": "chroma", "EMBEDDINGS": "local", "RETRIEVE_K": "8",
        "TICKET_REQUEST_STORE": "none", "LOG_ANSWER_TEXT": "true",
        "RATE_LIMIT_REQUESTS": "30", "RATE_LIMIT_WINDOW_SECONDS": "60",
        "DEPLOYDESK_LLM_MODEL": "claude-sonnet-5-5", "LLM_PROVIDER": "anthropic",
        "REVIEWER_MODEL": "claude-opus-5-5", "REVIEWER_PROVIDER": "anthropic",
        "LLM_TIMEOUT_SECONDS": "30", "LLM_CONNECT_TIMEOUT_SECONDS": "5", "LLM_MAX_RETRIES": "1",
        "REQUEST_DEADLINE_SECONDS": "120", "QUESTION_MAX_CHARS": "500",
    }
    assert not settings.keys() & {"API_KEY", "LLM_API_KEY", "REVIEWER_API_KEY", "DATABASE_URL"}
    assert not settings.keys() & check.RESERVATION_LIMITS
    recording = json.loads(Path("site/data/recordings/oos_soc2.json").read_text())["header"]
    assert settings["DEPLOYDESK_LLM_MODEL"] == recording["answer_model"]["name"]
    assert settings["REVIEWER_MODEL"] == recording["review_model"]


@pytest.fixture
def cloud(monkeypatch):
    """Prepare one ready revision, three secret references, one binding and two HTTP refusals."""
    for key, value in {
        "PROJECT": PROJECT, "REGION": REGION, "SERVICE": SERVICE,
        "LIVE_SERVICE_ACCOUNT": LIVE_IDENTITY, "GATEWAY_SERVICE_ACCOUNT": GATEWAY_IDENTITY,
    }.items():
        monkeypatch.setenv(key, value)
    env = [{"name": key, "value": value} for key, value in check.read_settings().items()]
    env.extend({"name": key, "valueFrom": {"secretKeyRef": {"name": secret, "key": "latest"}}}
               for key, secret in check.SECRET_NAMES.items())
    annotations = {"autoscaling.knative.dev/maxScale": "1"}
    container = {
        "env": env, "ports": [{"containerPort": 8080}],
        "startupProbe": {
            "httpGet": {"path": "/health", "port": 8080}, "initialDelaySeconds": 0,
            "timeoutSeconds": 1, "periodSeconds": 1, "failureThreshold": 240,
        },
    }
    spec = {"serviceAccountName": LIVE_IDENTITY, "containers": [container]}
    status = {
        "conditions": [{"type": "Ready", "status": "True"}], "latestReadyRevisionName": REVISION,
        "latestCreatedRevisionName": REVISION, "url": URL,
        "traffic": [{"revisionName": REVISION, "latestRevision": True, "percent": 100}],
    }
    service = {"status": status, "spec": {"template": {"metadata": {"annotations": annotations}, "spec": spec}}}
    policy = {"bindings": [{"role": "roles/run.invoker", "members": [f"serviceAccount:{GATEWAY_IDENTITY}"]}]}
    prepared = SimpleNamespace(service=service, policy=policy, env=env, spec=spec, container=container, annotations=annotations,
                               status=status, commands=[], requests=[], statuses=[403, 401], token=TOKEN,
                               command_error=None, http_error=False)

    def run(command, **kwargs):
        assert command == COMMANDS[len(prepared.commands)]
        assert kwargs["capture_output"] and kwargs["check"]
        assert kwargs["env"]["CLOUDSDK_CORE_LOG_HTTP"] == "false"
        prepared.commands.append(command)
        if prepared.command_error is not None and len(prepared.commands) == prepared.command_error[0]:
            raise prepared.command_error[1]
        outputs = [json.dumps(prepared.service), json.dumps(prepared.policy), prepared.token + "\n"]
        return subprocess.CompletedProcess(command, 0, outputs[len(prepared.commands) - 1], "")

    def respond(request):
        prepared.requests.append(request)
        assert request.url == URL + "/query/stream"
        assert request.method == "POST"
        assert json.loads(request.content) == {"question": " "}
        assert "X-API-Key" not in request.headers
        if len(prepared.requests) == 1:
            assert "Authorization" not in request.headers
        else:
            assert request.headers["Authorization"] == f"Bearer {TOKEN}"
        if prepared.http_error:
            raise httpx.ConnectError(TOKEN)
        return httpx.Response(prepared.statuses[len(prepared.requests) - 1], text=TOKEN)

    client = httpx.Client

    def make_client(**kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        return client(transport=httpx.MockTransport(respond), **kwargs)

    monkeypatch.setattr(check.subprocess, "run", run)
    monkeypatch.setattr(check.httpx, "Client", make_client)
    return prepared


def test_live_service_check_passes_with_only_the_allowed_reads(cloud, capsys):
    """No extra gcloud command, API key, redirect, or HTTP call is needed."""
    assert main() == 0
    assert cloud.commands == COMMANDS
    assert len(cloud.requests) == 2
    output = capsys.readouterr()
    assert f"Ready revision: {REVISION}." in output.out
    for name, secret in check.SECRET_NAMES.items():
        assert f"Secret {name}: {secret}, version latest." in output.out
    assert f"Service identity: {LIVE_IDENTITY}.\nStartup probe: GET /health on port 8080, periodSeconds=1, timeoutSeconds=1, failureThreshold=240." in output.out
    assert "Calls with no identity token: status 403." in output.out
    assert "Calls with identity token and no API key: status 401." in output.out
    assert TOKEN not in output.out + output.err


@pytest.mark.parametrize(("alter", "label"), [
    (lambda c: c.status["conditions"][0].update(status="False"), "Ready revision"),
    (lambda c: c.status.pop("latestReadyRevisionName"), "Ready revision"),
    (lambda c: c.status.update(latestCreatedRevisionName="deploydesk-live-new"), "Traffic to latest ready revision"),
    (lambda c: c.status["traffic"][0].update(latestRevision=False), "Traffic to latest ready revision"),
    (lambda c: c.status["traffic"][0].update(revisionName="deploydesk-live-old"), "Traffic to latest ready revision"),
    (lambda c: c.status["traffic"][0].update(percent=50), "Traffic to latest ready revision"),
    (lambda c: c.status["traffic"].append({"percent": 0}), "Traffic to latest ready revision"),
    (lambda c: c.env.pop(0), "Plain settings match service-env.yaml"),
    (lambda c: c.env[0].update(value="pgvector"), "Plain settings match service-env.yaml"),
    (lambda c: c.env.append(c.env[0]), "Plain settings match service-env.yaml"),
    (lambda c: c.env.append({"name": "OTHER", "value": TOKEN}), "Plain settings match service-env.yaml"),
    (lambda c: c.spec["containers"].append({}), "Plain settings match service-env.yaml"),
    *[(lambda c, name=name: c.env.append({"name": name, "value": "1"}), "Reservation limits use defaults")
      for name in sorted(check.RESERVATION_LIMITS)],
    (lambda c: c.env[-1]["valueFrom"]["secretKeyRef"].update(name="wrong-secret"), "Secret REVIEWER_API_KEY"),
    (lambda c: c.env[-1]["valueFrom"]["secretKeyRef"].update(key=TOKEN), "Secret REVIEWER_API_KEY"),
    (lambda c: c.env[-1].update(value=TOKEN), "Secret REVIEWER_API_KEY"),
    (lambda c: c.env.pop(), "Secret REVIEWER_API_KEY"),
    (lambda c: c.annotations.update({"run.googleapis.com/secrets": "remote"}), "Secret REVIEWER_API_KEY"),
    (lambda c: c.env.append({"name": "OTHER", "valueFrom": {"secretKeyRef": {"name": "extra", "key": "1"}}}),
     "Environment names"),
    (lambda c: c.annotations.update({"autoscaling.knative.dev/minScale": "1"}), "Minimum instances"),
    (lambda c: c.service.update(metadata={"annotations": {"run.googleapis.com/minScale": "1"}}), "Minimum instances"),
    (lambda c: c.service.update(metadata={"annotations": {"run.googleapis.com/scalingMode": "manual"}}), "Minimum instances"),
    (lambda c: c.annotations.update({"autoscaling.knative.dev/maxScale": "2"}), "Maximum instances"),
    (lambda c: c.annotations.pop("autoscaling.knative.dev/maxScale"), "Maximum instances"),
    (lambda c: c.annotations.update({"run.googleapis.com/cloudsql-instances": "deploydesk-pg"}), "Cloud SQL connection"),
    (lambda c: c.spec.update(volumes=[{"cloudSqlInstance": {}}]), "Cloud SQL connection"),
    (lambda c: c.env.append({"name": "DATABASE_URL", "value": TOKEN}), "Cloud SQL connection"),
    (lambda c: c.spec.update(serviceAccountName="wrong@example.invalid"), "Service identity"),
    (lambda c: c.container.pop("startupProbe"), "Startup probe"),
    (lambda c: c.container.update(startupProbe={"tcpSocket": {"port": 8080}}), "Startup probe"),
    (lambda c: c.container.update(startupProbe={"grpc": {"port": 8080}}), "Startup probe"),
    (lambda c: c.container["startupProbe"].update(tcpSocket={"port": 8080}), "Startup probe"),
    (lambda c: c.container["startupProbe"].update(grpc={"port": 8080}), "Startup probe"),
    (lambda c: c.container["startupProbe"]["httpGet"].update(path="/"), "Startup probe"),
    (lambda c: c.container["startupProbe"]["httpGet"].update(port=8081), "Startup probe"),
    (lambda c: c.container["startupProbe"].update(periodSeconds=15), "Startup probe"),
    (lambda c: c.container["startupProbe"].update(timeoutSeconds=10), "Startup probe"),
    (lambda c: c.container["startupProbe"].update(failureThreshold=16), "Startup probe"),
    *[(lambda c, name=name: c.container["startupProbe"].pop(name), "Startup probe")
      for name in ("periodSeconds", "timeoutSeconds", "failureThreshold")],
    (lambda c: c.container.update(startupProbe={"httpGet": {"path": "/health"}}, ports=[{"containerPort": 8081}]),
     "Startup probe"),
    (lambda c: c.container.update(startupProbe={"httpGet": {"path": "/health"}}, ports=[]), "Startup probe"),
    (lambda c: c.policy["bindings"][0]["members"].append("allUsers"), "Service access policy"),
    (lambda c: c.policy["bindings"][0]["members"].append("allAuthenticatedUsers"), "Service access policy"),
    (lambda c: c.policy["bindings"][0].update(condition={"expression": "false"}), "Service access policy"),
    (lambda c: c.policy["bindings"].append({"role": "roles/run.viewer", "members": ["user:other"]}), "Service access policy"),
    (lambda c: c.policy.update(bindings=[]), "Service access policy"),
])
def test_live_service_check_fails_when_a_setting_or_policy_differs(cloud, alter, label, capsys):
    """Detect each change even when both HTTP responses still match."""
    alter(cloud)
    assert main() == 1
    output = capsys.readouterr()
    assert f"{label}: FAILED." in output.out
    assert TOKEN not in output.out + output.err


def test_live_service_check_accepts_startup_probe_using_container_port(cloud, capsys):
    """Cloud Run can omit the HTTP probe port when it uses the container's port."""
    cloud.container["startupProbe"]["httpGet"].pop("port")
    assert main() == 0
    assert "Startup probe: GET /health on port 8080, periodSeconds=1, timeoutSeconds=1, failureThreshold=240." in capsys.readouterr().out


@pytest.mark.parametrize(("statuses", "line"), [
    ([401, 401], "Calls with no identity token: status 401 (expected 403)."),
    ([403, 403], "Calls with identity token and no API key: status 403 (expected 401)."),
])
def test_live_service_check_fails_when_http_status_differs(cloud, statuses, line, capsys):
    """Check what the service actually refuses, as well as what IAM says."""
    cloud.statuses = statuses
    assert main() == 1
    assert line in capsys.readouterr().out


@pytest.mark.parametrize("error", [FileNotFoundError(TOKEN), subprocess.CalledProcessError(1, [TOKEN], output=TOKEN),
                                   subprocess.TimeoutExpired([TOKEN], 1, output=TOKEN)])
@pytest.mark.parametrize("step", [1, 2, 3])
def test_live_service_check_cannot_run_when_gcloud_fails(cloud, step, error, capsys):
    """A missing CLI, missing login, or unavailable service returns 2, with no raw error text."""
    cloud.command_error = (step, error)
    assert main() == 2
    assert not cloud.requests
    output = capsys.readouterr()
    assert TOKEN not in output.out + output.err
    assert "Google Cloud read: unavailable" in output.out


@pytest.mark.parametrize("value", ["", "two words"])
def test_live_service_check_cannot_run_without_a_token(cloud, value, capsys):
    """Never send a blank or malformed identity token."""
    cloud.token = value
    assert main() == 2
    assert not cloud.requests
    assert "Identity token: unavailable" in capsys.readouterr().out


@pytest.mark.parametrize("url", ["http://example.run.app", "https://example.run.app.evil.invalid", "https://user@example.run.app", ""])
def test_live_service_check_refuses_an_untrusted_address(cloud, url, capsys):
    """A service description cannot redirect the token to another host."""
    cloud.status["url"] = url
    assert main() == 2
    assert not cloud.requests
    assert "Service address: missing or invalid" in capsys.readouterr().out


def test_live_service_check_handles_bad_json_and_http_errors(cloud, capsys):
    """Malformed descriptions and HTTP connection errors cannot print private details."""
    original = cloud.service
    cloud.service = TOKEN
    assert main() == 2
    cloud.service = original
    cloud.commands.clear()
    cloud.http_error = True
    assert main() == 2
    output = capsys.readouterr()
    assert TOKEN not in output.out + output.err


@pytest.mark.parametrize("content", [None, "[", "[]", "QUESTION_MAX_CHARS: 500", 'QUESTION_MAX_CHARS: "0"',
                                     'QUESTION_MAX_CHARS: "500"\nAPI_KEY: "example"'])
def test_live_service_check_cannot_run_with_an_invalid_settings_file(cloud, tmp_path, monkeypatch, content, capsys):
    """Refuse to check a service using missing or inappropriate plain settings."""
    file = tmp_path / "settings.yaml"
    if content is not None:
        file.write_text(content)
    monkeypatch.setattr(check, "SETTINGS_FILE", file)
    assert main() == 2
    assert not cloud.commands
    assert "Settings file: unreadable or invalid" in capsys.readouterr().out


def test_service_make_target_exports_names_and_literal_overrides(tmp_path):
    """Make passes its names to the command without evaluating shell expressions."""
    stub = tmp_path / "show_env.py"
    marker = tmp_path / "unexpected"
    names = ["PROJECT", "REGION", "SERVICE", "LIVE_SERVICE_ACCOUNT", "GATEWAY_SERVICE_ACCOUNT"]
    stub.write_text(f"import json, os\nprint(json.dumps([os.environ[k] for k in {names!r}]))\n")
    env = {key: value for key, value in os.environ.items() if key not in names}
    args = ["make", "--no-print-directory", "live-service-check", f"PYTHON={sys.executable} {stub}"]
    defaults = subprocess.run(args, env=env, check=True, capture_output=True, text=True)
    assert json.loads(defaults.stdout) == [PROJECT, REGION, SERVICE, LIVE_IDENTITY, GATEWAY_IDENTITY]
    literal = f"$(shell touch {marker})"
    overrides = subprocess.run(args + [f"{name}={literal}" for name in names], env=env,
                               check=True, capture_output=True, text=True)
    assert json.loads(overrides.stdout) == [literal] * len(names)
    assert not marker.exists()


@pytest.mark.parametrize("service", ["--impersonate-service-account=x", "Deploydesk"])
def test_flag_shaped_service_is_refused_before_gcloud(cloud, monkeypatch, capsys, service):
    """Refuse a service name that could be a flag or is not a Cloud Run name."""
    from unittest.mock import Mock

    monkeypatch.setenv("SERVICE", service)
    run = Mock(side_effect=AssertionError("Unexpected gcloud call"))
    monkeypatch.setattr(check.subprocess, "run", run)
    assert main() == 2
    assert "SERVICE: use a Cloud Run service name." in capsys.readouterr().out
    run.assert_not_called()
    assert cloud.commands == []
