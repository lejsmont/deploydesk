"""Scenarios that the service-logging tests run in a child process, to read their log lines."""

from __future__ import annotations

import json
import logging
import os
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
