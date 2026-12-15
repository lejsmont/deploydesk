"""Run live mode on this computer: the site's Worker, the gateway and DeployDesk.

`make live-serve PORT=<n>` runs this, and `PORT=0` lets the system choose a free port. It calls no
model, Firestore or Cloud Run. It starts three parts, each listening on 127.0.0.1 only:

- DeployDesk, as its own program: `deploydesk.offline.stand_in_service`, with the stand-in
  answer model, the stand-in answer-review model and the hash search model;
- the gateway, in this process, with its store in memory, live mode switched on and one test
  code. Its limits and prices come from `.env.example`, and a value in the environment wins;
- the Worker's own script, `worker.mjs`, under `wrangler dev --local`. It serves `site/` at the
  port asked for, and passes `/live/` on to the gateway, as on the domain.

It prints the address to open, then the test code and its allowance, on stdout. The parts' log
lines go to stderr. Ctrl+C or SIGTERM stops all three and removes the temporary folder that holds
the Worker's secret, Wrangler's files and DeployDesk's index.
"""

import argparse
import asyncio
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future
from contextlib import ExitStack, suppress
from decimal import Decimal
from errno import EADDRINUSE
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep

import uvicorn

from deploydesk_gateway.app import create_app
from deploydesk_gateway.clock import Clock
from deploydesk_gateway.settings import Settings, money, usd
from deploydesk_gateway.store import MemoryStore, create_code

_ROOT = Path(__file__).resolve().parents[3]
_HOSTING = _ROOT / "dev/demo-design/hosting"
_WRANGLER = _HOSTING / "node_modules/.bin/wrangler"
_HOST = "127.0.0.1"
# why: The allowance agreed at kickoff for each access code. It holds 2 reservations with answer
# review on and 9 with it off (dev/live-mode/inventory.md). Work those out again before lowering it.
_ALLOWANCE = Decimal("1.00")
# why: The stack started in about 4 s on a Mac. Re-measure a first start, with the index built
# and Wrangler's first run, on a Mac and in CI before lowering this.
_READY_SECONDS = 30
# why: How often the stack looks for a stop or a part that exited. Re-measure the time from Ctrl+C,
# or a part exiting, to the cleanup before changing it.
_CHECK_SECONDS = 0.05
# why: How long a part may take to stop before it is killed. Re-measure how long a run's stream and
# Wrangler take to stop before lowering this.
_STOP_SECONDS = 5
# why: 32 random bytes make 43 characters. The gateway's settings need at least 32 characters for
# each of its two secrets. Check that rule, and the API key's random bits, before shortening this.
_SECRET_BYTES = 32


class _StackError(Exception):
    """A refusal whose message is safe to print: it names a part, never a secret."""


class _Stopped(Exception):
    """Unwind the stack after SIGINT or SIGTERM."""


def _origin(port: int) -> str:
    return f"http://{_HOST}:{port}"


def _gateway_env(env: Mapping[str, str]) -> dict[str, str]:
    """Return `env` over `.env.example`'s `GATEWAY_*` lines and its `QUESTION_MAX_CHARS`."""

    example = dict(
        line.split("=", 1) for line in (_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        if line.startswith(("GATEWAY_", "QUESTION_MAX_CHARS="))
    )
    return example | dict(env)


def _settings(env: Mapping[str, str], service: str, origin: str, api_key: str) -> Settings:
    """Return the gateway's checked settings, with the stack's own values over `env`.

    The store is in memory, no identity token is sent, and both secrets are new random values.
    Raises ValueError, naming the setting, when a value from `env` is invalid.
    """

    return Settings.from_env(dict(env) | {
        "GATEWAY_STORE": "memory",
        "GATEWAY_IDENTITY_TOKEN": "off",
        "GATEWAY_LIVE_SERVICE_URL": service,
        "GATEWAY_ALLOWED_ORIGIN": origin,
        "GATEWAY_WORKER_SECRET": secrets.token_urlsafe(_SECRET_BYTES),
        "GATEWAY_ADDRESS_HASH_SECRET": secrets.token_urlsafe(_SECRET_BYTES),
        "GATEWAY_LIVE_SERVICE_API_KEY": api_key,
    })


async def _test_code(store: MemoryStore) -> str:
    await store.set_switch(True)
    code, _ = await create_code(store, allowance=_ALLOWANCE, label="local stack", now=Clock().now())
    return code


def _read_output(
    process: subprocess.Popen[str], marker: str, ready: Future[str], secret: str | None,
) -> None:
    """Copy a part's output to stderr, and set `ready` to the address in its ready line.

    Every copy of `secret` is replaced before a line is printed.
    """

    assert process.stdout is not None
    pattern = re.compile(re.escape(marker) + r"(?P<origin>http://127\.0\.0\.1:[0-9]+)")
    with process.stdout as output:
        for line in output:
            if not ready.done() and (match := pattern.search(line)):
                ready.set_result(match["origin"])
                if secret is None:
                    continue
            safe_line = line if secret is None else line.replace(secret, "[redacted]")
            print(safe_line, end="", file=sys.stderr, flush=True)


def _signal_group(process: subprocess.Popen[str], signum: signal.Signals) -> None:
    # why: Wrangler starts Node and workerd as children. The process group also reaches them
    # if Wrangler's launcher exits before they do.
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signum)


def _stop_process(process: subprocess.Popen[str], reader: Thread) -> None:
    _signal_group(process, signal.SIGTERM)
    try:
        process.wait(timeout=_STOP_SECONDS)
    except subprocess.TimeoutExpired:
        pass
    finally:
        _signal_group(process, signal.SIGKILL)
        process.wait()
        if reader.ident is not None:
            reader.join()


def _start_process(
    cleanup: ExitStack, command: list[str], env: dict[str, str], marker: str, *,
    cwd: Path, worker_secret: str | None = None,
) -> tuple[subprocess.Popen[str], Future[str]]:
    process = subprocess.Popen(
        command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=None if worker_secret is None else subprocess.STDOUT,
        text=True, errors="replace", start_new_session=True,
    )
    ready: Future[str] = Future()
    reader = Thread(
        target=_read_output, args=(process, marker, ready, worker_secret), daemon=True,
    )
    cleanup.callback(_stop_process, process, reader)
    reader.start()
    return process, ready


def _start_worker(
    cleanup: ExitStack, folder: Path, port: int, gateway_url: str, secret: str,
) -> tuple[subprocess.Popen[str], Future[str]]:
    secret_file = folder / "worker.env"
    # why: On a command line, the secret could be read by anyone on this computer, with ps. In a
    # file with mode 0600, only you can read it, and the stack removes the file when it stops.
    # Wrangler treats a value from --env-file as a secret, and hides it in the list it prints.
    with os.fdopen(os.open(secret_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as output:
        output.write(f"GATEWAY_WORKER_SECRET={secret}\n")
    env = {name: value for name, value in os.environ.items() if not name.startswith("CLOUDFLARE_")}
    # why: Each setting keeps Wrangler local. XDG_CONFIG_HOME and WRANGLER_LOG_PATH keep its
    # settings and logs in the temporary folder, which the stack removes when it stops. Its banner
    # would ask npm for a newer version, a call to the internet, so it is hidden. With
    # CLOUDFLARE_INCLUDE_PROCESS_ENV false, the Worker sees only the two values it is given, not
    # this computer's environment.
    env.update(
        XDG_CONFIG_HOME=str(folder), WRANGLER_LOG_PATH=str(folder), WRANGLER_LOG="info",
        WRANGLER_SEND_METRICS="false", WRANGLER_HIDE_BANNER="true",
        CLOUDFLARE_INCLUDE_PROCESS_ENV="false",
    )
    # why: wrangler.json names the route deploydesk.dev, so Wrangler would rewrite a browser's
    # Origin from this stack's address to http://deploydesk.dev. The gateway allows only the
    # stack's address, and would refuse every code a page sends.
    return _start_process(cleanup, [
        str(_WRANGLER), "dev", "--local", "--ip", _HOST, "--port", str(port),
        "--show-interactive-dev-session=false", "--infer-origin-from-routes=false",
        "--persist-to", str(folder / "wrangler"),
        "--env-file", str(secret_file), "--var", f"GATEWAY_URL:{gateway_url}",
    ], env, "Ready on ", cwd=_HOSTING, worker_secret=secret)


def _run_gateway(server: uvicorn.Server, listener: socket.socket) -> None:
    # why: Uvicorn calls sys.exit when it can't start. Catching it ends only this thread, which
    # the stack then reports as "the gateway exited".
    with suppress(SystemExit):
        server.run(sockets=[listener])


def _stop_gateway(server: uvicorn.Server, thread: Thread) -> None:
    server.should_exit = True
    thread.join()


def _check_parts(stopping: Callable[[], bool], running: Mapping[str, Callable[[], bool]]) -> None:
    if stopping():
        raise _Stopped
    for part, alive in running.items():
        if not alive():
            raise _StackError(f"The local live stack stopped: {part} exited.")


def _wait_ready(
    part: str, ready: Callable[[], bool], stopping: Callable[[], bool], running: Mapping[str, Callable[[], bool]],
) -> None:
    deadline = monotonic() + _READY_SECONDS
    while True:
        _check_parts(stopping, running)
        if ready():
            return
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise _StackError(f"The local live stack couldn't start: {part} wasn't ready within {_READY_SECONDS} seconds.")
        sleep(min(_CHECK_SECONDS, remaining))


def _run(port: int, folder: Path, stopping: Callable[[], bool]) -> None:
    """Start DeployDesk, the gateway and the Worker in turn, then wait for a stop or a failure.

    Each part waits for the one before it to be ready. Leaving this function, however it ends,
    stops every part that started, in reverse order.

    Raises:
        _Stopped: After SIGINT or SIGTERM.
        _StackError: When a part isn't ready in time, or exits.
        OSError: When the port is in use.
        ValueError: When a gateway setting from the environment is invalid.
    """

    running: dict[str, Callable[[], bool]] = {}
    with ExitStack() as cleanup:
        _check_parts(stopping, running)
        # why: Binding first turns port 0 into a free port, and makes a port in use fail before
        # anything starts. The Worker's socket is closed just before Wrangler binds that port.
        worker_listener = cleanup.enter_context(socket.socket())
        try:
            worker_listener.bind((_HOST, port))
        except OSError as exc:
            if exc.errno != EADDRINUSE:
                raise
            raise OSError(
                f"The local live stack couldn't start: port {port} is in use. "
                "Choose another with PORT=<number>, or use PORT=0."
            ) from exc
        worker_port = worker_listener.getsockname()[1]
        gateway_listener = cleanup.enter_context(socket.socket())
        gateway_listener.bind((_HOST, 0))
        gateway_url = _origin(gateway_listener.getsockname()[1])

        env = _gateway_env(os.environ)
        api_key = secrets.token_urlsafe(_SECRET_BYTES)
        desk, desk_ready = _start_process(cleanup, [
            sys.executable, "-m", "deploydesk.offline.stand_in_service", "--port", "0",
        ], os.environ | {
            "API_KEY": api_key,
            "QUESTION_MAX_CHARS": env["QUESTION_MAX_CHARS"],
            "TMPDIR": str(folder),
        }, "DeployDesk with the stand-in answer model: ", cwd=_ROOT)
        running["DeployDesk"] = lambda: desk.poll() is None
        _wait_ready("DeployDesk", desk_ready.done, stopping, running)

        settings = _settings(env, desk_ready.result(), _origin(worker_port), api_key)
        store = MemoryStore()
        code = asyncio.run(_test_code(store))
        gateway = uvicorn.Server(uvicorn.Config(
            create_app(settings=settings, store=store),
            host=_HOST, lifespan="on", access_log=False, log_level="warning",
            timeout_graceful_shutdown=_STOP_SECONDS,
        ))
        gateway_thread = Thread(target=_run_gateway, args=(gateway, gateway_listener), daemon=True)
        gateway_thread.start()
        cleanup.callback(_stop_gateway, gateway, gateway_thread)
        running["the gateway"] = gateway_thread.is_alive
        _wait_ready("the gateway", lambda: gateway.started, stopping, running)

        worker_listener.close()
        worker, worker_ready = _start_worker(
            cleanup, folder, worker_port, gateway_url, settings.worker_secret.decode("ascii"),
        )
        running["the Worker"] = lambda: worker.poll() is None
        _wait_ready("the Worker", worker_ready.done, stopping, running)

        print(f"Open: {worker_ready.result()}/", flush=True)
        print(f"Test code: {code}", flush=True)
        print(f"Test code's allowance: {usd(money(_ALLOWANCE))}.", flush=True)
        print("Press Ctrl+C to stop.", flush=True)
        while True:
            _check_parts(stopping, running)
            sleep(_CHECK_SECONDS)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the stack until SIGINT, SIGTERM or a failure.

    Returns:
        0 after a stop, when it prints "Local live stack stopped."; 1 after a refusal, which it
        prints on stderr.
    """

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args(argv)
    if not _WRANGLER.is_file():
        print("Wrangler isn't installed; run npm ci --prefix dev/demo-design/hosting.", file=sys.stderr)
        return 1

    stop = False

    def request_stop(*_: object) -> None:
        # why: A signal can arrive while the main thread holds a lock. So the handler only sets
        # a flag, and the next check starts the cleanup.
        nonlocal stop
        stop = True

    handlers = {sig: signal.signal(sig, request_stop) for sig in (signal.SIGINT, signal.SIGTERM)}
    print("Starting the local live stack. Nothing in it calls a model, Firestore or Cloud Run.", flush=True)
    try:
        with TemporaryDirectory(prefix="deploydesk-live-") as temporary:
            _run(args.port, Path(temporary).resolve(), lambda: stop)
    except _Stopped:
        print("Local live stack stopped.", flush=True)
    except (_StackError, ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
