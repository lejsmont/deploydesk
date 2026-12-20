"""Check the lines the service writes to stderr without pytest's logging handlers."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from deploydesk import app as app_module
from deploydesk.auth import get_rate_limiter
from deploydesk.config import load_local_env
from deploydesk.proposals import ProposalPersistenceError

_API_KEY = "service-logging-test"
_HEADERS = {"X-API-Key": _API_KEY}
_QUESTION = {"question": "What is the refund policy?"}
_TICKET = {"question": "Please issue a refund for customer cus_acme."}
_TICKET_PATH = "/proposals/00000000-0000-0000-0000-000000000001"


def _stderr(scenario: Callable[[Path], None], tmp_path: Path) -> str:
    result = subprocess.run(
        [
            sys.executable, "-c",
            f"import sys; from pathlib import Path; from tests.test_service_logging import {scenario.__name__}; "
            f"{scenario.__name__}(Path(sys.argv[1]))",
            str(tmp_path / ".env"),
        ],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    return result.stderr


def _prepare_startup(env_file: Path) -> None:
    # why: Each scenario runs in its own Python process and tests the log format with a ready store.
    load_local_env.__defaults__ = (env_file,)
    os.environ.update(VECTOR_STORE="chroma", EMBEDDINGS="hash")
    app_module._store_for_health = Mock(return_value=Mock(query=Mock(return_value=[object()])))
    app_module.import_module = Mock()


def _log_samples(env_file: Path) -> None:
    class Unprintable:
        def __str__(self) -> str:
            raise ValueError("There is no text for this object")

    _prepare_startup(env_file)
    app_logger = logging.getLogger("deploydesk.app")
    root = logging.getLogger()
    with TestClient(app_module.app):
        assert len(root.handlers) == 1
        app_logger.warning("test %s", "event", extra={
            "reason": "unavailable", "request_id": UUID(int=1),
        })
        app_logger.warning("Plain warning")
        app_logger.info("Application INFO")
        logging.getLogger("unrelated_library").info("Library INFO")
        circular: list[object] = []
        circular.append(circular)
        app_logger.warning("Keep the message", extra={"circular": circular})
        app_logger.warning("Keep the template %s %s", "one argument")
        app_logger.warning(Unprintable())
        try:
            raise RuntimeError("Probe stopped")
        except RuntimeError:
            app_logger.exception("Probe failed", extra={"reason": "read_failed"})

    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("Existing handler %(message)s"))
    root.handlers[:] = [handler]
    with TestClient(app_module.app):
        assert root.handlers == [handler]
        app_logger.warning("Still installed", extra={"reason": "keep_handler"})


def test_service_logging_formats_extra_fields_and_preserves_messages(tmp_path: Path) -> None:
    """Print structured warnings, plain messages, and tracebacks using the real startup setup."""

    output = _stderr(_log_samples, tmp_path).splitlines()
    assert output[:7] == [
        '{"event":"test event","reason":"unavailable","request_id":"00000000-0000-0000-0000-000000000001"}',
        "Plain warning",
        "Keep the message",
        "Keep the template %s %s",
        "Log message could not be formatted",
        '{"event":"Probe failed","reason":"read_failed"}',
        "Traceback (most recent call last):",
    ]
    assert output[-2:] == ["RuntimeError: Probe stopped", "Existing handler Still installed"]
    assert all("INFO" not in line for line in output)


def _failed_requests(env_file: Path) -> None:
    _prepare_startup(env_file)
    with pytest.MonkeyPatch.context() as settings:
        settings.setenv("API_KEY", _API_KEY)
        settings.setenv("VECTOR_STORE", "chroma")
        settings.setattr(app_module, "_request_data_version", lambda _: "")
        with TestClient(app_module.app) as client:
            def query(path: str = "/query", question: dict[str, str] = _QUESTION) -> Response:
                return client.post(path, headers=_HEADERS, json=question)

            with patch.object(app_module, "configured_answerer_llm_settings",
                              side_effect=ValueError("DEPLOYDESK_LLM_MODEL is required")):
                assert query().status_code == 503
            with patch.object(app_module, "configured_answerer_llm_settings", return_value=Mock()):
                with patch.object(app_module, "build_llm_client", side_effect=RuntimeError("test outage")):
                    assert query().status_code == 503
            with settings.context() as limit:
                limit.setenv("RETRIEVE_K", "0")
                assert query().status_code == 503

            store = Mock()
            app_module.app.dependency_overrides[app_module.get_proposal_store] = lambda: store
            app_module.app.dependency_overrides[app_module.get_governance_store] = lambda: store
            store.create_pending.side_effect = ProposalPersistenceError("test outage")
            assert query(question=_TICKET).status_code == 503
            stream = query("/query/stream", question=_TICKET)
            assert stream.status_code == 200
            assert json.loads(stream.text.splitlines()[-1])["reason"] == "answer_dependency_failed"

            for operation in ("approve", "reject"):
                getattr(store, operation).side_effect = ProposalPersistenceError("test outage")
                assert client.post(
                    f"{_TICKET_PATH}/{operation}", headers=_HEADERS, json={"actor": "billing-ops"},
                ).status_code == 503
            store.read.side_effect = ProposalPersistenceError("test outage")
            assert client.get(_TICKET_PATH, headers=_HEADERS).status_code == 503

            probe = Mock()
            probe.query.side_effect = ConnectionError("private connection details")
            with patch.object(app_module, "_store_for_health", return_value=probe):
                assert client.get("/health").status_code == 503

            with settings.context() as auth:
                auth.setenv("API_KEY", "")
                assert query().status_code == 503
            with settings.context() as rate:
                rate.setenv("RATE_LIMIT_REQUESTS", "invalid")
                assert query().status_code == 503


def test_service_logs_each_unavailable_path_to_stderr(tmp_path: Path) -> None:
    """Read each request failure from stderr at the service's default log levels."""

    assert _stderr(_failed_requests, tmp_path).splitlines() == [
        '{"event":"http_query_unavailable","reason":"missing_llm_model"}',
        '{"error_type":"RuntimeError","event":"http_query_unavailable","reason":"llm_client_unavailable"}',
        '{"event":"http_query_unavailable","reason":"invalid_retrieve_k"}',
        '{"error_type":"ProposalPersistenceError","event":"http_query_unavailable","reason":"answer_dependency_failed"}',
        '{"error_type":"ProposalPersistenceError","event":"http_query_unavailable","reason":"answer_dependency_failed"}',
        *[
            f'{{"error_type":"ProposalPersistenceError","event":"http_proposal_unavailable",'
            f'"operation":"{operation}","reason":"ticket_request_store_unavailable"}}'
            for operation in ("approve", "reject", "read")
        ],
        '{"detail":"ConnectionError","error_type":"ConnectionError","event":"http_health_probe_failed",'
        '"reason":"store_probe_failed","vector_store":"chroma"}',
        '{"detail":"ConnectionError","event":"http_health_degraded","reason":"store_not_ready",'
        '"store_connected":false,"vector_store":"chroma"}',
        '{"event":"http_auth_unavailable","reason":"invalid_api_key_config"}',
        '{"event":"http_rate_limit_unavailable","reason":"invalid_rate_limit_config"}',
    ]


def _rejected_requests(env_file: Path) -> None:
    _prepare_startup(env_file)
    with pytest.MonkeyPatch.context() as settings:
        settings.setenv("API_KEY", _API_KEY)
        settings.setenv("RATE_LIMIT_REQUESTS", "1")
        limiter = get_rate_limiter()
        assert limiter.acquire(_API_KEY, limit=1, window_seconds=60).allowed
        with TestClient(app_module.app) as client:
            assert client.post("/query", headers={"X-API-Key": "wrong"}, json=_QUESTION).status_code == 401
            assert client.post("/query", headers=_HEADERS, json=_QUESTION).status_code == 429


def test_service_does_not_print_auth_rejections_or_rate_limits(tmp_path: Path) -> None:
    """Leave per-request 401 and 429 reporting to the server's request log."""

    assert _stderr(_rejected_requests, tmp_path) == ""
