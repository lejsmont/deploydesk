"""Check the lines the service writes to stderr without pytest's logging handlers."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from tests.service_logging_helpers import _failed_requests, _log_samples, _rejected_requests


def _stderr(scenario: Callable[[Path], None], tmp_path: Path) -> str:
    result = subprocess.run(
        [
            sys.executable, "-c",
            f"import sys; from pathlib import Path; from tests.service_logging_helpers import {scenario.__name__}; "
            f"{scenario.__name__}(Path(sys.argv[1]))",
            str(tmp_path / ".env"),
        ],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    return result.stderr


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


def test_service_does_not_print_auth_rejections_or_rate_limits(tmp_path: Path) -> None:
    """Leave per-request 401 and 429 reporting to the server's request log."""

    assert _stderr(_rejected_requests, tmp_path) == ""
