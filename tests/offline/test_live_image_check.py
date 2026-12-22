"""Test the image command's Docker calls and the probes that run inside its container."""

from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

import httpx
import pytest
from src.live_image_check import main

from deploydesk.offline import live_image_check as check


@pytest.fixture
def docker(monkeypatch):
    """Record each Docker command and choose where it fails."""
    prepared = SimpleNamespace(commands=[], failed=None)

    def run(command, **kwargs):
        assert command[0] == "docker"
        prepared.commands.append(command)
        task = command[1]
        if task == prepared.failed:
            if kwargs["check"]:
                raise subprocess.CalledProcessError(1, command)
            return subprocess.CompletedProcess(command, 1)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(check.subprocess, "run", run)
    return prepared


def test_image_check_builds_and_runs_with_the_shared_settings_and_removes_container(docker):
    """Use amd64, pass every setting, and disconnect the running container from the network."""
    assert main([]) == 0
    build, run, probe, remove = docker.commands
    assert build == ["docker", "build", "--platform", "linux/amd64", "--tag", check.IMAGE, "."]
    name = run[run.index("--name") + 1]
    assert run[:8] == ["docker", "run", "--detach", "--platform", "linux/amd64", "--network", "none", "--name"]
    assert {run[index + 1] for index, value in enumerate(run) if value == "--env"} == {
        f"{key}={value}" for key, value in (check.read_settings() | check.PLACEHOLDER_SECRETS).items()
    }
    assert run[-1] == check.IMAGE
    assert probe == ["docker", "exec", name, "python", "-m", "deploydesk.offline.live_image_check", "--probe"]
    assert remove == ["docker", "rm", "--force", name]


@pytest.mark.parametrize(("failure", "commands"), [
    ("build", ["build"]), ("run", ["build", "run", "rm"]),
    ("exec", ["build", "run", "exec", "rm"]), ("rm", ["build", "run", "exec", "rm"]),
])
def test_image_check_fails_and_removes_container_even_when_a_command_fails(docker, failure, commands):
    """A build, start, probe or removal failure cannot report success."""
    docker.failed = failure
    assert main([]) == 1
    assert [command[1] for command in docker.commands] == commands


def test_image_check_unavailable_or_invalid_settings(docker, monkeypatch):
    """A missing executable or settings file cannot start a checked container."""
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(check.subprocess, "run", missing)
    assert main([]) == 1
    monkeypatch.setattr(check, "read_settings", lambda: (_ for _ in ()).throw(check.CheckUnavailable("Invalid settings.")))
    assert main([]) == 1


@pytest.fixture
def probes(monkeypatch):
    """Run the actual probe code against prepared HTTP replies without opening a socket."""
    monkeypatch.setenv("API_KEY", "local-check")
    monkeypatch.setenv("QUESTION_MAX_CHARS", "500")
    monkeypatch.setattr(check, "STARTUP_SECONDS", 0)
    replies = [httpx.Response(200, json={"ready": True}), httpx.Response(401),
               httpx.Response(422, json={"detail": {"reason": "question_too_long"}}),
               httpx.Response(404, json={"detail": {"reason": "ticket_requests_not_kept"}})]
    prepared = SimpleNamespace(replies=replies, requests=[])

    def respond(request):
        reply = prepared.replies[len(prepared.requests)]
        prepared.requests.append(request)
        if isinstance(reply, Exception):
            raise reply
        return reply

    client = httpx.Client

    def make_client(**kwargs):
        assert kwargs["trust_env"] is False
        return client(transport=httpx.MockTransport(respond), **kwargs)

    monkeypatch.setattr(check.httpx, "Client", make_client)
    return prepared


def test_image_probes_assert_the_http_contract(probes, capsys):
    """Each request uses the expected method, key and body, and checks its response."""
    assert main(["--probe"]) == 0
    health, no_key, overlong, approve = probes.requests
    assert health.method == "GET" and health.url.path == "/health"
    assert no_key.method == overlong.method == approve.method == "POST"
    assert no_key.url.path == overlong.url.path == "/query/stream"
    assert "X-API-Key" not in no_key.headers
    assert overlong.headers["X-API-Key"] == approve.headers["X-API-Key"] == "local-check"
    assert len(json.loads(overlong.content)["question"]) == 501
    assert approve.url.path.endswith("/approve")
    assert capsys.readouterr().out.splitlines() == [
        "Health: status 200, ready true.", "Calls without API key: status 401.",
        "Question over the length limit: status 422, question_too_long.",
        "Ticket request approval: status 404, ticket_requests_not_kept.",
    ]


@pytest.mark.parametrize(("index", "reply", "label"), [
    (0, httpx.Response(503), "Health"), (0, httpx.Response(200, json={"ready": False}), "Health"),
    (0, httpx.Response(200, text="broken"), "Health"), (0, httpx.ConnectError("offline"), "Health"),
    (1, httpx.Response(200), "Calls without API key"),
    (1, httpx.ConnectError("offline"), "Calls without API key"),
    (2, httpx.Response(401), "Question over the length limit"),
    (2, httpx.Response(422, json={"detail": {"reason": "other"}}), "Question over the length limit"),
    (3, httpx.Response(200), "Ticket request approval"),
    (3, httpx.Response(404, json={"detail": {"reason": "other"}}), "Ticket request approval"),
    (3, httpx.Response(404, text="broken"), "Ticket request approval"),
])
def test_image_probe_wrong_status_readiness_reason_or_connection_fails(probes, index, reply, label, capsys):
    """A refused call needs the specified status and reason, and health must explicitly say ready."""
    probes.replies[index] = reply
    assert main(["--probe"]) == 1
    assert f"{label}: FAILED." in capsys.readouterr().out


def test_image_health_retries_until_ready(probes, monkeypatch):
    """A cold start can refuse the first connection and still pass after it starts."""
    monkeypatch.setattr(check, "STARTUP_SECONDS", 240)
    monkeypatch.setattr(check.time, "sleep", lambda seconds: None)
    probes.replies.insert(0, httpx.ConnectError("starting"))
    assert main(["--probe"]) == 0
    assert [request.url.path for request in probes.requests[:2]] == ["/health", "/health"]


def test_image_check_refuses_extra_arguments(docker, capsys):
    """Extra arguments stop before the command builds or runs a container."""
    assert main(["unexpected"]) == 1
    assert "Use make live-image-check." in capsys.readouterr().out
    assert docker.commands == []
