"""Serve DeployDesk on this computer, with stand-ins for both of its language models.

`python -m deploydesk.offline.stand_in_service --port <n>` serves DeployDesk's own app on
127.0.0.1 only; `--port 0` lets the system choose a free port. It calls no model, so no run
costs money:

- the stand-in answer model replies from the answer key of each of the frozen 53 eval
  questions, and hands off any other question with one fixed reply;
- the stand-in answer-review model accepts every draft on its first reading;
- the search index uses the hash search model. It is built in a temporary folder when the
  service starts, and removed when it stops.

It needs `API_KEY` in its environment. Once it listens, it prints one line on stdout,
`DeployDesk with the stand-in answer model: http://127.0.0.1:<port>`. Its log lines go to
stderr. `make live-serve` starts it as one part of the local live stack.
"""

import argparse
import json
import os
import signal
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from socket import socket
from tempfile import TemporaryDirectory

import uvicorn

from deploydesk import app as service
from deploydesk.config import DEFAULT_LLM_MAX_OUTPUT_TOKENS, PROJECT_ROOT, LLMSettings
from deploydesk.ingest import ingest_corpus
from deploydesk.llm import LLMUsage
from deploydesk.offline.eval import STAND_IN_ANSWER_MODEL_NAME, LabelBackedLLMClient, load_cases
from deploydesk.schema import Answer

_HOST = "127.0.0.1"
_QUESTIONS = PROJECT_ROOT / "evals/datasets/golden_53.jsonl"
_OTHER_QUESTION = (
    "The stand-in answer model hands off every question that isn't one of the frozen 53 eval questions."
)


class _AnswerClient(LabelBackedLLMClient):
    """Reply as the stand-in answer model.

    A question from the frozen 53 eval questions gets the reply its answer key implies. Any
    other question gets one fixed handoff, with no citations.
    """

    def generate(
        self, prompt: str, *, max_output_tokens: int | None = None,
        reply_schema: Mapping[str, object] | None = None,
    ) -> str:
        """Return the reply to one rendered prompt, as JSON, without calling a model."""

        reply_from_key = super().generate
        try:
            return reply_from_key(prompt, max_output_tokens=max_output_tokens, reply_schema=reply_schema)
        except KeyError:
            return Answer(text=_OTHER_QUESTION, citations=[], needs_escalation=True).model_dump_json()


class _ReviewClient:
    """Reply as the stand-in answer-review model: accept every draft on its first reading."""

    @property
    def usage(self) -> LLMUsage:
        """Return zero tokens.

        Known zero counts let the gateway measure the run's cost as $0.00. Unknown counts would
        make it keep the whole reservation.
        """

        return LLMUsage()

    def generate(
        self, prompt: str, *, max_output_tokens: int | None = None,
        reply_schema: Mapping[str, object] | None = None,
    ) -> str:
        """Return an accept verdict that names the chunk ids the draft cites.

        Raises:
            pydantic.ValidationError: If the prompt holds no draft that is a valid answer.
        """

        # why: The renderer escapes these markers inside the question and the draft, so only
        # the template's own marker line can match here.
        _, _, section = prompt.partition("\nDRAFT_START\n")
        draft = Answer.model_validate_json(section.partition("\nDRAFT_END")[0])
        return json.dumps({
            "verdict": "accept",
            "critique": "The stand-in answer-review model accepts the draft.",
            "cited_chunk_ids": [citation.chunk_id for citation in draft.citations],
        })


def _prepare(index: Path) -> None:
    """Build the hash search model's index in `index`, and point the app at both stand-ins."""

    # why: DeployDesk loads `.env` when it starts, but never over a name that is already set.
    # Setting these first keeps `.env` from choosing PostgreSQL, the bge-small search model or a
    # real answer-review model. `POST /query` reads REVIEWER_MODEL itself, so it stays blank there;
    # the streaming route gets the stand-in answer-review model from the overrides below.
    os.environ.update(
        VECTOR_STORE="chroma", EMBEDDINGS="hash", TICKET_REQUEST_STORE="none",
        LOG_ANSWER_TEXT="false", REVIEWER_MODEL="",
    )
    ingest_corpus(chroma_dir=index)
    client = _AnswerClient(load_cases(_QUESTIONS))
    settings = LLMSettings(
        provider="stand-in", model=STAND_IN_ANSWER_MODEL_NAME, api_key="", base_url=None,
        max_output_tokens=DEFAULT_LLM_MAX_OUTPUT_TOKENS, extra_params={},
    )
    service.app.dependency_overrides.update({
        service.get_chroma_dir: lambda: index,
        service.get_llm_client_factory: lambda: lambda: (client, settings),
        service.get_reviewer_client_factory: lambda: _ReviewClient,
    })


class _Server(uvicorn.Server):
    """Print the ready line once the service listens, with the port the system chose."""

    async def startup(self, sockets: list[socket] | None = None) -> None:
        """Start listening, then print the ready line on stdout."""

        await super().startup(sockets=sockets)
        listeners = self.servers[0].sockets
        assert listeners
        port = listeners[0].getsockname()[1]
        print(f"DeployDesk with the stand-in answer model: http://{_HOST}:{port}", flush=True)


def main(argv: Sequence[str] | None = None) -> int:
    """Serve until SIGINT or SIGTERM, then remove the temporary index.

    Returns:
        1 if `API_KEY` is missing or blank, before anything is built; otherwise 0.
    """

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args(argv)
    if not os.environ.get("API_KEY", "").strip():
        print("Set API_KEY in the environment before starting the stand-in service.", file=sys.stderr)
        return 1

    # why: After it shuts down, Uvicorn raises the signal it caught once more. With the default
    # handler, that SIGTERM would end the process before the temporary index is removed. As a
    # KeyboardInterrupt it unwinds the `with` block below, which removes the index. That also
    # holds for a stop that arrives while the index is still being built.
    previous = signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        with TemporaryDirectory(prefix="deploydesk-stand-in-") as temporary:
            _prepare(Path(temporary))
            _Server(uvicorn.Config(
                service.app, host=_HOST, port=args.port, lifespan="on", access_log=False, log_config=None,
            )).run()
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGTERM, previous)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
