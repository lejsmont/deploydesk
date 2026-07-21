"""Tests for the documented Ring 2 deployment threat controls."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_threat_model_maps_private_service_and_secret_controls_to_owasp() -> None:
    """Assert Ring 2 documents the deployment controls introduced by its Cloud Run path."""

    threat_model = (PROJECT_ROOT / "docs" / "threat-model.md").read_text(encoding="utf-8")

    for required_text in [
        "LLM06: Sensitive Information Disclosure",
        "LLM10: Unbounded Consumption",
        "LLM01: Prompt Injection",
        "Secret Manager",
        "--no-allow-unauthenticated",
        "--max-instances 1",
        "API_KEY",
        "RATE_LIMIT_REQUESTS",
        "deploydesk_proposals",
        "proposal_created",
        "proposal-read, approval, and rejection",
        "identity-bound authorization",
    ]:
        assert required_text in threat_model
