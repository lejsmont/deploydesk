"""HTTP surface tests for the DeployDesk FastAPI app."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from deploydesk import app as app_module
from deploydesk import auth as auth_module
from deploydesk.answer import answer_query
from deploydesk.app import HealthResponse, app
from deploydesk.auth import PerKeyRateLimiter, get_rate_limiter
from deploydesk.retrieve import Chunk

API_KEY_HEADERS = {"X-API-Key": "test-api-key"}


@pytest.fixture(autouse=True)
def configure_http_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    """Provide isolated HTTP auth settings and limiter state for every route test."""

    monkeypatch.setenv("API_KEY", API_KEY_HEADERS["X-API-Key"])
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "30")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.setattr(auth_module, "load_local_env", lambda: set())
    limiter = PerKeyRateLimiter()
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    yield
    app.dependency_overrides.clear()


def test_post_query_with_valid_api_key_returns_same_answer_as_cli_loop(tmp_path: Path) -> None:
    """Assert an authenticated HTTP answer matches the shared CLI loop.

    Args:
        tmp_path: Pytest-managed temporary directory passed through app dependencies.
    """

    chunk = Chunk(
        doc_id="refunds-policy.md",
        chunk_id="refunds-policy.md::chunk-0",
        text="Renewals are not refundable after the renewal charge is captured.",
        score=1.0,
    )
    retriever = Mock(return_value=[chunk])
    client = Mock()
    client.generate.return_value = _answer_json(
        text="Renewals are not refundable after the renewal charge is captured.",
        citations=[("refunds-policy.md", "refunds-policy.md::chunk-0")],
    )

    expected = answer_query(
        "Can I get a refund after 40 days on a renewal?",
        client=client,
        chroma_dir=tmp_path / "chroma",
        retriever=retriever,
    )
    client.generate.reset_mock()
    retriever.reset_mock(return_value=True)
    retriever.return_value = [chunk]
    app.dependency_overrides[app_module.get_llm_client] = lambda: client
    app.dependency_overrides[app_module.get_retriever] = lambda: retriever
    app.dependency_overrides[app_module.get_chroma_dir] = lambda: tmp_path / "chroma"

    try:
        response = TestClient(app).post(
            "/query",
            json={"question": "Can I get a refund after 40 days on a renewal?"},
            headers=API_KEY_HEADERS,
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == expected.model_dump()
    client.generate.assert_called_once()
    retriever.assert_called_once_with(
        "Can I get a refund after 40 days on a renewal?",
        8,
        tmp_path / "chroma",
    )


def test_post_query_with_valid_api_key_refund_action_escalates_before_dependencies(
    tmp_path: Path,
) -> None:
    """Assert fail-closed bounded autonomy holds over HTTP.

    Args:
        tmp_path: Pytest-managed temporary directory passed through app dependencies.
    """

    retriever = Mock()
    client = Mock()
    get_subscription = Mock()
    app.dependency_overrides[app_module.get_llm_client] = lambda: client
    app.dependency_overrides[app_module.get_retriever] = lambda: retriever
    app.dependency_overrides[app_module.get_chroma_dir] = lambda: tmp_path / "chroma"
    app.dependency_overrides[app_module.get_tool_registry] = lambda: {
        "get_subscription": get_subscription,
    }

    try:
        response = TestClient(app).post(
            "/query",
            json={"question": "Please issue a refund for customer cus_acme."},
            headers=API_KEY_HEADERS,
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["needs_escalation"] is True
    assert payload["citations"] == []
    assert "read-only" in payload["text"]
    retriever.assert_not_called()
    client.generate.assert_not_called()
    get_subscription.assert_not_called()


def test_post_query_emits_structured_request_log_for_escalation(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert completed HTTP requests emit one JSON trace log line.

    Args:
        tmp_path: Pytest-managed temporary directory passed through app dependencies.
        caplog: Pytest log capture fixture for structured request fields.
    """

    raw_question = "Please issue a refund for ada@example.com customer cus_acme."
    retriever = Mock()
    client = Mock()
    app.dependency_overrides[app_module.get_llm_client] = lambda: client
    app.dependency_overrides[app_module.get_retriever] = lambda: retriever
    app.dependency_overrides[app_module.get_chroma_dir] = lambda: tmp_path / "chroma"
    caplog.set_level("INFO", logger="deploydesk.obs")

    try:
        response = TestClient(app).post(
            "/query",
            json={"question": raw_question},
            headers=API_KEY_HEADERS,
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    records = [record for record in caplog.records if record.name == "deploydesk.obs"]
    assert len(records) == 1
    payload = json.loads(records[0].message)
    assert payload["event"] == "request_completed"
    assert payload["query"]["length"] == len(raw_question)
    assert len(payload["query"]["sha256_16"]) == 16
    assert payload["retrieved_chunk_ids"] == []
    assert payload["tool_calls"] == []
    assert payload["escalated"] is True
    assert payload["latency_ms"] >= 0
    assert "ada@example.com" not in records[0].message
    assert "cus_acme" not in records[0].message
    retriever.assert_not_called()
    client.generate.assert_not_called()


def test_post_query_logs_retrieval_setup_failure(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert transport dependency failures are logged and returned as unavailable.

    Args:
        tmp_path: Pytest-managed temporary directory passed through app dependencies.
        caplog: Pytest log capture fixture for structured transport fields.
    """

    retriever = Mock(side_effect=ValueError("Chroma collection has not been created"))
    client = Mock()
    app.dependency_overrides[app_module.get_llm_client] = lambda: client
    app.dependency_overrides[app_module.get_retriever] = lambda: retriever
    app.dependency_overrides[app_module.get_chroma_dir] = lambda: tmp_path / "chroma"
    caplog.set_level("INFO", logger="deploydesk.app")

    try:
        response = TestClient(app).post(
            "/query",
            json={"question": "Can I get a refund after 40 days on a renewal?"},
            headers=API_KEY_HEADERS,
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    records = [
        record
        for record in caplog.records
        if record.name == "deploydesk.app" and record.message == "http_query_unavailable"
    ]
    assert records
    assert records[-1].reason == "answer_dependency_failed"
    assert records[-1].error_type == "ValueError"


def test_post_query_logs_missing_llm_configuration(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert missing HTTP model configuration is logged as unavailable.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
        caplog: Pytest log capture fixture for structured transport fields.
    """

    monkeypatch.delenv("DEPLOYDESK_LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(app_module, "load_local_env", lambda: set())
    caplog.set_level("INFO", logger="deploydesk.app")

    response = TestClient(app).post(
        "/query",
        json={"question": "Can I get a refund after 40 days on a renewal?"},
        headers=API_KEY_HEADERS,
    )

    assert response.status_code == 503
    records = [
        record
        for record in caplog.records
        if record.name == "deploydesk.app" and record.message == "http_query_unavailable"
    ]
    assert records
    assert records[-1].reason == "missing_llm_model"


def test_post_query_logs_missing_llm_api_key(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert missing HTTP API-key configuration is logged as unavailable.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
        caplog: Pytest log capture fixture for structured transport fields.
    """

    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "claude-example")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(app_module, "load_local_env", lambda: set())
    caplog.set_level("INFO", logger="deploydesk.app")

    response = TestClient(app).post(
        "/query",
        json={"question": "Can I get a refund after 40 days on a renewal?"},
        headers=API_KEY_HEADERS,
    )

    assert response.status_code == 503
    records = [
        record
        for record in caplog.records
        if record.name == "deploydesk.app" and record.message == "http_query_unavailable"
    ]
    assert records
    assert records[-1].reason == "missing_llm_api_key"


def test_post_query_retrieve_k_comes_from_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert HTTP retrieval size is configured through ``RETRIEVE_K``.

    Args:
        tmp_path: Pytest-managed temporary directory passed through app dependencies.
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    chunk = Chunk(
        doc_id="refunds-policy.md",
        chunk_id="refunds-policy.md::chunk-0",
        text="Renewals are not refundable after the renewal charge is captured.",
        score=1.0,
    )
    retriever = Mock(return_value=[chunk])
    client = Mock()
    client.generate.return_value = _answer_json(
        text="Renewals are not refundable after the renewal charge is captured.",
        citations=[("refunds-policy.md", "refunds-policy.md::chunk-0")],
    )
    monkeypatch.setenv("RETRIEVE_K", "3")
    app.dependency_overrides[app_module.get_llm_client] = lambda: client
    app.dependency_overrides[app_module.get_retriever] = lambda: retriever
    app.dependency_overrides[app_module.get_chroma_dir] = lambda: tmp_path / "chroma"

    try:
        response = TestClient(app).post(
            "/query",
            json={"question": "Can I get a refund after 40 days on a renewal?"},
            headers=API_KEY_HEADERS,
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    retriever.assert_called_once_with(
        "Can I get a refund after 40 days on a renewal?",
        3,
        tmp_path / "chroma",
    )


def test_post_query_rejects_missing_or_wrong_api_key_before_dependencies() -> None:
    """Assert unauthenticated requests cannot initialize the support-loop dependencies."""

    build_llm_client = Mock()
    app.dependency_overrides[app_module.get_llm_client] = build_llm_client

    try:
        missing_key = TestClient(app).post(
            "/query",
            json={"question": "What is the refund policy?"},
        )
        wrong_key = TestClient(app).post(
            "/query",
            json={"question": "What is the refund policy?"},
            headers={"X-API-Key": "wrong-key"},
        )
    finally:
        app.dependency_overrides.clear()

    assert missing_key.status_code == 401
    assert missing_key.json() == {"detail": "Invalid API key"}
    assert wrong_key.status_code == 401
    assert wrong_key.json() == {"detail": "Invalid API key"}
    build_llm_client.assert_not_called()


def test_post_query_rejects_non_ascii_api_key_before_dependencies() -> None:
    """Assert a latin-1-decoded API-key header returns an ordinary unauthorized response."""

    build_llm_client = Mock()
    app.dependency_overrides[app_module.get_llm_client] = build_llm_client

    try:
        response = TestClient(app).post(
            "/query",
            json={"question": "What is the refund policy?"},
            headers=[(b"X-API-Key", b"\xff")],
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid API key"}
    build_llm_client.assert_not_called()


def test_post_query_rate_limit_returns_retry_after_for_authenticated_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a valid key is throttled with a retry deadline after its request budget."""

    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "2")
    client = Mock()
    app.dependency_overrides[app_module.get_llm_client] = lambda: client

    try:
        responses = [
            TestClient(app).post(
                "/query",
                json={"question": "Please issue a refund for customer cus_acme."},
                headers=API_KEY_HEADERS,
            )
            for _ in range(3)
        ]
    finally:
        app.dependency_overrides.clear()

    assert [response.status_code for response in responses] == [200, 200, 429]
    assert responses[-1].json() == {"detail": "Rate limit exceeded"}
    assert responses[-1].headers["Retry-After"] == "60"
    client.generate.assert_not_called()


def test_get_health_reports_selected_store_readiness_without_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert health remains probe-safe without HTTP authentication configuration."""

    monkeypatch.delenv("API_KEY", raising=False)
    app.dependency_overrides[app_module.get_health_checker] = lambda: lambda: HealthResponse(
        status="ok",
        ready=True,
        vector_store="chroma",
        store_connected=True,
    )

    try:
        response = TestClient(app).get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "ready": True,
        "vector_store": "chroma",
        "store_connected": True,
        "detail": None,
    }


def test_get_health_returns_503_and_logs_when_degraded(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert degraded readiness is reflected in the HTTP status line.

    Args:
        caplog: Pytest log capture fixture for structured readiness fields.
    """

    app.dependency_overrides[app_module.get_health_checker] = lambda: lambda: HealthResponse(
        status="degraded",
        ready=False,
        vector_store="chroma",
        store_connected=False,
        detail="store unavailable",
    )
    caplog.set_level("INFO", logger="deploydesk.app")

    try:
        response = TestClient(app).get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "ready": False,
        "vector_store": "chroma",
        "store_connected": False,
        "detail": "store unavailable",
    }
    records = [
        record
        for record in caplog.records
        if record.name == "deploydesk.app" and record.message == "http_health_degraded"
    ]
    assert records
    assert records[-1].vector_store == "chroma"
    assert records[-1].store_connected is False
    assert records[-1].detail == "store unavailable"


def test_check_store_health_degrades_without_exposing_backend_error(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert backend connection failures become sanitized readiness failures.

    Args:
        monkeypatch: Pytest fixture for replacing the selected store probe.
        caplog: Pytest log capture fixture for structured readiness fields.
    """

    class FailingStore:
        """Store stub that simulates an unavailable backend."""

        def query(self, embedding: list[float], n_results: int) -> list[object]:
            """Raise a backend-like connection error."""

            raise ConnectionError("postgresql://user:password@example/deploydesk")

    monkeypatch.setattr(app_module, "_store_for_health", lambda vector_store_name: FailingStore())
    caplog.set_level("INFO", logger="deploydesk.app")

    response = app_module.check_store_health()

    assert response.ready is False
    assert response.store_connected is False
    assert response.vector_store == "chroma"
    assert response.detail == "ConnectionError"
    records = [
        record
        for record in caplog.records
        if record.name == "deploydesk.app" and record.message == "http_health_probe_failed"
    ]
    assert records
    assert records[-1].error_type == "ConnectionError"
    assert records[-1].detail == "ConnectionError"


def test_check_store_health_degrades_when_local_model_is_not_cached(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert readiness rejects local mode before routing to a cache-missing query path.

    Args:
        monkeypatch: Pytest fixture for replacing the configured provider.
    """

    def unavailable_embedder(*, allow_model_download: bool = False) -> object:
        """Model the cache-only provider's missing-artifact failure."""

        assert allow_model_download is False
        raise RuntimeError("local embedding model is not cached")

    monkeypatch.setenv("EMBEDDINGS", "local")
    monkeypatch.setattr(app_module, "configured_embedder", unavailable_embedder)

    response = app_module.check_store_health()

    assert response.status == "degraded"
    assert response.ready is False
    assert response.store_connected is False
    assert response.detail == "local embedding model is not cached"


def test_src_app_shim_exports_fastapi_app_for_uvicorn_command() -> None:
    """Assert the documented ``uvicorn src.app:app`` target resolves."""

    from src.app import app as shim_app

    assert shim_app is app


def _answer_json(
    *,
    text: str,
    citations: list[tuple[str, str]],
    needs_escalation: bool = False,
    confidence: float = 0.82,
) -> str:
    return json.dumps(
        {
            "text": text,
            "citations": [
                {"doc_id": doc_id, "chunk_id": chunk_id}
                for doc_id, chunk_id in citations
            ],
            "confidence": confidence,
            "needs_escalation": needs_escalation,
        }
    )
