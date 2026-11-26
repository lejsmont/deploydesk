"""Serve site/ to this computer only, with the headers that site/_headers sets on the demo site."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from random import Random
from socket import socket
from socketserver import BaseServer
from urllib.parse import unquote, urlsplit

from hosting_check import CONTENT_TYPES, ROOT, Rule, asset_path, expected_headers, read_rules

_PLANT_PREFIX = "/__plants__/"


class SiteServer(ThreadingHTTPServer):
    """The local server. It keeps up to 128 connections waiting while it starts a thread for each."""

    # why: Python's default is 5, and the home page asks for about 16 files at once. With 5,
    # Chrome lost 2 requests in 200 visits to the home page, as net::ERR_CONNECTION_RESET or
    # net::ERR_SOCKET_NOT_CONNECTED. A lost stylesheet or script then failed a browser check
    # that had nothing to do with it. With 128, no request was lost in 500 visits. Before
    # lowering it, visit the home page 500 times with the browser check's settings and count
    # the requests that fail.
    request_queue_size = 128


class SiteHandler(BaseHTTPRequestHandler):
    """Serve only files under site/ and, in browser checks, the planted pages."""

    def __init__(
        self, request: socket, client_address: tuple[str, int], server: BaseServer, *,
        folder: Path, rules: list[Rule], plants: Path | None = None,
    ) -> None:
        self.folder = folder
        self.rules = rules
        self.plants = plants
        super().__init__(request, client_address, server)

    def do_GET(self) -> None:
        """Send the file and its headers, or return 404 for an unknown path."""
        self._serve()

    def do_HEAD(self) -> None:
        """Send the headers GET would send, without the body."""
        self._serve(head=True)

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        """Keep browser check output free of access logs."""

    def log_error(self, format: str, *args: object) -> None:
        """Leave HTTP failures for the browser check to report."""

    def _file(self, folder: Path, relative: str) -> Path:
        file = (folder / relative).resolve()
        if file.is_dir():
            file = (file / "index.html").resolve()
        elif not file.is_file() and not file.suffix:
            file = file.with_suffix(".html").resolve()
        if not file.is_relative_to(folder) or file == folder / "_headers":
            raise FileNotFoundError
        return file

    def _serve(self, *, head: bool = False) -> None:
        try:
            path = unquote(urlsplit(self.path).path, errors="strict")
            if self.plants is not None and path.startswith(_PLANT_PREFIX):
                name = path.removeprefix(_PLANT_PREFIX)
                if name == "download.bin":
                    # why: random bytes don't compress, so the size plant stays over 150 kB with
                    # Brotli. Seed 0 sends the same bytes on every run.
                    body = Random(0).randbytes(160_000)
                    suffix = ".bin"
                else:
                    file = self._file(self.plants, name)
                    body, suffix = file.read_bytes(), file.suffix
            else:
                file = self._file(self.folder, path.lstrip("/"))
                body, suffix = file.read_bytes(), file.suffix
                path = asset_path(file.relative_to(self.folder))
        except (OSError, RuntimeError, ValueError):
            self.send_error(404)
            return
        headers = expected_headers(self.rules, path)
        headers.setdefault("content-type", CONTENT_TYPES.get(suffix, "application/octet-stream"))
        self.send_response(200)
        for label, value in headers.items():
            self.send_header(label, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head:
            self.wfile.write(body)


def main() -> None:
    """Listen on the chosen port until stopped. Port zero lets the OS choose a free port."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--plants", action="store_true")
    args = parser.parse_args()
    folder = ROOT / "site"
    plants = ROOT / "dev/demo-site/checks/plants" if args.plants else None
    handler = partial(SiteHandler, folder=folder, rules=read_rules(folder / "_headers"), plants=plants)
    with SiteServer(("127.0.0.1", args.port), handler) as server:
        print(f"http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
