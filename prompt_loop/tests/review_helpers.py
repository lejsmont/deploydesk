"""Rows for the review pages' tests, and a local server for their browser checks."""

from __future__ import annotations

import hashlib
import json
import socket
import threading
import time
from contextlib import contextmanager
from types import SimpleNamespace

import uvicorn

from prompt_loop import history


def _sources(files: SimpleNamespace) -> None:
    files.answers_path.write_text("".join(answer.model_dump_json() + "\n" for answer in files.answers))
    digest = hashlib.sha256(files.answers_path.read_bytes()).hexdigest()
    files.judge_path.write_text("".join(json.dumps(dict(row, artifact_sha256=digest)) + "\n"
                                          for row in files.judges))

def _fields(files: SimpleNamespace) -> dict:
    return dict(groups_file=history.display_path(files.groups_path),
                groups_sha256=hashlib.sha256(files.groups_path.read_bytes()).hexdigest(),
                answer_index=0, question_id="q0", real=True, judge_provider="anthropic",
                judge_model="test-judge", judge_prompt_version="v1")

def _record(files: SimpleNamespace, **overrides: object) -> dict:
    fields = _fields(files)
    fields.update(overrides)
    return history.append_row("problem_decision", history_path=files.history_path, **fields)

@contextmanager
def _live(app):
    """Run Uvicorn on a real loopback port and stop its thread even if the browser check fails."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", log_config=None, access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started and time.monotonic() < deadline:
                threading.Event().wait(0.01)
            assert server.started
            yield f"http://127.0.0.1:{listener.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            assert not thread.is_alive()
