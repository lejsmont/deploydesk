"""Behavior tests for schema-valid grounded support answers."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock

import pytest

import deploydesk.answer as answer_module
from deploydesk.answer import answer_query, answer_with_trace, baseline_extract
from deploydesk.ingest import DEFAULT_CORPUS_DIR, ingest_corpus
from deploydesk.retrieve import Chunk
from deploydesk.schema import Answer, AnswerRun, AnswerTrace


def test_answer_query_invokes_compiled_graph_and_llm_client_for_product_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert product answering uses the LLM client rather than extraction.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
        monkeypatch: Pytest fixture for observing the compiled graph boundary.
    """

    graph = answer_module._ANSWER_GRAPH
    graph_inputs: list[dict[str, object]] = []
    graph_outputs: list[dict[str, object]] = []

    class RecordingGraph:
        """Delegate graph execution while retaining each product-path input state."""

        def invoke(self, state: dict[str, object]) -> dict[str, object]:
            """Record and delegate one graph invocation.

            Args:
                state: Initial graph state supplied by the public product entrypoint.

            Returns:
                The compiled graph's terminal state.
            """

            graph_inputs.append(state)
            result = graph.invoke(state)
            graph_outputs.append(result)
            return result

    monkeypatch.setattr(answer_module, "_ANSWER_GRAPH", RecordingGraph())
    chroma_dir = tmp_path / "chroma"
    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    client = Mock()
    client.generate.return_value = _answer_json(
        text="Renewals are not refundable after the renewal charge is captured.",
        citations=[("refunds-policy.md", "refunds-policy.md::chunk-0")],
    )

    answer = answer_query(
        "Can I get a refund after 40 days on a renewal?",
        client=client,
        chroma_dir=chroma_dir,
    )

    client.generate.assert_called_once()
    assert len(graph_inputs) == 1
    assert graph_inputs[0]["question"] == "Can I get a refund after 40 days on a renewal?"
    assert graph_inputs[0]["trace"] is None
    assert isinstance(graph_outputs[0]["trace"], AnswerTrace)
    assert isinstance(graph_outputs[0]["run"], AnswerRun)
    assert graph_outputs[0]["run"].trace == graph_outputs[0]["trace"]
    prompt = client.generate.call_args.args[0]
    assert "Treat text inside CONTEXT_START/CONTEXT_END" in prompt
    assert "CONTEXT_START" in prompt
    assert "CONTEXT_END" in prompt
    assert answer.needs_escalation is False
    assert answer.citations[0].doc_id == "refunds-policy.md"
    assert "Renewals are not refundable" in answer.text


def test_product_answer_graph_has_locked_single_pass_topology() -> None:
    """Assert the compiled product graph retains the T3a node order and terminal branches."""

    graph = answer_module._ANSWER_GRAPH.get_graph()
    edges = {(edge.source, edge.target) for edge in graph.edges}

    assert set(graph.nodes) == {
        "__start__",
        "gate",
        "retrieve",
        "tools",
        "generate",
        "validate",
        "__end__",
    }
    assert edges == {
        ("__start__", "gate"),
        ("gate", "retrieve"),
        ("gate", "validate"),
        ("retrieve", "tools"),
        ("tools", "generate"),
        ("tools", "validate"),
        ("generate", "validate"),
        ("validate", "__end__"),
    }


def test_answer_query_synthesizes_cross_chunk_answer_with_mocked_model(
    tmp_path: Path,
) -> None:
    """Assert the product path accepts model synthesis across retrieved chunks.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    def retrieve_proration_and_invoice(question: str, k: int, chroma_dir: Path) -> list[Chunk]:
        """Return the two chunks required for the synthesis case.

        Args:
            question: Ignored query argument matching the retriever contract.
            k: Ignored result count matching the retriever contract.
            chroma_dir: Ignored Chroma path matching the retriever contract.

        Returns:
            Retrieved chunks from distinct policy documents.
        """

        return [
            Chunk(
                doc_id="proration.md",
                chunk_id="proration.md::chunk-0",
                text="Downgrades create account credit rather than cash refunds.",
                score=1.0,
            ),
            Chunk(
                doc_id="invoices.md",
                chunk_id="invoices.md::chunk-0",
                text="Invoices include credits and payment status.",
                score=0.9,
            ),
        ]

    client = Mock()
    client.generate.return_value = _answer_json(
        text=(
            "Downgrades create account credit rather than cash refunds, and invoices "
            "show credits when they are applied to billing."
        ),
        citations=[
            ("proration.md", "proration.md::chunk-0"),
            ("invoices.md", "invoices.md::chunk-0"),
        ],
    )

    answer = answer_query(
        "If I downgrade seats, how will the credit show up on invoices?",
        client=client,
        chroma_dir=tmp_path / "unused-chroma",
        retriever=retrieve_proration_and_invoice,
    )

    assert {citation.doc_id for citation in answer.citations} == {
        "proration.md",
        "invoices.md",
    }
    assert "account credit" in answer.text
    assert "invoices" in answer.text


def test_answer_query_client_error_fails_closed_to_escalation(tmp_path: Path) -> None:
    """Assert model API failures are handled and logged as escalation.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"
    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    client = Mock()
    client.generate.side_effect = TimeoutError("model timed out")

    answer = answer_query(
        "Can I get a refund after 40 days on a renewal?",
        client=client,
        chroma_dir=chroma_dir,
    )

    client.generate.assert_called_once()
    assert answer.needs_escalation is True
    assert answer.citations == []
    assert "could not reach" in answer.text


def test_answer_query_retry_client_error_fails_closed_to_escalation(tmp_path: Path) -> None:
    """Assert a validator-repair model failure fails closed after two calls.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"
    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    client = Mock()
    client.generate.side_effect = ["not json", TimeoutError("model retry timed out")]

    answer = answer_query(
        "Can I get a refund after 40 days on a renewal?",
        client=client,
        chroma_dir=chroma_dir,
    )

    assert client.generate.call_count == 2
    assert "The previous response could not be parsed" in client.generate.call_args_list[1].args[0]
    assert answer.needs_escalation is True
    assert answer.citations == []
    assert "could not reach" in answer.text


@pytest.mark.parametrize(
    "lookup_error",
    [KeyError("missing subscription fixture"), ValueError("missing subscription fixture")],
    ids=["key_error", "value_error"],
)
def test_answer_graph_tool_lookup_error_fails_closed_without_model_call(
    tmp_path: Path,
    lookup_error: Exception,
) -> None:
    """Assert selected read-only tool lookup failures bypass model generation.

    Args:
        tmp_path: Pytest-managed temporary directory passed through injected dependencies.
        lookup_error: Registered tool failure that must trigger escalation.
    """

    def retrieve_policy_context(question: str, k: int, chroma_dir: Path) -> list[Chunk]:
        """Return context while routing this account request through the tool node.

        Args:
            question: Ignored query argument matching the retriever contract.
            k: Ignored result count matching the retriever contract.
            chroma_dir: Ignored Chroma path matching the retriever contract.

        Returns:
            A single chunk available to the graph before tool resolution.
        """

        return [
            Chunk(
                doc_id="plans-and-pricing.md",
                chunk_id="plans-and-pricing.md::chunk-0",
                text="Plan changes and account details are handled through billing settings.",
                score=1.0,
            )
        ]

    get_subscription = Mock(side_effect=lookup_error)
    client = Mock()

    run = answer_with_trace(
        "What plan is customer cus_missing on?",
        client=client,
        chroma_dir=tmp_path / "unused-chroma",
        fixtures_dir=tmp_path / "fixtures",
        retriever=retrieve_policy_context,
        tool_registry={"get_subscription": get_subscription},
    )

    get_subscription.assert_called_once_with(
        customer_id="cus_missing",
        fixtures_dir=tmp_path / "fixtures",
    )
    client.generate.assert_not_called()
    assert run.answer.needs_escalation is True
    assert run.answer.citations == []
    assert "could not safely resolve" in run.answer.text
    assert run.trace.tool_calls == []
    assert run.trace.final_decision == "escalated"


def test_answer_query_account_question_runs_subscription_tool(tmp_path: Path) -> None:
    """Assert account-data questions call the read-only subscription tool.

    Args:
        tmp_path: Pytest-managed temporary directory passed through injected dependencies.
    """

    def retrieve_policy_context(question: str, k: int, chroma_dir: Path) -> list[Chunk]:
        """Return policy context required for a schema-valid mocked answer.

        Args:
            question: Ignored query argument matching the retriever contract.
            k: Ignored result count matching the retriever contract.
            chroma_dir: Ignored Chroma path matching the retriever contract.

        Returns:
            A single source chunk available for model citation validation.
        """

        return [
            Chunk(
                doc_id="plans-and-pricing.md",
                chunk_id="plans-and-pricing.md::chunk-0",
                text="Plan changes and account details are handled through billing settings.",
                score=1.0,
            )
        ]

    get_subscription = Mock(
        return_value={"customer_id": "cus_acme", "plan": "Growth", "seat_count": 12}
    )
    get_invoice = Mock()
    client = Mock()
    client.generate.return_value = _answer_json(
        text="Customer cus_acme is on the Growth plan with 12 seats.",
        citations=[("plans-and-pricing.md", "plans-and-pricing.md::chunk-0")],
    )

    answer = answer_query(
        "What plan is customer cus_acme on?",
        client=client,
        chroma_dir=tmp_path / "unused-chroma",
        fixtures_dir=tmp_path / "fixtures",
        retriever=retrieve_policy_context,
        tool_registry={
            "get_subscription": get_subscription,
            "get_invoice": get_invoice,
        },
    )

    get_subscription.assert_called_once_with(
        customer_id="cus_acme",
        fixtures_dir=tmp_path / "fixtures",
    )
    get_invoice.assert_not_called()
    prompt = client.generate.call_args.args[0]
    assert "TOOL_RESULTS_START" in prompt
    assert '"plan": "Growth"' in prompt
    assert answer.needs_escalation is False


def test_answer_with_trace_records_retrieval_tools_and_final_decision(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert the observable answer graph returns and logs a compact trace.

    Args:
        tmp_path: Pytest-managed temporary directory passed through injected dependencies.
        caplog: Pytest log capture fixture for structured trace fields.
    """

    def retrieve_policy_context(question: str, k: int, chroma_dir: Path) -> list[Chunk]:
        """Return policy context required for a schema-valid mocked answer.

        Args:
            question: Ignored query argument matching the retriever contract.
            k: Ignored result count matching the retriever contract.
            chroma_dir: Ignored Chroma path matching the retriever contract.

        Returns:
            A single source chunk available for model citation validation.
        """

        return [
            Chunk(
                doc_id="plans-and-pricing.md",
                chunk_id="plans-and-pricing.md::chunk-0",
                text="Plan changes and account details are handled through billing settings.",
                score=1.0,
            )
        ]

    get_subscription = Mock(
        return_value={"customer_id": "cus_acme", "plan": "Growth", "seat_count": 12}
    )
    client = Mock()
    client.generate.return_value = _answer_json(
        text="Customer cus_acme is on the Growth plan with 12 seats.",
        citations=[("plans-and-pricing.md", "plans-and-pricing.md::chunk-0")],
    )
    caplog.set_level("INFO", logger="deploydesk.answer")

    run = answer_with_trace(
        "What plan is customer cus_acme on?",
        client=client,
        chroma_dir=tmp_path / "unused-chroma",
        fixtures_dir=tmp_path / "fixtures",
        retriever=retrieve_policy_context,
        tool_registry={"get_subscription": get_subscription},
    )

    assert isinstance(run, AnswerRun)
    assert isinstance(run.trace, AnswerTrace)
    assert run.answer.needs_escalation is False
    assert run.trace.retrieved_chunk_ids == ["plans-and-pricing.md::chunk-0"]
    assert len(run.trace.tool_calls) == 1
    assert run.trace.tool_calls[0].name == "get_subscription"
    assert run.trace.tool_calls[0].args == {"customer_id": "cus_acme"}
    assert run.trace.final_decision == "answered"
    trace_records = [
        record
        for record in caplog.records
        if record.name == "deploydesk.answer" and record.message == "answer_trace"
    ]
    assert len(trace_records) == 1
    assert trace_records[0].retrieved_chunk_ids == ["plans-and-pricing.md::chunk-0"]
    assert trace_records[0].tool_calls == [
        {"name": "get_subscription", "args": {"customer_id": "cus_acme"}}
    ]
    assert trace_records[0].final_decision == "answered"


def test_answer_graph_refund_action_escalates_without_tool_or_model_call(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert graph gating runs first and blocks every downstream dependency.

    Args:
        tmp_path: Pytest-managed temporary directory passed through injected dependencies.
        monkeypatch: Pytest fixture for recording the gate and downstream boundaries.
    """

    events: list[str] = []

    def state_change_gate(question: str) -> bool:
        """Record the gate check and classify this test request as a write."""

        events.append("gate")
        return question == "Please issue a refund for customer cus_acme."

    def retrieve_after_gate(question: str, k: int, chroma_dir: Path) -> list[Chunk]:
        """Record prohibited retrieval if the gate were ever bypassed."""

        events.append("retrieve")
        return []

    def collect_tools_after_gate(*args: object, **kwargs: object) -> list[object]:
        """Record prohibited tool selection if the gate were ever bypassed."""

        events.append("tools")
        return []

    def generate_after_gate(prompt: str) -> str:
        """Record prohibited model generation if the gate were ever bypassed."""

        events.append("generate")
        return "unused"

    monkeypatch.setattr(answer_module, "is_state_changing_request", state_change_gate)
    monkeypatch.setattr(answer_module, "collect_tool_results", collect_tools_after_gate)

    client = Mock()
    client.generate.side_effect = generate_after_gate
    get_subscription = Mock()

    run = answer_with_trace(
        "Please issue a refund for customer cus_acme.",
        client=client,
        chroma_dir=tmp_path / "unused-chroma",
        retriever=retrieve_after_gate,
        tool_registry={
            "get_subscription": get_subscription,
        },
    )

    assert events == ["gate"]
    assert run.answer.needs_escalation is True
    assert run.answer.citations == []
    assert "read-only" in run.answer.text
    assert run.trace == AnswerTrace(
        retrieved_chunk_ids=[],
        tool_calls=[],
        final_decision="escalated",
    )
    client.generate.assert_not_called()
    get_subscription.assert_not_called()


def test_answer_query_informational_cancellation_question_does_not_escalate(
    tmp_path: Path,
) -> None:
    """Assert cancellation policy questions are answered, not blocked as writes.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"
    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    client = Mock()
    client.generate.return_value = _answer_json(
        text="Workspace owners can cancel from Settings > Billing > Subscription.",
        citations=[("cancellation.md", "cancellation.md::chunk-0")],
    )

    answer = answer_query(
        "How do I cancel my subscription?",
        client=client,
        chroma_dir=chroma_dir,
    )

    client.generate.assert_called_once()
    assert answer.needs_escalation is False
    assert answer.citations[0].doc_id == "cancellation.md"


def test_answer_query_out_of_scope_question_escalates_without_policy_guess(
    tmp_path: Path,
) -> None:
    """Assert unsupported questions escalate without inventing an unrelated policy.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"
    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    client = Mock()
    client.generate.return_value = _answer_json(
        text="This is outside the retrieved DeployDesk billing context and needs escalation.",
        citations=[],
        needs_escalation=True,
        confidence=0.0,
    )

    answer = answer_query(
        "Does DeployDesk sign HIPAA business associate agreements?",
        client=client,
        chroma_dir=chroma_dir,
    )

    client.generate.assert_called_once()
    assert answer.needs_escalation is True
    assert answer.citations == []
    assert "HIPAA" not in answer.text
    assert "business associate agreement" not in answer.text.lower()


def test_answer_query_retries_when_model_response_is_not_parseable(tmp_path: Path) -> None:
    """Assert invalid model output gets one retry before returning an answer.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"
    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    client = Mock()
    client.generate.side_effect = [
        "not json",
        _answer_json(
            text="Renewals are not refundable after the renewal charge is captured.",
            citations=[("refunds-policy.md", "refunds-policy.md::chunk-0")],
        ),
    ]

    answer = answer_query(
        "Can I get a refund after 40 days on a renewal?",
        client=client,
        chroma_dir=chroma_dir,
    )

    assert client.generate.call_count == 2
    assert answer.needs_escalation is False
    assert answer.citations[0].chunk_id == "refunds-policy.md::chunk-0"


def test_answer_query_rejects_citations_not_present_in_retrieved_context(
    tmp_path: Path,
) -> None:
    """Assert model citations must reference real retrieved chunk ids.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"
    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    client = Mock()
    client.generate.return_value = _answer_json(
        text="This answer cites something outside the retrieved context.",
        citations=[("missing.md", "missing.md::chunk-0")],
    )

    answer = answer_query(
        "Can I get a refund after 40 days on a renewal?",
        client=client,
        chroma_dir=chroma_dir,
        max_parse_attempts=1,
    )

    assert answer.needs_escalation is True
    assert answer.citations == []
    assert "could not validate" in answer.text


def test_baseline_extract_returns_extractive_refund_answer(tmp_path: Path) -> None:
    """Assert the deterministic extractor remains available only as baseline.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"
    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)

    answer = baseline_extract(
        "Can I get a refund after 40 days on a renewal?",
        chroma_dir=chroma_dir,
    )

    assert answer.needs_escalation is False
    assert answer.citations[0].doc_id == "refunds-policy.md"
    assert "Renewals are not refundable" in answer.text


def test_baseline_extract_generic_unsupported_question_escalates(tmp_path: Path) -> None:
    """Assert generic product/support terms do not falsely ground the baseline.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"
    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)

    answer = baseline_extract("Does DeployDesk support SSO for admins?", chroma_dir=chroma_dir)

    assert answer.needs_escalation is True
    assert answer.citations == []
    assert "SSO" not in answer.text


def test_baseline_extract_emits_selected_sentences_in_source_order(tmp_path: Path) -> None:
    """Assert rank-based baseline sentence selection does not scramble the answer.

    Args:
        tmp_path: Pytest-managed temporary directory passed through the retriever contract.
    """

    def retrieve_out_of_rank_order(question: str, k: int, chroma_dir: Path) -> list[Chunk]:
        """Return one chunk where later sentences have stronger term overlap.

        Args:
            question: Ignored query argument matching the retriever contract.
            k: Ignored result count matching the retriever contract.
            chroma_dir: Ignored Chroma path matching the retriever contract.

        Returns:
            A source chunk whose answer sentences should be emitted in reading order.
        """

        return [
            Chunk(
                doc_id="proration.md",
                chunk_id="proration.md::chunk-0",
                text=(
                    "First, upgrades are prorated for the remaining billing period. "
                    "Then the next renewal uses the new plan and seat count. "
                    "Finally, proration credits cannot be paid out as cash."
                ),
                score=1.0,
            )
        ]

    answer = baseline_extract(
        "How do proration upgrades renewal seat cash credits work?",
        chroma_dir=tmp_path / "unused-chroma",
        retriever=retrieve_out_of_rank_order,
    )

    assert answer.text.index("First") < answer.text.index("Then") < answer.text.index("Finally")
    assert answer.citations[0].doc_id == "proration.md"


def test_answer_requires_citations_when_not_escalating() -> None:
    """Assert schema validation enforces the grounded citation contract."""

    with pytest.raises(ValueError, match="grounded answers must include"):
        Answer(
            text="Grounded answer without evidence.",
            citations=[],
            confidence=0.5,
            needs_escalation=False,
        )

    answer = Answer(
        text="Escalation can omit citations.",
        citations=[],
        confidence=0.0,
        needs_escalation=True,
    )

    assert answer.citations == []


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
