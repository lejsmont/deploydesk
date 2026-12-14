"""Check live demo requests in order and reserve spending before they reach DeployDesk."""

import hmac
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from google.cloud.firestore_v1 import AsyncClient
from starlette.exceptions import HTTPException
from starlette.requests import ClientDisconnect

from deploydesk_gateway.clock import Clock
from deploydesk_gateway.cost import parse_json, reservation_cost
from deploydesk_gateway.failures import Refusal, StoreUnavailable
from deploydesk_gateway.firestore import FirestoreStore
from deploydesk_gateway.limits import Limits, address_hash
from deploydesk_gateway.logs import RequestLog
from deploydesk_gateway.relay import RunResponse
from deploydesk_gateway.settings import Settings, dollars
from deploydesk_gateway.store import MemoryStore, ReservationRefused, Store, code_hash

# why: The gateway reads a body into memory before it checks the code. Measure the largest body
# that live mode's page sends again before raising this limit.
_BODY_LIMIT = 16 * 1024


class _Gateway:
    def __init__(self, settings: Settings, store: Store, clock: Clock, client: httpx.AsyncClient) -> None:
        self.settings = settings
        self.store = store
        self.clock = clock
        self.client = client
        self.limits = Limits(settings, store, clock)

    def check_secret(self, request: Request) -> None:
        # why: ASGI headers are bytes. Starlette's Latin-1 view preserves each of those bytes.
        secret = request.headers.get("X-Gateway-Secret", "").encode("latin-1")
        if not hmac.compare_digest(secret, self.settings.worker_secret):
            raise Refusal(403, "forbidden")

    def check_origin(self, request: Request) -> None:
        origins = request.headers.getlist("Origin")
        if origins and origins != [self.settings.allowed_origin]:
            raise Refusal(403, "origin_not_allowed")

    async def handle(self, route: str, request: Request, log: RequestLog) -> Response:
        self.check_secret(request)
        if route == "status":
            self.check_origin(request)
            _refuse_query_string(request)
            return JSONResponse({"live": await self.limits.live()})
        if not await self.limits.live():
            raise Refusal(503, "switched_off")
        self.check_origin(request)
        try:
            address = address_hash(request.headers.get("X-Visitor-Address", ""), self.settings.address_hash_secret)
        except ValueError:
            raise Refusal(400, "visitor_address_missing") from None
        log.address_hash = address
        if await self.limits.blocked(address):
            raise Refusal(429, "too_many_attempts")
        _refuse_query_string(request)

        try:
            body = await _body(request, log)
            code = await self.limits.find_code(code_hash(body["code"]))
            if code is None:
                raise Refusal(403, "code_not_accepted", log_reason="code_unknown")
            log.code_id = code.id
            if code.revoked:
                raise Refusal(403, "code_not_accepted", log_reason="code_revoked")
        except Refusal:
            await self.limits.failed_attempt(address)
            raise
        if route == "code":
            return JSONResponse({"allowance_left_usd": dollars(code.allowance_left)})

        question = body.get("question")
        review = body.get("answer_review", False)
        if isinstance(question, str) and len(question) > self.settings.question_max_chars:
            raise Refusal(422, "question_too_long")
        if not isinstance(question, str) or not question or not isinstance(review, bool):
            raise Refusal(422, "invalid_request")
        try:
            question.encode()
        except UnicodeError as exc:
            log.error_type = type(exc).__name__
            raise Refusal(422, "invalid_request") from None
        if not self.limits.take_run(code.id):
            raise Refusal(429, "too_many_runs")
        cost = reservation_cost(self.settings, review)
        try:
            reservation = await self.store.reserve(
                code.id, self.clock.now().strftime("%Y-%m"), cost, self.settings.monthly_ceiling,
            )
        except ReservationRefused as exc:
            if exc.reason == "code_revoked":
                raise Refusal(403, "code_not_accepted", log_reason="code_revoked") from None
            raise Refusal(403 if exc.reason == "allowance_used_up" else 503, exc.reason) from None
        except StoreUnavailable:
            raise
        except Exception as exc:
            log.error_type = type(exc).__name__
            raise Refusal(503, "reservation_failed") from None
        self.limits.update_spent(code, code.allowance - reservation.allowance_left)
        log.reservation = reservation.amount
        return RunResponse(
            code=code, question=question, review=review, reservation=reservation, settings=self.settings,
            client=self.client, store=self.store, limits=self.limits, clock=self.clock, log=log,
        )


def _refuse_query_string(request: Request) -> None:
    if request.scope["query_string"]:
        raise Refusal(400, "code_in_address")


async def _body(request: Request, log: RequestLog) -> dict:
    raw = bytearray()
    try:
        async for chunk in request.stream():
            if len(raw) + len(chunk) > _BODY_LIMIT:
                raise Refusal(413, "request_too_large")
            raw.extend(chunk)
        value = parse_json(raw)
        if isinstance(value, dict):
            code = value.get("code")
            if isinstance(code, str) and code:
                # why: A JSON escape can represent an unpaired surrogate, which has no UTF-8 bytes.
                code.encode()
                return value
    except (ValueError, RecursionError, ClientDisconnect) as exc:
        log.error_type = type(exc).__name__
    raise Refusal(403, "code_not_accepted", log_reason="code_missing")


def create_app(
    *, settings: Settings | None = None, store: Store | None = None, clock: Clock | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    """Build the gateway's app with its three routes.

    Tests pass their own settings, store, clock and HTTP transport. Without them, the app reads its
    settings from the environment when it starts, and `GATEWAY_STORE` picks the store. A missing or
    invalid setting raises ValueError at start, naming the setting.
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        active = settings if settings is not None else Settings.from_env(os.environ)
        chosen = store
        if chosen is None:
            chosen = MemoryStore() if active.store == "memory" else FirestoreStore(AsyncClient())
        async with httpx.AsyncClient(transport=transport, timeout=None, trust_env=False) as client:
            app.state.gateway = _Gateway(active, chosen, clock if clock is not None else Clock(), client)
            yield

    server = FastAPI(
        title="DeployDesk gateway", docs_url=None, redoc_url=None, openapi_url=None,
        redirect_slashes=False, lifespan=lifespan,
    )

    async def route_request(route: str, request: Request) -> Response:
        gateway: _Gateway = request.app.state.gateway
        log = RequestLog(route=f"/live/{route}", prices_date=gateway.settings.prices_date.isoformat())
        try:
            response = await gateway.handle(route, request, log)
        except StoreUnavailable:
            response = Refusal(503, "store_unavailable").response()
            log.finish("refused", "store_unavailable")
        except Refusal as exc:
            response = exc.response()
            log.finish("refused", exc.log_reason)
        else:
            if not isinstance(response, RunResponse):
                log.finish("accepted", "ok")
        return response

    @server.get("/live/status")
    async def status(request: Request) -> Response:
        """Report whether live mode is on, after the secret, origin and query-string checks."""

        return await route_request("status", request)

    @server.post("/live/code")
    async def code(request: Request) -> Response:
        """Check the access code in the body and report its allowance left. Reserves nothing."""

        return await route_request("code", request)

    @server.post("/live/run")
    async def run(request: Request) -> Response:
        """Check a live request, reserve spending and relay one question's events."""

        return await route_request("run", request)

    async def rejected(request: Request, refusal: Refusal) -> Response:
        gateway: _Gateway = request.app.state.gateway
        try:
            gateway.check_secret(request)
        except Refusal as exc:
            refusal = exc
        # why: A path or method the app did not match may itself contain a code.
        log = RequestLog("unmatched", gateway.settings.prices_date.isoformat())
        log.finish("refused", refusal.log_reason)
        return refusal.response()

    @server.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, _: RequestValidationError) -> Response:
        """Replace FastAPI's validation reply so it carries no part of the submitted input."""

        return await rejected(request, Refusal(422, "invalid_request"))

    @server.exception_handler(HTTPException)
    async def invalid_route(request: Request, error: HTTPException) -> Response:
        """Give unsupported paths and methods the same fixed JSON reply shape as the live routes."""

        reason = "method_not_allowed" if error.status_code == 405 else "not_found"
        return await rejected(request, Refusal(error.status_code, reason))

    return server


app = create_app()
