"""Send a question's step events over HTTP as they happen, one JSON line each, then its result.

This module owns the format of those lines. `POST /query/stream` in `app.py` sends them.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import suppress
from threading import Thread
from typing import Literal

from anyio import CancelScope, to_thread
from pydantic import BaseModel, Field
from starlette.requests import ClientDisconnect
from starlette.responses import StreamingResponse
from starlette.types import Receive, Scope, Send

from deploydesk.proposals import ProposalPersistenceError
from deploydesk.schema import Answer, AnswerRun, AnswerTrace, StepEvent
from deploydesk.step_events import StepEventListener
from deploydesk.tools import DEFAULT_FIXTURES_DIR, resolve_tool_evidence

logger = logging.getLogger(__name__)


class QueryRunMetadata(BaseModel):
    """Name the request, and the prompt files, data and answer model that its run used.

    ``answer_provider`` and ``answer_model`` are ``""`` when the gate ends the question before a
    client is built, as in the request's log line.
    """

    request_id: str
    prompt_version: str
    data_version: str
    answer_provider: str
    answer_model: str


class RunFinished(QueryRunMetadata, extra="forbid"):
    """End a run that produced an answer, with what the site's player reads in a recording.

    That is the answer, the trace, and the account records that the look-ups returned. When those
    records can't be joined, ``tool_evidence`` is ``None`` and ``tool_evidence_error`` names the
    error's type.
    """

    event: Literal["run_finished"] = "run_finished"
    answer: Answer
    trace: AnswerTrace
    tool_evidence: list[dict[str, object]] | None
    tool_evidence_error: str | None = Field(default=None, exclude_if=lambda value: value is None)


class RunFailed(BaseModel, extra="forbid"):
    """End a run that raised an error, with a fixed reason and the error's type.

    The error's message stays out, because this line can reach a visitor's browser.
    """

    event: Literal["run_failed"] = "run_failed"
    request_id: str
    reason: Literal["answer_dependency_failed", "unexpected_error"]
    error_type: str


_StreamLine = StepEvent | RunFinished | RunFailed
_QueryRun = Callable[[StepEventListener | None], AnswerRun]


class QueryStreamResponse(StreamingResponse):
    """Send one run's lines, and keep the request open until the run has written its log line.

    The request stays open even after the reader has gone.
    """

    def __init__(self, metadata: QueryRunMetadata, run: _QueryRun) -> None:
        """Hold the run's metadata and the function that answers the question and logs it.

        The run starts only when the server calls the response.
        """

        self._metadata = metadata
        self._run = run
        self._terminal_sent = False
        # why: A run sends a few dozen events. With no size limit, a reader that stops reading
        # can never make the graph wait for room. Only the event loop's thread uses the queue.
        self._queue: asyncio.Queue[_StreamLine] = asyncio.Queue()
        super().__init__(
            self._lines(),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-store", "X-Request-Id": metadata.request_id},
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Start the run on its own thread, send its lines, and return once the run has ended.

        A reader that leaves before the last line is logged as ``http_stream_reader_gone``. Any
        other error while sending is raised after the run has ended.
        """

        loop = asyncio.get_running_loop()

        def enqueue(line: _StreamLine) -> None:
            loop.call_soon_threadsafe(self._queue.put_nowait, line)

        # why: The graph blocks while it calls the answer model. On a thread of its own, it
        # finishes even when Starlette cancels the task that sends the lines.
        worker = Thread(target=_run_query, args=(self._metadata, self._run, enqueue))
        worker.start()
        try:
            # why: Starlette 1.7 meets a reader that leaves in two ways. Under ASGI 2.3 it
            # cancels the sending task. Under 2.4, a send that fails raises ClientDisconnect.
            with suppress(ClientDisconnect):
                await super().__call__(scope, receive, send)
            if not self._terminal_sent:
                # why: The service's log handler prints only the message, so the fields go in it.
                logger.warning(json.dumps({
                    "event": "http_stream_reader_gone", "request_id": self._metadata.request_id,
                }))
        finally:
            # why: Cloud Run gives a request CPU only while it is open. So wait for the run and
            # its log line, even when this task is cancelled.
            with CancelScope(shield=True):
                await to_thread.run_sync(worker.join)

    async def _lines(self) -> AsyncIterator[str]:
        while True:
            line = await self._queue.get()
            yield json.dumps(line.model_dump(mode="json", by_alias=True)) + "\n"
            if isinstance(line, RunFinished | RunFailed):
                # why: Starlette asks for the next item only after sending this one, so the last
                # line has gone out.
                self._terminal_sent = True
                return


def _run_query(
    metadata: QueryRunMetadata,
    run: _QueryRun,
    enqueue: Callable[[_StreamLine], None],
) -> None:
    last_line: RunFinished | RunFailed
    try:
        result = run((metadata.request_id, enqueue))
        last_line = _finished_line(metadata, result)
    except (ValueError, ProposalPersistenceError) as exc:
        last_line = RunFailed(
            request_id=metadata.request_id,
            reason="answer_dependency_failed",
            error_type=type(exc).__name__,
        )
    except BaseException as exc:
        # why: Whatever stopped the run, the reader still gets a last line.
        last_line = RunFailed(
            request_id=metadata.request_id,
            reason="unexpected_error",
            error_type=type(exc).__name__,
        )
        logger.error(json.dumps({
            "event": "http_stream_run_failed", "request_id": metadata.request_id,
            "error_type": last_line.error_type,
        }))
    finally:
        enqueue(last_line)


def _finished_line(metadata: QueryRunMetadata, run: AnswerRun) -> RunFinished:
    evidence_error = None
    try:
        evidence = resolve_tool_evidence(run.trace.tool_calls, fixtures_dir=DEFAULT_FIXTURES_DIR)
    except ValueError as exc:
        # why: The answer is already made, so a failed join with the account records mustn't
        # hold it back. The log line does the same.
        evidence = None
        evidence_error = type(exc).__name__
    return RunFinished(
        **metadata.model_dump(), answer=run.answer, trace=run.trace,
        tool_evidence=evidence, tool_evidence_error=evidence_error,
    )
