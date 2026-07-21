"""Thin FastAPI surface for the DeployDesk support loop.

The HTTP layer owns transport concerns only: request validation, dependency
wiring, and store readiness. Product behavior remains in ``answer_with_trace`` so
CLI and HTTP callers share the same fail-closed escalation gate.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from deploydesk.answer import Retriever, answer_with_trace, terminates_at_gate
from deploydesk.auth import require_api_key
from deploydesk.config import (
    VectorStoreName,
    configured_database_url,
    configured_llm_api_key,
    configured_llm_model,
    configured_retrieve_k,
    configured_vector_store,
    load_local_env,
)
from deploydesk.embeddings import configured_embedder
from deploydesk.ingest import DEFAULT_CHROMA_DIR
from deploydesk.llm import AnthropicLLMClient, LLMClient
from deploydesk.obs import log_request_trace
from deploydesk.proposals import PostgresProposalStore, ProposalPersistenceError, ProposalStore
from deploydesk.retrieval.chroma_store import ChromaVectorStore
from deploydesk.retrieval.pgvector_store import PgvectorVectorStore
from deploydesk.retrieval.store import StoreNotIngestedError, VectorStore
from deploydesk.retrieve import retrieve
from deploydesk.schema import Answer
from deploydesk.tools import READ_ONLY_TOOLS, ToolRegistry

logger = logging.getLogger(__name__)

app = FastAPI(title="DeployDesk", version="0.1.0")


class QueryRequest(BaseModel):
    """HTTP request body for a support question.

    Attributes:
        question: Customer or agent support question to answer.
    """

    question: str = Field(min_length=1)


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


def get_llm_client() -> LLMClient:
    """Build the configured LLM client for HTTP requests.

    Returns:
        Anthropic-backed LLM client configured through environment variables.

    Raises:
        HTTPException: If the model or client dependency is not configured.
    """

    load_local_env()
    try:
        model = configured_llm_model()
        api_key = configured_llm_api_key()
    except ValueError as exc:
        logger.info(
            "http_query_unavailable",
            extra={"reason": _llm_config_reason(str(exc))},
        )
        raise HTTPException(
            status_code=503,
            detail=(
                "DEPLOYDESK_LLM_MODEL and LLM_API_KEY, or legacy ANTHROPIC_API_KEY, "
                "are required for /query before serving live traffic"
            ),
        ) from exc
    try:
        return AnthropicLLMClient(model=model, api_key=api_key)
    except RuntimeError as exc:
        logger.info(
            "http_query_unavailable",
            extra={"reason": "llm_client_unavailable", "error_type": type(exc).__name__},
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def get_llm_client_factory() -> Callable[[], LLMClient]:
    """Return deferred LLM construction for a request that actually needs generation.

    Returns:
        Callable that validates model configuration and builds the configured
        client only after the write and blank gates are known not to apply.
    """

    return get_llm_client


def get_retriever() -> Retriever:
    """Return the retrieval dependency used by the HTTP answer route."""

    return retrieve


def get_tool_registry() -> ToolRegistry:
    """Return the read-only tool registry used by the HTTP answer route."""

    return READ_ONLY_TOOLS


def get_proposal_store() -> ProposalStore:
    """Return the deferred PostgreSQL proposal store for HTTP write intent.

    Returns:
        Store that resolves ``DATABASE_URL`` only if the answer graph receives a
        state-changing request.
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
        logger.info(
            "http_query_unavailable",
            extra={"reason": "invalid_retrieve_k"},
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def get_health_checker() -> Callable[[], HealthResponse]:
    """Return the selected-store readiness checker for dependency overrides."""

    return check_store_health


@app.post("/query", response_model=Answer, dependencies=[Depends(require_api_key)])
def post_query(
    request: QueryRequest,
    client_factory: Annotated[Callable[[], LLMClient], Depends(get_llm_client_factory)],
    retriever: Annotated[Retriever, Depends(get_retriever)],
    tool_registry: Annotated[ToolRegistry, Depends(get_tool_registry)],
    proposal_store: Annotated[ProposalStore, Depends(get_proposal_store)],
    chroma_dir: Annotated[Path, Depends(get_chroma_dir)],
    k: Annotated[int, Depends(get_retrieve_k)],
) -> Answer:
    """Answer a support question over HTTP through the same loop as the CLI.

    Args:
        request: Validated HTTP request body.
        client_factory: Deferred LLM construction dependency for requests that
            need model generation.
        retriever: Retrieval dependency.
        tool_registry: Read-only tool registry dependency.
        proposal_store: Deferred persisted-proposal dependency for write intent.
        chroma_dir: Chroma directory passed through for the Chroma adapter.
        k: Maximum number of retrieved chunks to include as context.

    Returns:
        Schema-valid grounded answer or fail-closed escalation.

    Raises:
        HTTPException: If configured retrieval or generation dependencies fail.
    """

    try:
        started = time.perf_counter()
        # why: Writes and blank input finish at the graph gate, so model configuration is unnecessary.
        client = (
            None
            if terminates_at_gate(request.question)
            else client_factory()
        )
        run = answer_with_trace(
            request.question,
            client=client,
            k=k,
            chroma_dir=chroma_dir,
            retriever=retriever,
            tool_registry=tool_registry,
            proposal_store=proposal_store,
        )
        log_request_trace(
            query=request.question,
            run=run,
            latency_ms=(time.perf_counter() - started) * 1000,
        )
        return run.answer
    except (ProposalPersistenceError, ValueError) as exc:
        logger.info(
            "http_query_unavailable",
            extra={"reason": "answer_dependency_failed", "error_type": type(exc).__name__},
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
        logger.info(
            "http_health_degraded",
            extra={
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

    try:
        vector_store_name = configured_vector_store()
        # why: A local-mode store is not ready if a later cache-only query cannot load its model.
        embedder = configured_embedder()
        _store_for_health(vector_store_name).query([0.0] * embedder.dimension, 1)
    except Exception as exc:
        logger.info(
            "http_health_probe_failed",
            extra={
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
    return ChromaVectorStore(DEFAULT_CHROMA_DIR)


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
