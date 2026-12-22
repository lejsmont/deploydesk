"""Provide a controllable clock, ASGI exchanges, and a stand-in for DeployDesk's live service."""

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
from fastapi import FastAPI
from starlette.types import Message, Scope

from deploydesk_gateway.app import create_app
from deploydesk_gateway.clock import Clock
from deploydesk_gateway.settings import Settings
from deploydesk_gateway.store import MemoryStore, Store, create_code

ADDRESS = "192.0.2.10"
OTHER_ADDRESS = "192.0.2.11"
MONTH = "2026-12"
FINISHED = b'{"event": "run_finished"}\n'
QUESTION = "How long does billing keep my invoices?"


class TestClock(Clock):
    """Advance UTC and elapsed time by hand so the tests need no wait for a window to pass."""

    __test__ = False

    def __init__(self) -> None:
        self.seconds = 0.0
        self.utc = datetime(2026, 12, 31, 23, 45, tzinfo=UTC)
        self.deadlines: dict[asyncio.Timeout, float] = {}

    def now(self) -> datetime:
        return self.utc

    def elapsed(self) -> float:
        return self.seconds

    def advance(self, seconds: float) -> None:
        """Move both times and mark any run whose deadline passed to time out at its next await."""

        self.seconds += seconds
        self.utc += timedelta(seconds=seconds)
        loop = asyncio.get_running_loop()
        for timeout, end in self.deadlines.items():
            if timeout.when() is None and self.seconds >= end:
                timeout.reschedule(loop.time())

    @asynccontextmanager
    async def timeout(self, seconds: float) -> AsyncIterator[None]:
        async with asyncio.timeout(0 if seconds == 0 else None) as timeout:
            self.deadlines[timeout] = self.seconds + seconds
            try:
                yield
            finally:
                self.deadlines.pop(timeout)


class Chunks(httpx.AsyncByteStream):
    """Send the given chunks as the live service's reply, and pause or break after them if asked."""

    def __init__(self, *chunks: bytes, release: asyncio.Event | None = None, error: Exception | None = None):
        self.chunks = chunks
        self.release = release
        self.error = error
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for chunk in self.chunks:
            yield chunk
        if self.release is not None:
            await self.release.wait()
        if self.error is not None:
            raise self.error

    async def aclose(self) -> None:
        self.closed = True


class Upstream:
    """Stand in for the live service: record each request the gateway sends, and reply from a function."""

    def __init__(self, handler: Callable[[httpx.Request], Awaitable[httpx.Response]] | None = None):
        self.requests: list[httpx.Request] = []
        self.handler = handler
        self.transport = httpx.MockTransport(self.respond)

    async def respond(self, request: httpx.Request) -> httpx.Response:
        """Capture the request and return the configured stream without any network."""

        self.requests.append(request)
        if self.handler is None:
            return httpx.Response(200, stream=Chunks(FINISHED))
        return await self.handler(request)


class Rig:
    """Hold the running app and helpers for requests sent through the Worker's headers."""

    def __init__(self, app: FastAPI, clock: TestClock, store: Store, upstream: Upstream, settings: Settings):
        self.app = app
        self.clock = clock
        self.store = store
        self.upstream = upstream
        self.settings = settings
        self.code = ""
        self.code_id = ""
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://gateway.test")

    def headers(self, **overrides: str | None) -> dict[str, str]:
        """Return test Worker headers with any overrides, dropping an explicitly unset value."""

        base = {
            "x-gateway-secret": self.settings.worker_secret.decode(),
            "x-visitor-address": ADDRESS,
            "origin": self.settings.allowed_origin,
        }
        return {key: value for key, value in (base | overrides).items() if value is not None}

    async def request(self, route: str = "run", *, headers: dict[str, str | None] | None = None, **kwargs: Any) -> httpx.Response:
        """Make an ASGI request, supplying a valid code and question if the caller omits its body."""

        path = f"/live/{route}"
        if route.split("?", 1)[0] == "status":
            return await self.client.request("GET", path, headers=self.headers(**(headers or {})), **kwargs)
        if "json" not in kwargs and "content" not in kwargs:
            kwargs["json"] = {"code": self.code, "question": QUESTION}
        return await self.client.post(path, headers=self.headers(**(headers or {})), **kwargs)

    def exchange(self, *, break_send: bool = False, partial_body: bytes | None = None) -> "Exchange":
        """Build a request that exposes each ASGI message before its stream ends."""

        return Exchange(self, break_send=break_send, partial_body=partial_body)


@asynccontextmanager
async def live(
    env: dict[str, str], *, store: Store | None = None, upstream: Upstream | None = None,
    clock: TestClock | None = None, on: bool = True, allowance: str = "1.00", identity_token: str = "off",
) -> AsyncIterator[Rig]:
    """Run the gateway in process with one seeded code and a test transport for DeployDesk."""

    settings = Settings.from_env(env | {"GATEWAY_IDENTITY_TOKEN": identity_token})
    memory = store if store is not None else MemoryStore()
    upstream = upstream if upstream is not None else Upstream()
    clock = clock if clock is not None else TestClock()
    app = create_app(settings=settings, store=memory, clock=clock, transport=upstream.transport)
    rig = Rig(app, clock, memory, upstream, settings)
    rig.code, rig.code_id = await create_code(memory, allowance=Decimal(allowance), label="Test code", now=clock.now())
    await memory.set_switch(on)
    async with app.router.lifespan_context(app), rig.client:
        yield rig


class Exchange:
    """Expose the response as it arrives and simulate either ASGI report of a disconnect."""

    def __init__(self, rig: Rig, *, break_send: bool, partial_body: bytes | None = None):
        self.rig = rig
        self.messages: list[Message] = []
        self.started = asyncio.Event()
        self.first_line = asyncio.Event()
        self.disconnect = asyncio.Event()
        self._break_send = break_send
        self._partial_body = partial_body
        self._sent_body = False

    async def run(self) -> None:
        """Run the ASGI request to completion, leaving the messages available for assertions."""

        scope: Scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
            "http_version": "1.1", "method": "POST", "path": "/live/run", "raw_path": b"/live/run",
            "query_string": b"", "scheme": "http", "client": ("worker.test", 443),
            "server": ("gateway.test", 80), "root_path": "",
            "headers": [(key.encode(), value.encode()) for key, value in self.rig.headers().items()],
        }
        await self.rig.app(scope, self._receive, self._send)

    async def _receive(self) -> Message:
        if not self._sent_body:
            self._sent_body = True
            if self._partial_body is not None:
                self.disconnect.set()
                return {"type": "http.request", "body": self._partial_body, "more_body": True}
            return {"type": "http.request", "body": json.dumps({"code": self.rig.code, "question": QUESTION}).encode()}
        await self.disconnect.wait()
        return {"type": "http.disconnect"}

    async def _send(self, message: Message) -> None:
        self.messages.append(message)
        if message["type"] == "http.response.start":
            self.started.set()
        elif message.get("body"):
            self.first_line.set()
            if self._break_send:
                raise BrokenPipeError("The visitor left")
