"""Send one live question, relay its stream and settle its reservation when the visitor is done."""

import asyncio
import json

import httpx
from fastapi.responses import Response
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from starlette.types import Message, Receive, Scope, Send

from deploydesk_gateway.clock import Clock
from deploydesk_gateway.cost import StreamCost
from deploydesk_gateway.failures import Refusal
from deploydesk_gateway.limits import Limits
from deploydesk_gateway.logs import RequestLog, write
from deploydesk_gateway.settings import Settings, dollars
from deploydesk_gateway.store import Code, Reservation, Store


class _VisitorLeft(Exception):
    """Report a send to a visitor whose connection has closed."""


async def _watch_disconnect(receive: Receive) -> None:
    while True:
        event = await receive()
        if event["type"] == "http.disconnect":
            return


class RunResponse(Response):
    """Hold a run's reservation until the live service's reply ends or fails, or the visitor leaves."""

    def __init__(
        self, *, code: Code, question: str, review: bool, reservation: Reservation,
        settings: Settings, client: httpx.AsyncClient, store: Store, limits: Limits,
        clock: Clock, log: RequestLog,
    ) -> None:
        """Keep the checked run. The call to the live service starts when the server sends this response."""

        super().__init__(media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})
        del self.headers["content-length"]
        self._code = code
        self._input = {"question": question, "answer_review": review}
        self._reservation = reservation
        self._settings = settings
        self._client = client
        self._store = store
        self._limits = limits
        self._clock = clock
        self._log = log
        self._meter = StreamCost(settings)
        self._started = False
        self._non_200 = False
        self._reason = "stream_incomplete"
        self._left = False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Watch for disconnects before and during the stream, and settle before closing the response."""

        deadline = self._clock.elapsed() + self._settings.timeout_seconds
        relay = asyncio.create_task(self._relay(send, deadline))
        visitor = asyncio.create_task(_watch_disconnect(receive))
        try:
            done, _ = await asyncio.wait((relay, visitor), return_when=asyncio.FIRST_COMPLETED)
            if visitor in done:
                self._visitor_left()
            else:
                await relay
        except asyncio.CancelledError:
            self._visitor_left()
            raise
        finally:
            # why: A disconnected visitor can cancel the relay, but its spending still needs a write.
            finish = asyncio.create_task(self._finish(relay, visitor, deadline))
            try:
                allowance_left = await asyncio.shield(finish)
            except asyncio.CancelledError:
                self._visitor_left()
                await finish
                raise
            finally:
                if self._left:
                    self._log.finish("failed", self._reason)

        if self._left:
            return
        try:
            if self._started:
                line = json.dumps({
                    "event": "gateway_finished",
                    "cost_usd": dollars(self._log.cost if self._log.cost is not None else self._reservation.amount),
                    "cost_measured": self._log.cost_measured,
                    "allowance_left_usd": dollars(allowance_left),
                    "prices_date": self._log.prices_date,
                }).encode() + b"\n"
                await send({"type": "http.response.body", "body": line, "more_body": False})
            else:
                await Refusal(502, "live_service_unavailable").response()(scope, receive, send)
        except (OSError, asyncio.CancelledError) as exc:
            self._visitor_left()
            if isinstance(exc, asyncio.CancelledError):
                raise
        finally:
            self._log.finish("finished" if self._reason == "completed" else "failed", self._reason)

    def _visitor_left(self) -> None:
        self._left = True
        self._reason = "visitor_left"

    async def _relay(self, send: Send, deadline: float) -> None:
        async def send_to_visitor(message: Message) -> None:
            try:
                await send(message)
            except OSError as exc:
                raise _VisitorLeft from exc

        try:
            async with self._clock.timeout(max(0.0, deadline - self._clock.elapsed())):
                headers = await self._upstream_headers()
                async with self._client.stream(
                    "POST", f"{self._settings.service_url}/query/stream", headers=headers, json=self._input,
                ) as response:
                    if response.status_code != 200:
                        self._non_200 = True
                        self._reason = "live_service_unavailable"
                        return
                    self._started = True
                    await send_to_visitor({
                        "type": "http.response.start", "status": 200, "headers": self.raw_headers,
                    })
                    await self._lines(response, send_to_visitor)
        except _VisitorLeft:
            self._visitor_left()
        except TimeoutError:
            self._reason = "timeout"
        except Exception as exc:
            self._log.error_type = type(exc).__name__
            self._reason = "stream_broken" if self._started else "live_service_unavailable"

    async def _upstream_headers(self) -> dict[str, str]:
        headers = {"X-API-Key": self._settings.service_api_key, "Accept-Encoding": "identity"}
        if self._settings.identity_token:
            # why: google-auth fetches the token with a blocking HTTP call. A thread keeps the other
            # requests moving meanwhile.
            token = await asyncio.to_thread(id_token.fetch_id_token, GoogleRequest(), self._settings.service_url)
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def _lines(self, response: httpx.Response, send: Send) -> None:
        pending = bytearray()
        async for chunk in response.aiter_bytes():
            *lines, tail = chunk.split(b"\n")
            for line in lines:
                pending.extend(line)
                raw = bytes(pending) + b"\n"
                pending.clear()
                self._meter.read(raw)
                await send({"type": "http.response.body", "body": raw, "more_body": True})
            pending.extend(tail)
        if pending:
            # why: An unfinished record cannot be sent as a line or used to price the run.
            self._reason = "stream_incomplete"
        elif self._meter.measured() is not None:
            self._reason = "completed"
        elif self._meter.reason is not None:
            self._reason = self._meter.reason
            self._log.error_type = self._meter.error_type

    async def _finish(self, relay: asyncio.Task[None], visitor: asyncio.Task[None], deadline: float) -> int:
        for task in (relay, visitor):
            task.cancel()
        await asyncio.gather(relay, visitor, return_exceptions=True)
        measured = self._meter.measured() if self._reason == "completed" else None
        cost = 0 if self._non_200 else self._reservation.amount if measured is None else measured
        self._log.cost = cost
        self._log.cost_measured = measured is not None
        if cost == self._reservation.amount:
            # why: The reservation already charged this cost, so there is nothing to write. After a
            # timeout, a write would also fail at once, with no time left.
            return self._reservation.allowance_left
        if cost > self._reservation.amount:
            write(
                "WARNING", "gateway_cost_over_reservation", code_id=self._reservation.code_id,
                reservation_usd=dollars(self._reservation.amount), cost_usd=dollars(cost),
            )
        try:
            # why: A slow store must not extend the run's deadline after DeployDesk sends its last line.
            async with self._clock.timeout(max(0.0, deadline - self._clock.elapsed())):
                code = await self._store.settle(self._reservation, cost)
        except Exception as exc:
            write("ERROR", "gateway_settlement_failed", code_id=self._reservation.code_id, error_type=type(exc).__name__)
            self._log.cost = self._reservation.amount
            self._log.cost_measured = False
            if self._reason == "completed":
                self._reason = "timeout" if isinstance(exc, TimeoutError) else "settlement_failed"
            return self._reservation.allowance_left
        self._limits.update_spent(self._code, code.spent)
        return code.allowance_left
