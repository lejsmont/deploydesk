"""Run the review pages' local server: the token in every address, the browser limits, and startup.

Pages 1 and 2, in ``review.py``, and page 3, in ``result.py``, all use it. ADR-0047 says why.
"""

from __future__ import annotations

import html
import logging
import secrets as secrets
import socket
import webbrowser
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, Response
from starlette.exceptions import HTTPException

CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
# why: ADR-0047 specifies 32 random bytes. Revisit if review addresses need a different strength.
TOKEN_BYTES = 32
logger = logging.getLogger(__name__)


def escape(value: object) -> str:
    """Return text safe to place in HTML, quotes included."""
    return html.escape(str(value), quote=True)


async def payload(request: Request) -> dict[str, Any]:
    """Read a JSON object, treating malformed JSON and other shapes as an empty choice."""
    try:
        value = await request.json()
    except ValueError:
        value = None
    return value if isinstance(value, dict) else {}


def start_page(title: str, prefix: str, attributes: str, has_proposals: bool, *, script: str = "review.js", navigation: bool = True) -> str:
    """Return a page's head and opening tags, up to its heading.

    ``navigation`` adds the links between pages 1 and 2; ``script`` names the page's script file.
    """
    second = (f' <a href="{prefix}edits">Page 2: is this prompt edit right?</a>' if has_proposals else "")
    nav = f'<nav><a href="{prefix}">Page 1: is this problem real?</a>{second}</nav>' if navigation else ""
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{escape(title)}</title><link rel="stylesheet" href="{prefix}review.css">'
            f'<script src="{prefix}{script}" defer></script></head><body {attributes}><main>'
            f'{nav}<h1>{escape(title)}</h1>')


def create_app(token: str, *, assets: tuple[str, ...]) -> FastAPI:
    """Return an app whose routes all sit under ``/<token>/``.

    Any other address gets ``Not found.``. Every reply tells the browser to load scripts and styles,
    and to connect, only to this server. It also tells the browser to send no referring address and
    to keep no copy. ``assets`` names the script and style files served from this folder.
    """
    prefix = f"/{token}/"
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    app.state.saved_choices = 0

    @app.middleware("http")
    async def headers(request: Request, call_next: Any) -> Response:
        """Hide routes outside the token path and attach browser restrictions to every reply."""
        response = (PlainTextResponse("Not found.", status_code=404)
                    if not request.url.path.startswith(prefix) else await call_next(request))
        response.headers["Content-Security-Policy"] = CSP
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    async def missing(request: Request, exc: HTTPException) -> Response:
        """Give unknown paths the same short refusal as a missing token."""
        return PlainTextResponse("Not found.", status_code=exc.status_code)

    def asset(name: str, suffix: str) -> Any:
        """Bind a fixed asset name before registering its route."""
        def resource() -> Response:
            """Read this server-owned asset without accepting a filesystem path from a request."""
            return Response(Path(__file__).with_name(name + suffix).read_text(),
                            media_type="text/javascript" if suffix == ".js" else "text/css")
        return resource

    for file in assets:
        path = Path(file)
        app.add_api_route(prefix + file, asset(path.stem, path.suffix), methods=["GET"])
    return app


def serve(app: FastAPI, token: str, *, tail: str = "", lines: Sequence[str] = ()) -> None:
    """Serve ``app`` on ``127.0.0.1`` at a free port until Ctrl+C.

    Prints the address, then each of ``lines``, and opens the browser. ``tail`` ends the address.
    """
    with socket.socket() as listener:
        # why: Port 0 asks the system for a free port, so another program can't already hold it.
        listener.bind(("127.0.0.1", 0))
        # why: Queue a warm browser's connection while Uvicorn starts.
        listener.listen()
        port = listener.getsockname()[1]
        address = f"http://127.0.0.1:{port}/{token}/" + tail
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
                                              log_config=None, access_log=False))
        print(f"Review page: {address}", flush=True)
        for line in lines:
            print(line, flush=True)
        print("Stop the server with Ctrl+C.", flush=True)
        try:
            try:
                webbrowser.open(address)
            except (webbrowser.Error, OSError):
                logger.info("loop_review_browser_not_opened")
            server.run(sockets=[listener])
        except KeyboardInterrupt:
            pass


def print_summary(app: FastAPI, commands: str) -> None:
    """After the server stops, print the count of choices it saved, and the git commands for them."""
    count = app.state.saved_choices
    if count:
        print(f"Saved choices: {count}.")
        print(commands)
    else:
        print("No choices saved.")
