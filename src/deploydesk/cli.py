"""Command-line entrypoint for support answers and for approving account changes.

The CLI is intentionally thin: it delegates answering to ``answer_with_trace``,
then renders the answer, citations, and compact execution trace for local
inspection.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO
from uuid import UUID

from deploydesk.answer import Retriever, answer_with_trace, baseline_extract, terminates_at_gate
from deploydesk.config import DEFAULT_RETRIEVE_K, configured_answerer_llm_settings, load_local_env
from deploydesk.ingest import DEFAULT_CHROMA_DIR
from deploydesk.llm import LLMClient, build_llm_client
from deploydesk.proposals import ProposalGovernanceStore, ProposalNotFoundError, ProposalStore
from deploydesk.retrieve import Chunk, retrieval_step, retrieve
from deploydesk.schema import AnswerRun, AnswerTrace, Proposal, TraceToolCall
from deploydesk.tools import READ_ONLY_TOOLS, ToolRegistry


def main(
    argv: Sequence[str] | None = None,
    *,
    client: LLMClient | None = None,
    retriever: Retriever = retrieve,
    tool_registry: ToolRegistry = READ_ONLY_TOOLS,
    proposal_store: ProposalStore | None = None,
    governance_store: ProposalGovernanceStore | None = None,
    output: TextIO | None = None,
    error: TextIO | None = None,
) -> int:
    """Run the support-loop CLI.

    Args:
        argv: Command-line arguments excluding the executable name.
        client: Optional injected LLM client for tests or alternate runtimes.
        retriever: Retrieval dependency used by the answer loop.
        tool_registry: Read-only tool implementations keyed by allowlisted name.
        proposal_store: Optional store for pending proposals, for answer tests or
            alternate runtimes.
        governance_store: Optional store for approving, rejecting, and reading
            history, for operator commands or alternate runtimes.
        output: Stream for customer-facing output.
        error: Stream for errors and setup guidance.

    Returns:
        Process-style exit code: ``0`` on success; ``1`` for a ValueError, such as an invalid
        setting or an unknown ticket request; and ``2`` for a RuntimeError, such as a ticket
        request that PostgreSQL couldn't save. Invalid arguments exit with ``2`` through argparse.
    """

    load_local_env()
    parsed = _parse_args(argv)
    out = output or sys.stdout
    err = error or sys.stderr
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")

    try:
        if parsed.approve is not None:
            proposal = (governance_store or _default_governance_store()).approve(
                parsed.approve,
                actor=parsed.actor,
            )
            _print_proposal_transition(proposal, out)
            return 0
        if parsed.reject is not None:
            proposal = (governance_store or _default_governance_store()).reject(
                parsed.reject,
                actor=parsed.actor,
            )
            _print_proposal_transition(proposal, out)
            return 0
        if parsed.baseline:
            run = _baseline_run(
                parsed.question,
                k=parsed.k,
                chroma_dir=parsed.chroma_dir,
                retriever=retriever,
            )
        else:
            # why: Every gate-terminal request finishes before generation, so local model secrets are unnecessary.
            if client is not None:
                llm_client = client
            elif terminates_at_gate(parsed.question):
                llm_client = None
            else:
                llm_client = _build_llm_client(parsed.model)
            run = answer_with_trace(
                parsed.question,
                client=llm_client,
                k=parsed.k,
                chroma_dir=parsed.chroma_dir,
                retriever=retriever,
                tool_registry=tool_registry,
                proposal_store=proposal_store,
            )
    except RuntimeError as exc:
        print(str(exc), file=err)
        return 2
    except ProposalNotFoundError as exc:
        print(str(exc), file=err)
        return 1
    except ValueError as exc:
        print(str(exc), file=err)
        return 1

    _print_run(run, out)
    return 0


def _positive_int(value: str) -> int:
    """Return the text after `--k` as an integer. Raises ArgumentTypeError unless it is positive."""

    message = "must be a positive integer"
    try:
        limit = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(message) from exc
    if limit <= 0:
        raise argparse.ArgumentTypeError(message)
    return limit


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Answer a DeployDesk billing support question.")
    parser.add_argument("question", nargs="?", help="Support question to answer.")
    parser.add_argument(
        "--chroma-dir",
        type=Path,
        default=DEFAULT_CHROMA_DIR,
        help="Path to the ingested local Chroma directory.",
    )
    parser.add_argument(
        "--k",
        type=_positive_int,
        default=DEFAULT_RETRIEVE_K,
        help="Maximum number of chunks to retrieve. Must be a positive integer (default: %(default)s).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model id. Defaults to DEPLOYDESK_LLM_MODEL.",
    )
    parser.add_argument(
        "--baseline",
        action="store_true",
        help="Use the labeled deterministic baseline instead of the LLM product path.",
    )
    decision = parser.add_mutually_exclusive_group()
    decision.add_argument(
        "--approve",
        type=UUID,
        metavar="PROPOSAL_ID",
        help="Approve one ticket request and create its ticket, at most once.",
    )
    decision.add_argument(
        "--reject",
        type=UUID,
        metavar="PROPOSAL_ID",
        help="Reject one ticket request, so its ticket is never created.",
    )
    parser.add_argument(
        "--actor",
        help="Billing specialist identifier stored in the approval or rejection audit event.",
    )
    parsed = parser.parse_args(argv)
    has_decision = parsed.approve is not None or parsed.reject is not None
    if has_decision and parsed.question is not None:
        parser.error("a support question cannot be combined with --approve or --reject")
    if has_decision and parsed.baseline:
        parser.error("--baseline cannot be combined with --approve or --reject")
    if has_decision and parsed.actor is None:
        parser.error("--actor is required with --approve or --reject")
    if not has_decision and parsed.question is None:
        parser.error("a support question is required unless --approve or --reject is used")
    if not has_decision and parsed.actor is not None:
        parser.error("--actor is only valid with --approve or --reject")
    return parsed


def _default_governance_store() -> ProposalGovernanceStore:
    """Create the PostgreSQL approval store, opened only when an operator command runs."""

    from deploydesk.proposals import PostgresProposalStore

    return PostgresProposalStore()


def _build_llm_client(model: str | None) -> LLMClient:
    """Build the configured answerer client or give the offline fallback command.

    Args:
        model: Optional CLI model id that overrides the environment value.

    Returns:
        One configured provider client.

    Raises:
        RuntimeError: If the live model settings cannot build a client.
    """

    try:
        return build_llm_client(configured_answerer_llm_settings(model_override=model))
    except ValueError as exc:
        raise RuntimeError(f"{exc}. Use --baseline for an offline extractor smoke run.") from exc


def _baseline_run(
    question: str,
    *,
    k: int,
    chroma_dir: Path,
    retriever: Retriever,
) -> AnswerRun:
    chunks = retriever(question, k, chroma_dir)

    def replay_retrieval(_question: str, _k: int, _chroma_dir: Path) -> list[Chunk]:
        return chunks

    answer = baseline_extract(
        question,
        k=k,
        chroma_dir=chroma_dir,
        retriever=replay_retrieval,
    )
    return AnswerRun(
        answer=answer,
        trace=AnswerTrace(
            retrieved_chunk_ids=[chunk.chunk_id for chunk in chunks],
            retrieval_steps=[retrieval_step(question, chunks)],
            tool_calls=[],
            final_decision="escalated" if answer.needs_escalation else "answered",
        ),
    )


def _print_run(run: AnswerRun, output: TextIO) -> None:
    print(run.answer.text, file=output)
    print("", file=output)
    print("Citations:", file=output)
    if run.answer.citations:
        for citation in run.answer.citations:
            print(f"- {citation.doc_id}#{citation.chunk_id}", file=output)
    else:
        print("- none", file=output)
    if run.answer.proposal_id is not None:
        print(f"Proposal: {run.answer.proposal_id}", file=output)
    print("", file=output)
    print(_format_trace_line(run), file=output)


def _print_proposal_transition(proposal: Proposal, output: TextIO) -> None:
    """Render a concise lifecycle result for an approved or rejected proposal."""

    print(f"Proposal: {proposal.id}", file=output)
    print(f"Status: {proposal.status}", file=output)


def _format_trace_line(run: AnswerRun) -> str:
    retrieved = ", ".join(run.trace.retrieved_chunk_ids) or "none"
    tools = ", ".join(_format_tool_call(tool_call) for tool_call in run.trace.tool_calls) or "none"
    deficiency = run.trace.deficiency.kind if run.trace.deficiency is not None else "none"
    return (
        f"Trace: retrieved=[{retrieved}] tools=[{tools}] "
        f"iterations={run.trace.act_observe_iterations} "
        f"decision={run.trace.final_decision} deficiency={deficiency}"
    )


def _format_tool_call(tool_call: TraceToolCall) -> str:
    rendered_args = ", ".join(
        f"{key}={value}" for key, value in sorted(tool_call.args.items())
    )
    return f"{tool_call.name}({rendered_args})" if rendered_args else f"{tool_call.name}()"


if __name__ == "__main__":
    raise SystemExit(main())
