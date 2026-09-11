"""Exercise real SDK timeout and retry behavior against a silent local HTTP server."""

from __future__ import annotations

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from deploydesk.config import LLMTimeoutSettings, configured_llm_timeouts
from deploydesk.llm import AnthropicLLMClient, OpenAILLMClient
from deploydesk.request_calls import RequestCalls


@pytest.mark.parametrize("provider", ["anthropic", "openai"])
@pytest.mark.parametrize("retries", [0, 1, 2])
def test_silent_server_triggers_sdk_timeout_and_exact_transport_retry_count(
    provider: str, retries: int,
) -> None:
    """A real socket stalls past the configured read timeout for every attempt."""

    release = threading.Event()

    class SilentHandler(BaseHTTPRequestHandler):
        """Accept the request then withhold a response until the test cleans up."""

        def do_POST(self) -> None:
            """Hold the connection open long enough to require a client timeout."""

            release.wait(10)

        def log_message(self, format: str, *args: object) -> None:
            """Keep synthetic HTTP requests out of the test output."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), SilentHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    timeouts = LLMTimeoutSettings(timeout_seconds=0.03, connect_seconds=0.03, max_retries=retries)
    kwargs = {"model": "test-model", "api_key": "synthetic", "base_url": f"http://127.0.0.1:{server.server_port}"}
    client = (AnthropicLLMClient(**kwargs, timeouts=timeouts) if provider == "anthropic" else
              OpenAILLMClient(**kwargs, timeouts=timeouts, output_token_parameter="max_tokens"))
    calls = RequestCalls()
    started = time.monotonic()
    try:
        with pytest.raises(Exception) as raised:
            calls.generate(client, "synthetic question", "draft")
        assert type(raised.value).__name__ == "APITimeoutError"
        assert time.monotonic() - started < 5
        assert client.transport_attempts == retries + 1
        assert calls.totals["draft"].application_calls == 1
        assert calls.totals["draft"].transport_attempts == retries + 1
        assert calls.totals["draft"].unknown_usage_calls == 1
        # why: SDK internals expose these settings; an SDK rename must fail this wiring check.
        assert client._client.timeout.connect == 0.03
        assert client._client.timeout.read == 0.03
        assert client._client.max_retries == retries
        assert client._client._client.follow_redirects is True
    finally:
        release.set()
        client._client.close()
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.parametrize("name,value", [
    ("LLM_TIMEOUT_SECONDS", "0"), ("LLM_TIMEOUT_SECONDS", "nan"),
    ("LLM_CONNECT_TIMEOUT_SECONDS", "inf"), ("LLM_CONNECT_TIMEOUT_SECONDS", "-1"),
    ("LLM_MAX_RETRIES", "-1"), ("LLM_MAX_RETRIES", "1.5"),
])
def test_invalid_network_limits_are_rejected(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    """Invalid settings must not silently restore SDK defaults."""

    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError):
        configured_llm_timeouts()


def test_network_limit_defaults_and_environment_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every model role reads the same explicit defaults and optional overrides."""

    assert configured_llm_timeouts() == LLMTimeoutSettings(30, 5, 1)
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "12")
    monkeypatch.setenv("LLM_CONNECT_TIMEOUT_SECONDS", "2")
    monkeypatch.setenv("LLM_MAX_RETRIES", "0")
    assert configured_llm_timeouts() == LLMTimeoutSettings(12, 2, 0)
