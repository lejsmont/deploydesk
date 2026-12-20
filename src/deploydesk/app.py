"""Thin FastAPI layer over the DeployDesk support loop.

The HTTP layer handles transport only: request validation, dependency wiring, and store
readiness. Product behavior stays in ``answer_with_trace``, so CLI and HTTP callers share
the same gate that stops a request rather than guessing.
"""

from __future__ import annotations

import hashlib
import logging
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from deploydesk import prompting
from deploydesk.answer import Retriever, answer_with_trace, terminates_at_gate
from deploydesk.auth import require_api_key
from deploydesk.chunk_summary_file import DEFAULT_CHUNK_SUMMARIES_PATH
from deploydesk.config import (
    LLMSettings,
    TicketRequestStoreName,
    VectorStoreName,
    configured_answerer_llm_provider,
    configured_answerer_llm_settings,
    configured_database_url,
    configured_embedding_mode,
    configured_question_max_chars,
    configured_retrieve_k,
    configured_reviewer_llm_settings,
    configured_ticket_request_store,
    configured_vector_store,
    load_local_env,
)
from deploydesk.data_version import verified_data_version
from deploydesk.embeddings import configured_embedder, configured_embedding_model
from deploydesk.ingest import DEFAULT_CHROMA_DIR, read_index_load_record
from deploydesk.llm import LLMClient, build_llm_client
from deploydesk.obs import configure_service_logging, log_request_trace
from deploydesk.proposals import (
    OPERATOR_ID_PATTERN,
    PostgresProposalStore,
    ProposalGovernanceStore,
    ProposalLifecycleError,
    ProposalNotFoundError,
    ProposalPersistenceError,
    ProposalStore,
    RunOnlyProposalStore,
)
from deploydesk.query_stream import QueryRunMetadata, QueryStreamResponse
from deploydesk.retrieval.chroma_store import ChromaVectorStore
from deploydesk.retrieval.pgvector_store import PgvectorVectorStore
from deploydesk.retrieval.store import StoreNotIngestedError, VectorStore
from deploydesk.retrieve import retrieve
from deploydesk.schema import Answer, AnswerRun, Proposal, ProposalDetail
from deploydesk.step_events import StepEventListener
from deploydesk.tools import READ_ONLY_TOOLS, ToolRegistry

logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Load ``.env``, set up logging, then do the first-time work before the service listens.

    The first-time work loads the search model, queries the index once, and imports the answer
    model's library. A failure there logs a warning, and the service starts anyway: `/health`
    still decides when it is ready.
    """

    # why: The /health route never loads .env itself. Loading it here gives /health the same
    # settings as /query from the first request.
    load_local_env()
    configure_service_logging()
    # why: uvicorn listens only after this function yields. So Cloud Run's startup probe passes
    # once this work is done, and neither the first /health nor the first question waits for it.
    # dev/reviews/2026-12-20-f5-cold-start.md measures what each of them used to wait.
    _check_store_health("startup_store_warmup_failed")
    _warm_answer_model_sdk()
    yield


def _warm_answer_model_sdk() -> None:
    """Import the answer model's library, so the first question doesn't wait for the import.

    Logs a warning, and returns, when the import fails.
    """
    provider = configured_answerer_llm_provider()
    # why: The setting names the module to import, so only the two known libraries are imported,
    # never another name from the environment. The client is still built for each request,
    # because each client counts its own request's model calls and tokens.
    if provider in {"anthropic", "openai"}:
        try:
            import_module(provider)
        except Exception as exc:
            logger.warning("startup_model_sdk_unavailable", extra={
                "reason": "model_sdk_import_failed", "error_type": type(exc).__name__,
            })


# why: FastAPI serves /docs, /redoc and /openapi.json by default, and they skip the
# API key. Nothing uses them.
app = FastAPI(
    title="DeployDesk", version="0.1.0", lifespan=_lifespan,
    docs_url=None, redoc_url=None, openapi_url=None,
)


class QueryRequest(BaseModel):
    """HTTP request body for a support question.

    Attributes:
        question: Customer or agent support question to answer.
    """

    question: str = Field(min_length=1)


class QueryStreamRequest(QueryRequest):
    """Request body for ``POST /query/stream``, which sends each step event as it happens.

    Attributes:
        answer_review: Whether answer review reads the checked draft. Off when missing, whatever
            ``REVIEWER_MODEL`` says.
    """

    answer_review: bool = False


class HealthResponse(BaseModel):
    """Readiness response for the HTTP service and selected vector store.

    Attributes:
        status: ``"ok"`` when the configured store can be queried, otherwise ``"degraded"``.
        ready: Whether the service should receive query traffic.
        vector_store: Configured vector-store adapter name.
        store_connected: Whether the selected vector store accepted a read query.
        detail: Optional failure detail for readiness debugging.
    """

    status: Literal["ok", "degraded"]
    ready: bool
    vector_store: VectorStoreName
    store_connected: bool
    detail: str | None = None


class ProposalDecisionRequest(BaseModel):
    """Operator input required for one proposal approval or rejection.

    Attributes:
        actor: Operator name, 1-128 characters, recorded in the audit history.
    """

    actor: str = Field(
        min_length=1,
        max_length=128,
        pattern=OPERATOR_ID_PATTERN.pattern,
    )


def get_llm_client() -> tuple[LLMClient, LLMSettings]:
    """Build the configured LLM client for HTTP requests.

    Returns:
        Provider-backed client and the exact settings used to build it.

    Raises:
        HTTPException: If the model or client dependency is not configured.
    """

    load_local_env()
    try:
        settings = configured_answerer_llm_settings()
        return build_llm_client(settings), settings
    except ValueError as exc:
        logger.warning(
            "http_query_unavailable",
            extra={"reason": _llm_config_reason(str(exc))},
        )
        raise HTTPException(
            status_code=503,
            detail=(
                "Check DEPLOYDESK_LLM_MODEL, LLM_API_KEY (or legacy ANTHROPIC_API_KEY for "
                "LLM_PROVIDER=anthropic), LLM_PROVIDER, and LLM_OUTPUT_TOKEN_PARAMETER before "
                "serving live traffic."
            ),
        ) from exc
    except RuntimeError as exc:
        logger.warning(
            "http_query_unavailable",
            extra={"reason": "llm_client_unavailable", "error_type": type(exc).__name__},
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def get_llm_client_factory() -> Callable[[], tuple[LLMClient, LLMSettings]]:
    """Return deferred LLM construction for a request that actually needs generation.

    Returns:
        Callable that validates model configuration and builds the configured
        client only after the write and blank gates are known not to apply.
        It returns the client with the settings used to build it.
    """

    return get_llm_client


def get_reviewer_client_factory() -> Callable[[], LLMClient | None]:
    """Return a function that builds the answer-review model's client when called.

    The function returns None when ``REVIEWER_MODEL`` is blank. It raises ValueError or
    RuntimeError when the settings or the client can't be used.
    """

    def build_reviewer_client() -> LLMClient | None:
        settings = configured_reviewer_llm_settings()
        return None if settings is None else build_llm_client(settings)

    return build_reviewer_client


def get_retriever() -> Retriever:
    """Return the retrieval dependency used by the HTTP answer route."""

    return retrieve


def get_tool_registry() -> ToolRegistry:
    """Return the read-only tool registry used by the HTTP answer route."""

    return READ_ONLY_TOOLS


def _http_ticket_request_store(unavailable_event: str) -> TicketRequestStoreName:
    """Return ``TICKET_REQUEST_STORE``'s value, or log the route's line and raise HTTP 503 if it
    is invalid."""

    try:
        return configured_ticket_request_store()
    except ValueError as exc:
        logger.warning(unavailable_event, extra={"reason": "invalid_ticket_request_store"})
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def get_proposal_store() -> ProposalStore:
    """Return the ticket request store that ``TICKET_REQUEST_STORE`` selects for both query routes.

    The PostgreSQL store reads ``DATABASE_URL`` only when the graph saves a ticket request.

    Raises:
        HTTPException: 503 when ``TICKET_REQUEST_STORE`` is invalid.
    """

    if _http_ticket_request_store("http_query_unavailable") == "none":
        return RunOnlyProposalStore()
    return PostgresProposalStore()


def _require_kept_ticket_requests() -> None:
    """Refuse an approval route's call when the service keeps no ticket requests.

    Raises:
        HTTPException: 404 with ``ticket_requests_not_kept`` when ``TICKET_REQUEST_STORE`` is
            ``none``; 503 when the setting is invalid.
    """

    if _http_ticket_request_store("http_proposal_unavailable") == "none":
        reason = "ticket_requests_not_kept"
        logger.info("http_proposal_refused", extra={"reason": reason})
        raise HTTPException(status_code=404, detail={"reason": reason})


def get_governance_store() -> ProposalGovernanceStore:
    """Return the PostgreSQL approval, rejection, and audit-read dependency.

    Returns:
        Governance store that resolves ``DATABASE_URL`` only for protected
        proposal-management routes.
    """

    return PostgresProposalStore()


def get_chroma_dir() -> Path:
    """Return the Chroma directory used when the Chroma adapter is selected."""

    return DEFAULT_CHROMA_DIR


def get_retrieve_k() -> int:
    """Return the retrieval context size used by the HTTP answer route."""

    load_local_env()
    try:
        return configured_retrieve_k()
    except ValueError as exc:
        logger.warning(
            "http_query_unavailable",
            extra={"reason": "invalid_retrieve_k"},
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def get_question_max_chars() -> int:
    """Return the streaming route's question length limit, or raise HTTP 503 if it is invalid."""

    load_local_env()
    try:
        return configured_question_max_chars()
    except ValueError as exc:
        logger.warning("http_query_unavailable", extra={"reason": "invalid_question_max_chars"})
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def get_health_checker() -> Callable[[], HealthResponse]:
    """Return the selected-store readiness checker for dependency overrides."""

    return check_store_health


@dataclass(frozen=True)
class _PreparedQuery:
    """Hold what both query routes prepare: the run's metadata, and the function that answers
    the question and writes the request's log line."""

    metadata: QueryRunMetadata
    run: Callable[[StepEventListener | None], AnswerRun]


def _prepare_query(
    request: QueryRequest,
    client_factory: Annotated[Callable[[], tuple[LLMClient, LLMSettings]], Depends(get_llm_client_factory)],
    retriever: Annotated[Retriever, Depends(get_retriever)],
    tool_registry: Annotated[ToolRegistry, Depends(get_tool_registry)],
    proposal_store: Annotated[ProposalStore, Depends(get_proposal_store)],
    chroma_dir: Annotated[Path, Depends(get_chroma_dir)],
    k: Annotated[int, Depends(get_retrieve_k)],
) -> _PreparedQuery:
    """Prepare a ``POST /query`` request. Answer review follows ``REVIEWER_MODEL``, as before."""

    return _build_query(request.question, client_factory, retriever, tool_registry, proposal_store, chroma_dir, k)


def _refused_query(reason: str) -> HTTPException:
    """Log the reason, and return the HTTP error for a request the service won't run as asked."""

    logger.info("http_query_refused", extra={"reason": reason})
    # why: The body is well formed, but the service won't run it as asked. The reason word tells
    # the gateway which refusal it got.
    return HTTPException(status_code=422, detail={"reason": reason})


def _check_stream_request(
    request: QueryStreamRequest,
    max_chars: Annotated[int, Depends(get_question_max_chars)],
    reviewer_client_factory: Annotated[Callable[[], LLMClient | None], Depends(get_reviewer_client_factory)],
) -> tuple[str, LLMClient | None]:
    """Check the question's length, and build the answer-review model's client if asked, before
    the run is prepared.

    Returns:
        The question, and the answer-review model's client, or None when answer review is off.

    Raises:
        HTTPException: 422 with ``question_too_long`` or ``answer_review_not_configured``; 503 with
            ``answer_review_unavailable`` when its settings or client fail.
    """

    if len(request.question) > max_chars:
        raise _refused_query("question_too_long")
    if not request.answer_review:
        return request.question, None
    try:
        reviewer_client = reviewer_client_factory()
    except (ValueError, RuntimeError) as exc:
        logger.warning(
            "http_query_unavailable",
            extra={"reason": "answer_review_unavailable", "error_type": type(exc).__name__},
        )
        raise HTTPException(status_code=503, detail={"reason": "answer_review_unavailable"}) from exc
    if reviewer_client is None:
        raise _refused_query("answer_review_not_configured")
    return request.question, reviewer_client


def _prepare_stream_query(
    checked: Annotated[tuple[str, LLMClient | None], Depends(_check_stream_request)],
    client_factory: Annotated[Callable[[], tuple[LLMClient, LLMSettings]], Depends(get_llm_client_factory)],
    retriever: Annotated[Retriever, Depends(get_retriever)],
    tool_registry: Annotated[ToolRegistry, Depends(get_tool_registry)],
    proposal_store: Annotated[ProposalStore, Depends(get_proposal_store)],
    chroma_dir: Annotated[Path, Depends(get_chroma_dir)],
    k: Annotated[int, Depends(get_retrieve_k)],
) -> _PreparedQuery:
    """Prepare a ``POST /query/stream`` request, once its length and answer review checks pass."""

    question, reviewer_client = checked
    return _build_query(
        question, client_factory, retriever, tool_registry, proposal_store, chroma_dir, k,
        # why: No client means the caller left answer review off, so the graph must not read
        # REVIEWER_MODEL either.
        skip_answer_review=reviewer_client is None, reviewer_client=reviewer_client,
    )


def _build_query(
    question: str,
    client_factory: Callable[[], tuple[LLMClient, LLMSettings]],
    retriever: Retriever,
    tool_registry: ToolRegistry,
    proposal_store: ProposalStore,
    chroma_dir: Path,
    k: int,
    *,
    skip_answer_review: bool = False,
    reviewer_client: LLMClient | None = None,
) -> _PreparedQuery:
    """Do the work that both query routes need before their reply starts.

    Make the request id, read the prompt and data versions, and build the answer model's client
    unless the gate will end the question first.

    Returns:
        The run's metadata, and a function that answers the question, with or without a
        listener, and writes the request's log line.

    Raises:
        HTTPException: 503, when reading a setting or building the client fails.
    """

    try:
        started = time.perf_counter()
        request_id = uuid4().hex
        prompt_version = prompting.prompt_version()
        # why: A person can reload Cloud SQL while this revision runs, so each request reads the
        # load record again instead of keeping the value from startup.
        data_version = _request_data_version(chroma_dir)
        # why: Every gate-terminal request finishes before generation, so model configuration is unnecessary.
        client = None
        answer_provider = answer_model = ""
        if not terminates_at_gate(question):
            client, settings = client_factory()
            answer_provider, answer_model = settings.provider, settings.model
    except (ProposalPersistenceError, ValueError) as exc:
        _log_answer_dependency_failure(exc)
        # why: No reply has started yet, so both routes answer a failed setting the same way.
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    metadata = QueryRunMetadata(
        request_id=request_id,
        prompt_version=prompt_version,
        data_version=data_version,
        answer_provider=answer_provider,
        answer_model=answer_model,
    )

    def run(listener: StepEventListener | None) -> AnswerRun:
        try:
            result = answer_with_trace(
                question,
                client=client,
                k=k,
                chroma_dir=chroma_dir,
                retriever=retriever,
                tool_registry=tool_registry,
                proposal_store=proposal_store,
                reviewer_client=reviewer_client,
                skip_answer_review=skip_answer_review,
                listener=listener,
            )
            log_request_trace(
                query=question,
                run=result,
                # why: The log records milliseconds. Check the log reader if the unit changes.
                latency_ms=(time.perf_counter() - started) * 1000,
                request_id=metadata.request_id,
                prompt_version=metadata.prompt_version,
                data_version=metadata.data_version,
                answer_provider=metadata.answer_provider,
                answer_model=metadata.answer_model,
            )
        except (ProposalPersistenceError, ValueError) as exc:
            _log_answer_dependency_failure(exc)
            raise
        return result

    return _PreparedQuery(metadata, run)


def _log_answer_dependency_failure(exc: Exception) -> None:
    logger.warning(
        "http_query_unavailable",
        extra={"reason": "answer_dependency_failed", "error_type": type(exc).__name__},
    )


@app.post("/query", response_model=Answer, dependencies=[Depends(require_api_key)])
def post_query(
    response: Response,
    query: Annotated[_PreparedQuery, Depends(_prepare_query)],
) -> Answer:
    """Answer a support question over HTTP, in one reply after the last step.

    Args:
        response: The reply, which receives this request's ``X-Request-Id`` header.
        query: What ``_prepare_query`` made for this request.

    Returns:
        The checked answer, or a handoff. Its ``X-Request-Id`` header holds the request id of
        the request's log line.

    Raises:
        HTTPException: 503, if a setting or the ticket request store fails during the run.
    """

    try:
        run = query.run(None)
    except (ProposalPersistenceError, ValueError) as exc:
        # why: Only this route can still choose a status here. The streaming route has already
        # sent 200, and reports the same failure in its last line.
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    response.headers["X-Request-Id"] = query.metadata.request_id
    return run.answer


@app.post("/query/stream", dependencies=[Depends(require_api_key)])
def post_query_stream(query: Annotated[_PreparedQuery, Depends(_prepare_stream_query)]) -> QueryStreamResponse:
    """Answer a support question over HTTP, sending each step event as it happens.

    Args:
        query: What ``_prepare_stream_query`` made for this request.

    Returns:
        A reply of JSON lines: one for each step event, then ``run_finished`` or ``run_failed``.
        ``query_stream.py`` defines the lines.

    Raises:
        HTTPException: The checks and preparation can return 422 or 503 before any line is sent.
    """

    return QueryStreamResponse(query.metadata, query.run)


def _request_data_version(chroma_dir: Path) -> str:
    """Return verified run metadata, or an unknown version if its files or store cannot be read."""
    try:
        load_record = (
            read_index_load_record(chroma_dir) if configured_vector_store() == "chroma"
            else PgvectorVectorStore(configured_database_url()).read_load_record()
        )
        return verified_data_version(load_record)
    except Exception as exc:
        # why: Metadata cannot change an answer, including a gate response that needs no search.
        logger.warning("request_data_version_unavailable", extra={"error_type": type(exc).__name__})
        return ""


# why: FastAPI resolves a route's own dependencies in order, before the endpoint's. So on each
# approval route the key check comes first, and the refusal comes before the database store.
@app.post(
    "/proposals/{proposal_id}/approve",
    response_model=Proposal,
    dependencies=[Depends(require_api_key), Depends(_require_kept_ticket_requests)],
)
def approve_proposal(
    proposal_id: UUID,
    request: ProposalDecisionRequest,
    governance_store: Annotated[ProposalGovernanceStore, Depends(get_governance_store)],
) -> Proposal:
    """Approve one persisted proposal and execute its fixture write exactly once.

    Args:
        proposal_id: UUID returned by a prior write-intent query.
        request: Authenticated operator name recorded in the audit history.
        governance_store: PostgreSQL lifecycle and execution dependency.

    Returns:
        The executed proposal. Approving twice returns the same result and runs nothing again.

    Raises:
        HTTPException: If the proposal is unknown, terminally rejected, or its
            PostgreSQL lifecycle transaction cannot complete.
    """

    try:
        proposal = governance_store.approve(proposal_id, actor=request.actor)
    except ProposalNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proposal not found") from exc
    except ProposalLifecycleError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ProposalPersistenceError as exc:
        logger.warning(
            "http_proposal_unavailable",
            extra={"operation": "approve", "reason": "ticket_request_store_unavailable",
                   "error_type": type(exc).__name__},
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    # why: This stays at INFO, because the history table already keeps the billing specialist's
    # decision.
    logger.info(
        "proposal_approved",
        extra={"action": proposal.action, "status": proposal.status},
    )
    return proposal


@app.post(
    "/proposals/{proposal_id}/reject",
    response_model=Proposal,
    dependencies=[Depends(require_api_key), Depends(_require_kept_ticket_requests)],
)
def reject_proposal(
    proposal_id: UUID,
    request: ProposalDecisionRequest,
    governance_store: Annotated[ProposalGovernanceStore, Depends(get_governance_store)],
) -> Proposal:
    """Reject one pending proposal without invoking its fixture write.

    Args:
        proposal_id: UUID returned by a prior write-intent query.
        request: Authenticated operator name recorded in the audit history.
        governance_store: PostgreSQL lifecycle and execution dependency.

    Returns:
        The rejected proposal. Rejecting twice returns the same result.

    Raises:
        HTTPException: If the proposal is unknown, already executed, or its
            PostgreSQL lifecycle transaction cannot complete.
    """

    try:
        proposal = governance_store.reject(proposal_id, actor=request.actor)
    except ProposalNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proposal not found") from exc
    except ProposalLifecycleError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ProposalPersistenceError as exc:
        logger.warning(
            "http_proposal_unavailable",
            extra={"operation": "reject", "reason": "ticket_request_store_unavailable",
                   "error_type": type(exc).__name__},
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    # why: This stays at INFO, because the history table already keeps the billing specialist's
    # decision.
    logger.info(
        "proposal_rejected",
        extra={"action": proposal.action, "status": proposal.status},
    )
    return proposal


@app.get(
    "/proposals/{proposal_id}",
    response_model=ProposalDetail,
    dependencies=[Depends(require_api_key), Depends(_require_kept_ticket_requests)],
)
def get_proposal(
    proposal_id: UUID,
    governance_store: Annotated[ProposalGovernanceStore, Depends(get_governance_store)],
) -> ProposalDetail:
    """Return an authenticated operator view of a proposal and its audit trail.

    Args:
        proposal_id: UUID of the persisted proposal to inspect.
        governance_store: PostgreSQL lifecycle and audit-read dependency.

    Returns:
        Proposal state plus its audit events in time order.

    Raises:
        HTTPException: If the proposal is unknown or its audit records cannot be read.
    """

    try:
        return governance_store.read(proposal_id)
    except ProposalNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Proposal not found") from exc
    except ProposalPersistenceError as exc:
        logger.warning(
            "http_proposal_unavailable",
            extra={"operation": "read", "reason": "ticket_request_store_unavailable",
                   "error_type": type(exc).__name__},
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/health", response_model=HealthResponse)
def get_health(
    health_checker: Annotated[Callable[[], HealthResponse], Depends(get_health_checker)],
    response: Response,
) -> HealthResponse:
    """Return service readiness and selected vector-store connectivity.

    Args:
        health_checker: Readiness probe dependency.
        response: FastAPI response object used to set readiness status.

    Returns:
        Health response with store connectivity details.
    """

    health = health_checker()
    if not health.ready:
        response.status_code = 503
        logger.warning(
            "http_health_degraded",
            extra={
                "reason": "store_not_ready",
                "vector_store": health.vector_store,
                "store_connected": health.store_connected,
                "detail": health.detail,
            },
        )
    return health


def check_store_health() -> HealthResponse:
    """Probe the selected vector store with a minimal read query.

    Returns:
        Readiness status for the configured store.
    """

    return _check_store_health("http_health_probe_failed")


def _check_store_health(failure_event: str) -> HealthResponse:
    """Run the check that `check_store_health` describes, logging a failure as `failure_event`.

    Startup and `/health` both run it, each with its own event name.
    """
    try:
        vector_store_name = configured_vector_store()
        # why: A local-mode store is not ready if a later cache-only query cannot load its model.
        embedder = configured_embedder()
        store = _store_for_health(vector_store_name)
        if vector_store_name == "pgvector":
            _require_matching_pgvector_load(store)
        rows = store.query([0.0] * embedder.dimension, 1)
        if not rows:
            raise StoreNotIngestedError(
                f"{vector_store_name} store contains no corpus rows; run src.ingest"
            )
    except Exception as exc:
        logger.warning(
            failure_event,
            extra={
                "reason": "store_probe_failed",
                "vector_store": _safe_vector_store_name(),
                "error_type": type(exc).__name__,
                "detail": _readiness_detail(exc),
            },
        )
        return HealthResponse(
            status="degraded",
            ready=False,
            vector_store=_safe_vector_store_name(),
            store_connected=False,
            detail=_readiness_detail(exc),
        )

    return HealthResponse(
        status="ok",
        ready=True,
        vector_store=vector_store_name,
        store_connected=True,
    )


def _store_for_health(vector_store_name: VectorStoreName) -> VectorStore:
    if vector_store_name == "pgvector":
        return PgvectorVectorStore(configured_database_url())
    # why: The stand-in service points the query routes at a temporary index through this
    # override. Check the index that the routes search, not the default one.
    chroma_dir = app.dependency_overrides.get(get_chroma_dir, get_chroma_dir)()
    return ChromaVectorStore(chroma_dir)


def _require_matching_pgvector_load(store: VectorStore) -> None:
    """Require PostgreSQL chunks written with this process's embedding settings.

    Args:
        store: Selected PostgreSQL vector store.

    Raises:
        TypeError: If the selected store is not the PostgreSQL adapter.
        StoreNotIngestedError: If no completed PostgreSQL load was recorded.
        ValueError: If the loaded embedding mode, model, or local summary file differs
            from this process.
    """

    if not isinstance(store, PgvectorVectorStore):
        raise TypeError("pgvector readiness requires the PostgreSQL store adapter")
    record = store.read_load_record()
    if record is None:
        raise StoreNotIngestedError(
            "loaded pgvector store has no completed load record; run src.ingest before serving traffic"
        )
    embedding_mode = configured_embedding_mode()
    if record.embedding_mode != embedding_mode:
        raise ValueError(
            f"health probe configured embedding mode {embedding_mode!r}, but the loaded pgvector "
            f"store was written with {record.embedding_mode!r}"
        )
    embedding_model = configured_embedding_model()
    if record.embedding_model != embedding_model:
        raise ValueError(
            f"health probe configured embedding model {embedding_model!r}, but the loaded pgvector "
            f"store was written with {record.embedding_model!r}"
        )
    if embedding_mode == "local":
        expected_summary_sha256 = hashlib.sha256(
            DEFAULT_CHUNK_SUMMARIES_PATH.read_bytes()
        ).hexdigest()
        # why: Local retrieval was measured with these summary lines, so a plain or stale local
        # load must not receive traffic under the published search settings.
        if record.extra_file_sha256 != expected_summary_sha256:
            raise ValueError(
                "health probe configured local chunk summaries with SHA-256 "
                f"{expected_summary_sha256!r}, but the loaded pgvector store was written with "
                f"{record.extra_file_sha256!r}"
            )


def _safe_vector_store_name() -> VectorStoreName:
    try:
        return configured_vector_store()
    except ValueError:
        return "chroma"


def _readiness_detail(exc: Exception) -> str:
    # why: Backend connection exceptions may include DATABASE_URL credentials; expose only allowlisted messages.
    if isinstance(exc, RuntimeError | StoreNotIngestedError | ValueError):
        return str(exc)
    return type(exc).__name__


def _llm_config_reason(message: str) -> str:
    if "DEPLOYDESK_LLM_MODEL" in message:
        return "missing_llm_model"
    if "LLM_API_KEY" in message or "ANTHROPIC_API_KEY" in message:
        return "missing_llm_api_key"
    return "invalid_llm_config"
