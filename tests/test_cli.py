"""Behavior tests for the grounded-answer and approval CLI."""

from __future__ import annotations

import importlib.util
import json
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest

import deploydesk.cli as cli
from deploydesk.cli import main
from deploydesk.ingest import ingest_corpus
from deploydesk.retrieve import Chunk
from deploydesk.schema import Proposal


def test_cli_main_prints_answer_citations_and_trace_without_duplicate_log(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert CLI output includes the grounded answer and compact trace.

    Args:
        tmp_path: Pytest-managed temporary directory passed through injected dependencies.
        caplog: Pytest log capture fixture for guarding against duplicate CLI trace logs.
    """

    def retrieve_policy_context(question: str, k: int, chroma_dir: Path) -> list[Chunk]:
        """Return one cited policy chunk for the CLI test.

        Args:
            question: Ignored query argument matching the retriever contract.
            k: Ignored result count matching the retriever contract.
            chroma_dir: Ignored Chroma path matching the retriever contract.

        Returns:
            A single source chunk available for model citation validation.
        """

        return [
            Chunk(
                doc_id="refunds-policy.md",
                chunk_id="refunds-policy.md::chunk-0",
                text="Renewals are not refundable after the renewal charge is captured.",
                score=1.0,
            )
        ]

    client = Mock()
    client.generate.return_value = json.dumps(
        {
            "text": "Renewals are not refundable after the renewal charge is captured.",
            "citations": [
                {
                    "doc_id": "refunds-policy.md",
                    "chunk_id": "refunds-policy.md::chunk-0",
                }
            ],
            "confidence": 0.87,
            "needs_escalation": False,
        }
    )
    output = StringIO()
    error = StringIO()
    caplog.set_level("INFO", logger="deploydesk.cli")

    exit_code = main(
        [
            "Can I get a refund after 40 days?",
            "--chroma-dir",
            str(tmp_path / "unused-chroma"),
        ],
        client=client,
        retriever=retrieve_policy_context,
        output=output,
        error=error,
    )

    assert exit_code == 0
    rendered = output.getvalue()
    assert "Renewals are not refundable" in rendered
    assert "- refunds-policy.md#refunds-policy.md::chunk-0" in rendered
    assert "Trace: retrieved=[refunds-policy.md::chunk-0]" in rendered
    assert "tools=[none]" in rendered
    assert "decision=answered" in rendered
    assert error.getvalue() == ""
    assert not [
        record
        for record in caplog.records
        if record.name == "deploydesk.cli" and record.message == "cli_answer_rendered"
    ]


def test_cli_with_zero_retrieval_limit_prints_typed_abstention_trace(tmp_path: Path) -> None:
    """Assert the documented no-evidence walkthrough names the missing evidence.

    Args:
        tmp_path: Pytest-managed directory passed through the CLI's retriever.
    """

    client = Mock()
    client.generate.return_value = json.dumps(
        {
            "text": "I cannot verify that from the available policy evidence.",
            "citations": [],
            "confidence": 0.0,
            "needs_escalation": True,
        }
    )
    retriever = Mock(return_value=[])
    output = StringIO()

    exit_code = main(
        [
            "Does DeployDesk sign HIPAA business associate agreements?",
            "--k",
            "0",
            "--chroma-dir",
            str(tmp_path / "unused-chroma"),
        ],
        client=client,
        retriever=retriever,
        output=output,
        error=StringIO(),
    )

    assert exit_code == 0
    assert (
        "Trace: retrieved=[none] tools=[none] iterations=3 "
        "decision=abstained deficiency=missing_evidence confidence=0.00"
    ) in output.getvalue()
    # why: The safety response must not echo the unsupported question as though it were an answer.
    assert "HIPAA" not in output.getvalue()
    assert client.generate.call_count == 3
    assert retriever.call_count == 3
    assert all(call.args[1] == 0 for call in retriever.call_args_list)


def test_src_cli_shim_exposes_deploydesk_cli_main() -> None:
    """Assert the milestone's ``python -m src.cli`` module uses the package CLI."""

    shim_path = Path(__file__).resolve().parents[1] / "src" / "cli.py"
    spec = importlib.util.spec_from_file_location("milestone_cli_shim", shim_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.main is main


def test_python_module_baseline_command_prints_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The baseline CLI option prints an extractive answer without a model."""

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "billing.md").write_text(
        "Payment is due within ten days of invoice issue.\n", encoding="utf-8"
    )
    chroma_dir = tmp_path / "chroma"
    monkeypatch.setenv("EMBEDDINGS", "hash")
    ingest_corpus(corpus_dir=corpus, chroma_dir=chroma_dir, chunk_summaries=None)
    monkeypatch.setattr(cli, "load_local_env", lambda: set())
    output = StringIO()
    error = StringIO()

    exit_code = main(
        ["When is payment due?", "--baseline", "--chroma-dir", str(chroma_dir)],
        output=output,
        error=error,
    )

    assert exit_code == 0, error.getvalue()
    assert "Payment is due within ten days" in output.getvalue()
    assert "Citations:\n- billing.md#billing.md::chunk-0" in output.getvalue()
    assert "decision=answered" in output.getvalue()


def test_cli_write_intent_prints_pending_proposal_id_without_model_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert CLI write proposals do not require model construction or model secrets.

    Args:
        monkeypatch: Pytest fixture for replacing the prohibited LLM builder.
    """

    proposal = Proposal(
        id=uuid4(),
        action="ticket_create",
        args={"request": "Please issue a refund for customer cus_acme.", "customer_id": "cus_acme"},
        rationale="A human must approve this account change.",
        created_at=datetime.now(UTC),
    )
    proposal_store = Mock()
    proposal_store.create_pending.return_value = proposal
    build_llm_client = Mock()
    monkeypatch.setattr(cli, "_build_llm_client", build_llm_client)
    output = StringIO()

    exit_code = main(
        ["Please issue a refund for customer cus_acme."],
        proposal_store=proposal_store,
        output=output,
        error=StringIO(),
    )

    assert exit_code == 0
    assert f"Proposal: {proposal.id}" in output.getvalue()
    build_llm_client.assert_not_called()
    proposal_store.create_pending.assert_called_once()


def test_cli_approval_command_executes_governance_store_without_building_an_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the CLI exposes the same human approval transition as the HTTP route."""

    proposal = Proposal(
        id=uuid4(),
        action="ticket_create",
        args={"request": "Please issue a refund for customer cus_acme.", "customer_id": "cus_acme"},
        rationale="A human must approve this account change.",
        created_at=datetime.now(UTC),
        status="executed",
    )
    governance_store = Mock()
    governance_store.approve.return_value = proposal
    build_llm_client = Mock()
    monkeypatch.setattr(cli, "_build_llm_client", build_llm_client)
    output = StringIO()

    exit_code = main(
        ["--approve", str(proposal.id), "--actor", "billing-ops"],
        governance_store=governance_store,
        output=output,
        error=StringIO(),
    )

    assert exit_code == 0
    assert f"Proposal: {proposal.id}" in output.getvalue()
    assert "Status: executed" in output.getvalue()
    governance_store.approve.assert_called_once_with(proposal.id, actor="billing-ops")
    build_llm_client.assert_not_called()


def test_cli_rejection_command_calls_governance_store_without_building_an_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the CLI exposes the same human rejection transition as the HTTP route."""

    proposal = Proposal(
        id=uuid4(),
        action="ticket_create",
        args={"request": "Please issue a refund for customer cus_acme.", "customer_id": "cus_acme"},
        rationale="A human must approve this account change.",
        created_at=datetime.now(UTC),
        status="rejected",
    )
    governance_store = Mock()
    governance_store.reject.return_value = proposal
    build_llm_client = Mock()
    monkeypatch.setattr(cli, "_build_llm_client", build_llm_client)
    output = StringIO()

    exit_code = main(
        ["--reject", str(proposal.id), "--actor", "billing-ops"],
        governance_store=governance_store,
        output=output,
        error=StringIO(),
    )

    assert exit_code == 0
    assert f"Proposal: {proposal.id}" in output.getvalue()
    assert "Status: rejected" in output.getvalue()
    governance_store.reject.assert_called_once_with(proposal.id, actor="billing-ops")
    build_llm_client.assert_not_called()


def test_cli_loads_local_env_before_model_settings_are_built(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert dotenv-loaded model config reaches the built model client.

    Args:
        tmp_path: Pytest-managed temporary directory passed through injected dependencies.
        monkeypatch: Pytest fixture for isolated environment and dependency mutation.
    """

    def load_env_from_test() -> set[str]:
        monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "model-from-local-env")
        return {"DEPLOYDESK_LLM_MODEL"}

    def retrieve_policy_context(question: str, k: int, chroma_dir: Path) -> list[Chunk]:
        """Return one cited policy chunk for the CLI config test.

        Args:
            question: Ignored query argument matching the retriever contract.
            k: Ignored result count matching the retriever contract.
            chroma_dir: Ignored Chroma path matching the retriever contract.

        Returns:
            A single source chunk available for model citation validation.
        """

        return [
            Chunk(
                doc_id="refunds-policy.md",
                chunk_id="refunds-policy.md::chunk-0",
                text="Renewals are not refundable after the renewal charge is captured.",
                score=1.0,
            )
        ]

    client = Mock()
    client.generate.return_value = json.dumps(
        {
            "text": "Renewals are not refundable after the renewal charge is captured.",
            "citations": [
                {
                    "doc_id": "refunds-policy.md",
                    "chunk_id": "refunds-policy.md::chunk-0",
                }
            ],
            "confidence": 0.87,
            "needs_escalation": False,
        }
    )
    build_llm_client = Mock(return_value=client)
    monkeypatch.delenv("DEPLOYDESK_LLM_MODEL", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(cli, "load_local_env", load_env_from_test)
    monkeypatch.setattr(cli, "build_llm_client", build_llm_client)

    exit_code = main(
        [
            "Can I get a refund after 40 days?",
            "--chroma-dir",
            str(tmp_path / "unused-chroma"),
        ],
        retriever=retrieve_policy_context,
        output=StringIO(),
        error=StringIO(),
    )

    assert exit_code == 0
    build_llm_client.assert_called_once()
    assert build_llm_client.call_args.args[0].model == "model-from-local-env"


def test_cli_missing_model_configuration_names_the_baseline_smoke_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a live-model setup error tells an operator how to run offline instead.

    Args:
        monkeypatch: Pytest fixture for replacing live configuration loading.
    """

    monkeypatch.setattr(cli, "load_local_env", lambda: set())
    monkeypatch.setattr(
        cli,
        "configured_answerer_llm_settings",
        Mock(side_effect=ValueError("DEPLOYDESK_LLM_MODEL is required for live LLM calls")),
    )
    error = StringIO()

    exit_code = main(
        ["Can I get a refund after 40 days on a renewal?"],
        output=StringIO(),
        error=error,
    )

    assert exit_code == 2
    assert "DEPLOYDESK_LLM_MODEL" in error.getvalue()
    assert "--baseline" in error.getvalue()
