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
from deploydesk.proposals import ProposalNotFoundError
from deploydesk.retrieve import Chunk
from deploydesk.schema import Answer, AnswerRun, AnswerTrace, Proposal, TraceToolCall


@pytest.mark.parametrize("error", [ProposalNotFoundError("missing ticket request"), ValueError("invalid actor")])
def test_cli_governance_errors_print_message_and_exit_one(error: Exception) -> None:
    """Refuse failed approval and print its specific message on stderr."""

    store = Mock()
    store.approve.side_effect = error
    output, stderr = StringIO(), StringIO()
    code = main(["--approve", str(uuid4()), "--actor", "billing-test"],
                governance_store=store, output=output, error=stderr)
    assert code == 1
    assert stderr.getvalue() == f"{error}\n"
    assert output.getvalue() == ""


@pytest.mark.parametrize("args,message", [
    (["question", "--approve", "ID", "--actor", "billing-test"], "a support question cannot be combined"),
    (["--baseline", "--reject", "ID", "--actor", "billing-test"], "--baseline cannot be combined"),
    (["--approve", "ID"], "--actor is required"),
    ([], "a support question is required"),
    (["question", "--actor", "billing-test"], "--actor is only valid"),
])
def test_cli_incompatible_arguments_refuse_before_work(
    args: list[str], message: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject each conflicting argument combination before any model or store work."""

    identifier = str(uuid4())
    work = Mock()
    monkeypatch.setattr(cli, "answer_with_trace", work)
    with pytest.raises(SystemExit) as raised:
        main([identifier if arg == "ID" else arg for arg in args], client=Mock(), governance_store=work)
    assert raised.value.code == 2
    assert message in capsys.readouterr().err
    work.assert_not_called()
    work.approve.assert_not_called()
    work.reject.assert_not_called()


@pytest.mark.parametrize("value", ["0", "-1", "eight"])
def test_cli_refuses_a_k_that_is_not_a_positive_integer(
    value: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refuse 0, a negative number or a word after `--k`, before DeployDesk starts answering."""

    answer = Mock()
    monkeypatch.setattr(cli, "answer_with_trace", answer)
    client, retriever = Mock(), Mock()
    with pytest.raises(SystemExit) as raised:
        main(["question", "--k", value], client=client, retriever=retriever)
    assert raised.value.code == 2
    assert "argument --k: must be a positive integer" in capsys.readouterr().err
    answer.assert_not_called()
    retriever.assert_not_called()
    client.generate.assert_not_called()


def test_cli_default_governance_store_approves_and_prints_status(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use the default store factory for an approval command without opening a connection."""

    from deploydesk import proposals

    identifier = uuid4()
    proposal = Proposal(id=identifier, action="ticket_create", args={}, rationale="test",
                        created_at=datetime.now(UTC), status="executed")
    store = Mock()
    store.approve.return_value = proposal
    factory = Mock(return_value=store)
    monkeypatch.setattr(proposals, "PostgresProposalStore", factory)
    output = StringIO()
    assert main(["--approve", str(identifier), "--actor", "billing-test"], output=output) == 0
    factory.assert_called_once_with()
    store.approve.assert_called_once_with(identifier, actor="billing-test")
    assert output.getvalue() == f"Proposal: {identifier}\nStatus: executed\n"


@pytest.mark.parametrize("args,expected", [({"z": "last", "a": "first"}, "lookup(a=first, z=last)"), ({}, "lookup()")])
def test_cli_trace_prints_sorted_tool_arguments(
    monkeypatch: pytest.MonkeyPatch, args: dict[str, str], expected: str,
) -> None:
    """Print both tool forms through the public command's output."""

    run = AnswerRun(
        answer=Answer(text="Hand off", citations=[], needs_escalation=True),
        trace=AnswerTrace(retrieved_chunk_ids=[], tool_calls=[TraceToolCall(name="lookup", args=args)],
                          final_decision="escalated"),
    )
    monkeypatch.setattr(cli, "answer_with_trace", Mock(return_value=run))
    output = StringIO()
    assert main(["question"], client=Mock(), output=output) == 0
    assert f"tools=[{expected}]" in output.getvalue()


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
            k: Checked to be 1, the smallest `--k` that the command line accepts.
            chroma_dir: Ignored Chroma path matching the retriever contract.

        Returns:
            A single source chunk available for model citation validation.
        """

        assert k == 1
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
            "needs_escalation": False,
        }
    )
    output = StringIO()
    error = StringIO()
    caplog.set_level("INFO", logger="deploydesk.cli")

    exit_code = main(
        [
            "Can I get a refund after 40 days?",
            "--k",
            "1",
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
    trace, = [line for line in rendered.splitlines() if line.startswith("Trace: ")]
    assert "confidence" not in trace
    assert error.getvalue() == ""
    assert not [
        record
        for record in caplog.records
        if record.name == "deploydesk.cli" and record.message == "cli_answer_rendered"
    ]


def test_cli_unknown_customer_declines_before_search_or_model() -> None:
    """Check that the decline names the missing customer record and the trace shows the look-up."""

    client, retriever = Mock(), Mock()
    output = StringIO()
    code = main(
        ["What plan is customer cus_unknown on?"], client=client, retriever=retriever, output=output,
    )

    assert code == 0
    lines = output.getvalue().splitlines()
    assert lines[0] == (
        "I can't answer this question. I found no record for cus_unknown. A billing specialist must answer it."
    )
    assert (
        "Trace: retrieved=[none] tools=[get_subscription(customer_id=cus_unknown)] "
        "iterations=1 decision=abstained deficiency=account_record_unreadable"
    ) in lines
    retriever.assert_not_called()
    client.generate.assert_not_called()


def test_cli_with_empty_search_counts_search_and_declines(tmp_path: Path) -> None:
    """Check that DeployDesk counts an empty search and declines without calling the answer model.

    Args:
        tmp_path: Pytest-managed directory passed through the CLI's retriever.
    """

    client = Mock()
    client.generate.return_value = json.dumps(
        {
            "text": "I cannot verify that from the available policy evidence.",
            "citations": [],
            "needs_escalation": True,
        }
    )
    retriever = Mock(return_value=[])
    output = StringIO()

    exit_code = main(
        [
            "Does DeployDesk sign HIPAA business associate agreements?",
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
        "Trace: retrieved=[none] tools=[none] iterations=1 "
        "decision=abstained deficiency=missing_evidence"
    ) in output.getvalue()
    # why: The safety response must not echo the unsupported question as though it were an answer.
    assert "HIPAA" not in output.getvalue()
    client.generate.assert_not_called()
    retriever.assert_called_once_with(
        "Does DeployDesk sign HIPAA business associate agreements?", 8, tmp_path / "unused-chroma",
    )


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


def test_cli_ticket_request_save_failure_prints_next_step(
    failed_ticket_save_message: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Print the failed-save instructions on stderr and exit 2 without a model call."""

    build_llm_client = Mock()
    monkeypatch.setattr(cli, "_build_llm_client", build_llm_client)
    output, error = StringIO(), StringIO()

    exit_code = main(["Please issue a refund for customer cus_acme."], output=output, error=error)

    assert exit_code == 2
    assert output.getvalue() == ""
    assert error.getvalue() == f"{failed_ticket_save_message}\n"
    build_llm_client.assert_not_called()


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
