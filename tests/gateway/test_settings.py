"""Require every gateway setting at startup and verify the configured ceiling and deadline."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

from deploydesk.config import DEFAULT_REQUEST_DEADLINE_SECONDS
from deploydesk_gateway.app import create_app
from deploydesk_gateway.cost import reservation_cost
from deploydesk_gateway.settings import Settings, dollars
from tests.gateway.support import MONTH, Chunks, Upstream, live

ROOT = Path(__file__).resolve().parents[2]
_INVALID = {
    "GATEWAY_MONTHLY_CEILING_USD": "NaN",
    "GATEWAY_RUNS_PER_CODE": "0",
    "GATEWAY_RUN_WINDOW_SECONDS": "Infinity",
    "GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS": "-1",
    "GATEWAY_FAILED_ATTEMPT_WINDOW_SECONDS": "0",
    "GATEWAY_BLOCK_SECONDS": "-1",
    "GATEWAY_WARNING_FAILED_ATTEMPTS": "1.5",
    "GATEWAY_WARNING_WINDOW_SECONDS": "NaN",
    "GATEWAY_RESERVED_INPUT_TOKENS_PER_CALL": "many",
    "QUESTION_MAX_CHARS": "0",
    "GATEWAY_REFRESH_SECONDS": "-1",
    "GATEWAY_TIMEOUT_SECONDS": "0",
    "GATEWAY_ANSWER_MODEL_INPUT_PRICE_USD": "Infinity",
    "GATEWAY_ANSWER_MODEL_OUTPUT_PRICE_USD": "bad-price",
    "GATEWAY_ANSWER_REVIEW_MODEL_INPUT_PRICE_USD": "0",
    "GATEWAY_ANSWER_REVIEW_MODEL_OUTPUT_PRICE_USD": "-0.01",
    "GATEWAY_PRICES_DATE": "2026-02-31",
    "GATEWAY_ALLOWED_ORIGIN": "https://deploydesk.dev/path",
    "GATEWAY_STORE": "other-database",
    "GATEWAY_IDENTITY_TOKEN": "true",
    "GATEWAY_WORKER_SECRET": "short",
    "GATEWAY_ADDRESS_HASH_SECRET": "too short",
    "GATEWAY_LIVE_SERVICE_URL": "ftp://upstream.test",
    "GATEWAY_LIVE_SERVICE_API_KEY": "invalid\nheader",
}


@pytest.mark.parametrize("name", _INVALID)
@pytest.mark.parametrize("problem", ["missing", "blank", "invalid"])
def test_each_bad_setting_stops_gateway_startup(gateway_env, monkeypatch, name, problem):
    """The app refuses each bad setting by name before it creates a store or an HTTP client."""

    async def run():
        assert gateway_env.keys() == _INVALID.keys()
        for key, value in gateway_env.items():
            monkeypatch.setenv(key, value)
        if problem == "missing":
            monkeypatch.delenv(name)
        else:
            monkeypatch.setenv(name, "  " if problem == "blank" else _INVALID[name])
        app = create_app()
        with pytest.raises(ValueError, match=rf"{name}$") as raised:
            async with app.router.lifespan_context(app):
                pytest.fail("A gateway with bad settings must not serve requests")
        assert str(raised.value) == f"Missing or invalid gateway setting {name}"

    asyncio.run(run())


@pytest.mark.parametrize(("name", "value"), [
    ("GATEWAY_MONTHLY_CEILING_USD", "0.0000001"),
    ("GATEWAY_MONTHLY_CEILING_USD", "1e80"),
    ("GATEWAY_BLOCK_SECONDS", "1e100"),
    ("GATEWAY_BLOCK_SECONDS", "0.0000001"),
    ("GATEWAY_PRICES_DATE", "20261212"),
    ("GATEWAY_ALLOWED_ORIGIN", "http://deploydesk.dev"),
    ("GATEWAY_ALLOWED_ORIGIN", "https://deploydesk.dev/"),
    ("GATEWAY_ALLOWED_ORIGIN", "https://deploydesk.dev?"),
    ("GATEWAY_ALLOWED_ORIGIN", "https://deploydesk.dev#"),
    ("GATEWAY_ALLOWED_ORIGIN", "https://deploydesk.dev:0"),
    ("GATEWAY_ALLOWED_ORIGIN", "https://deploydesk.dev:65536"),
    ("GATEWAY_ALLOWED_ORIGIN", "https://deploydesk.dev:"),
    ("GATEWAY_ALLOWED_ORIGIN", "https://deploy desk.dev"),
    ("GATEWAY_ALLOWED_ORIGIN", "https://name:secret@deploydesk.dev"),
    ("GATEWAY_ALLOWED_ORIGIN", "https://deploydesk.dev\\other"),
    ("GATEWAY_LIVE_SERVICE_URL", "http://-"),
])
def test_invalid_precisions_dates_or_urls_do_not_enter_settings(gateway_env, name, value):
    """Reject values that cannot be represented, or addresses that contain other request parts."""

    with pytest.raises(ValueError, match=rf"{name}$"):
        Settings.from_env(gateway_env | {name: value})


@pytest.mark.parametrize("origin", ["http://127.0.0.1:8080", "http://localhost", "https://[2001:db8::1]:8080"])
def test_supported_origins_are_kept_verbatim(gateway_env, origin):
    """Keep the origin the caller must send, including any explicit port."""

    assert Settings.from_env(gateway_env | {"GATEWAY_ALLOWED_ORIGIN": origin}).allowed_origin == origin


def test_equal_secrets_do_not_enter_settings(gateway_env):
    """Refuse the same key for the Worker and visitor address hashes."""

    secret = gateway_env["GATEWAY_WORKER_SECRET"]
    with pytest.raises(ValueError, match="GATEWAY_ADDRESS_HASH_SECRET") as raised:
        Settings.from_env(gateway_env | {"GATEWAY_ADDRESS_HASH_SECRET": secret})
    assert secret not in str(raised.value)


def test_uvicorn_exits_nonzero_for_missing_gateway_setting(gateway_env):
    """Check the container's ASGI entry point from a new interpreter without opening a socket."""

    env = {"PATH": os.defpath, "PYTHONPATH": str(ROOT / "src"), **gateway_env}
    del env["GATEWAY_WORKER_SECRET"]
    completed = subprocess.run(
        [sys.executable, "-m", "uvicorn", "deploydesk_gateway.app:app", "--port", "0", "--no-access-log"],
        env=env, capture_output=True, text=True, timeout=15, check=False,
    )
    assert completed.returncode != 0
    assert "Missing or invalid gateway setting GATEWAY_WORKER_SECRET" in completed.stderr
    assert "Application startup failed" in completed.stderr
    assert "Uvicorn running on" not in completed.stderr


def test_gateway_deadline_is_longer_than_both_deploydesk_deadlines(gateway_env):
    """The sample gateway timeout leaves time for DeployDesk to send its own final event."""

    values = dict(line.split("=", 1) for line in (ROOT / ".env.example").read_text().splitlines()
                  if line.startswith("REQUEST_DEADLINE_SECONDS="))
    assert Settings.from_env(gateway_env).timeout_seconds > max(
        float(values["REQUEST_DEADLINE_SECONDS"]), DEFAULT_REQUEST_DEADLINE_SECONDS,
    )


@pytest.mark.parametrize("ceiling", [None, "0.40"])
def test_monthly_ceiling_controls_spending_to_the_millionth(gateway_env, ceiling):
    """Admit a run that exactly fills the chosen ceiling and decline the next one before calling upstream."""

    async def run():
        env = gateway_env if ceiling is None else gateway_env | {"GATEWAY_MONTHLY_CEILING_USD": ceiling}
        async def unknown(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, stream=Chunks(b'{"event":"run_failed"}\n'))

        async with live(env, upstream=Upstream(unknown), allowance="100.00") as rig:
            amount = reservation_cost(rig.settings, False)
            expected = 8.00 if ceiling is None else float(ceiling)
            assert dollars(rig.settings.monthly_ceiling) == expected
            await rig.store.reserve(rig.code_id, MONTH, rig.settings.monthly_ceiling - amount, rig.settings.monthly_ceiling)
            assert (await rig.request()).status_code == 200
            reply = await rig.request()
            assert (reply.status_code, reply.json()) == (503, {"reason": "monthly_limit_reached"})
            assert len(rig.upstream.requests) == 1
            assert dollars(await rig.store.read_month(MONTH)) == expected

    asyncio.run(run())


def test_gateway_settings_are_read_only_once_per_start(gateway_env, monkeypatch):
    """Changing the environment of a running app cannot change its allowed origin or worker secret."""

    async def run():
        for key, value in gateway_env.items():
            monkeypatch.setenv(key, value)
        monkeypatch.setenv("GATEWAY_STORE", "memory")
        app = create_app()
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://gateway.test",
        ) as client:
            monkeypatch.setenv("GATEWAY_ALLOWED_ORIGIN", "https://changed.test")
            monkeypatch.setenv("GATEWAY_WORKER_SECRET", "different-test-secret" * 2)
            old = {"Origin": gateway_env["GATEWAY_ALLOWED_ORIGIN"], "X-Gateway-Secret": gateway_env["GATEWAY_WORKER_SECRET"]}
            assert (await client.get("/live/status", headers=old)).json() == {"live": False}
            new = old | {"Origin": "https://changed.test"}
            assert (await client.get("/live/status", headers=new)).json() == {"reason": "origin_not_allowed"}
            new = old | {"X-Gateway-Secret": "different-test-secret" * 2}
            assert (await client.get("/live/status", headers=new)).json() == {"reason": "forbidden"}

    asyncio.run(run())


def test_changing_worker_secret_accepts_only_the_new_header(gateway_env):
    """A different Worker can call the gateway only when it has the newly configured secret."""

    async def run():
        original = gateway_env["GATEWAY_WORKER_SECRET"]
        changed = gateway_env | {"GATEWAY_WORKER_SECRET": "another-test-worker-secret" * 2}
        async with live(changed) as rig:
            refused = await rig.request("status", headers={"x-gateway-secret": original})
            assert (refused.status_code, refused.json()) == (403, {"reason": "forbidden"})
            assert (await rig.request("status")).json() == {"live": True}

    asyncio.run(run())
