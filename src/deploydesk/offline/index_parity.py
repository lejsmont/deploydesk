"""Compare Chroma and pgvector candidate pools from containers of one image."""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
from collections.abc import Sequence
from contextlib import redirect_stdout
from itertools import zip_longest

import psycopg
from pydantic import BaseModel, TypeAdapter, ValidationError

from deploydesk.config import (
    PROJECT_ROOT,
    VectorStoreName,
    configured_database_url,
    configured_vector_store,
)
from deploydesk.ingest import DEFAULT_CHROMA_DIR, read_index_load_record
from deploydesk.offline import FROZEN_QUESTIONS_PATH
from deploydesk.offline.eval import EVAL_RETRIEVE_K, load_cases
from deploydesk.retrieval.pgvector_store import PgvectorVectorStore
from deploydesk.retrieval.store import IndexLoadRecord
from deploydesk.retrieve import candidate_count, retrieve_candidate_pool

logger = logging.getLogger(__name__)

# why: Recheck the Makefile, docs/running.md and the tests before changing these exit codes.
_MATCH = 0  # why: The shell's success code. docs/running.md names all three codes.
_DIFFER = 1  # why: Make shows it as Error 1, so a reader can tell a difference from a refusal.
_REFUSED = 2  # why: argparse's code for bad input. The Makefile's setup steps exit with it too.

_LOAD_FIELDS = {
    "load_name": "load name",
    "extra_file_sha256": "summary file SHA-256",
    "embedding_model": "search model",
    "data_version": "data version",
}


class _ImageSearch(BaseModel, extra="forbid", strict=True):
    """Carry the image's ordered chunk ids and the load record that goes with them."""

    load_record: IndexLoadRecord | None
    candidates: dict[str, list[str]]


def main(argv: Sequence[str] | None = None) -> int:
    """Load and compare the indexes in Docker, or write one store's search results as JSON.

    Args:
        argv: Command arguments, or the shell arguments when omitted. The host passes the
            Compose network. The image worker reads question ids and text from standard input.

    Returns:
        0 for matching pools or a successful image worker, 1 for differing pools, and
        2 when a prerequisite or the image response is missing or invalid.

    Raises:
        SystemExit: If argparse handles help or rejects the arguments.
    """

    parser = argparse.ArgumentParser(description="Compare the Docker and PostgreSQL candidate pools.")
    parser.add_argument("--pgvector-network", default="", help="Compose network for the PostgreSQL containers.")
    parser.add_argument("--image-search", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        if args.image_search:
            _write_image_search()
            return _MATCH
        return _compare_indexes(args.pgvector_network)
    except psycopg.Error as exc:
        # why: A connection error can include the connection string and its password, so print
        # only the error's type.
        return _refuse(f"Could not read the PostgreSQL index ({type(exc).__name__}).", exc)
    except (OSError, RuntimeError, ValueError) as exc:
        return _refuse(str(exc), exc)


def _compare_indexes(network: str) -> int:
    """Load PostgreSQL and compare both indexes using the same image."""

    commit = _command_output(["git", "rev-parse", "HEAD"], "Could not read the commit.").strip()
    changes = _command_output(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        "Could not check for uncommitted changes.",
    )
    print(f"Commit: {commit}")
    print(f"Uncommitted changes: {'yes' if changes else 'no'}")
    image_id = _command_output(
        ["docker", "image", "inspect", "--format", "{{.Id}}", "deploydesk"],
        "Could not read the Docker image id.",
    ).strip()
    if not image_id:
        raise ValueError("Docker did not return an image id for deploydesk.")
    print(f"Image id: {image_id}")

    cases = load_cases(PROJECT_ROOT / FROZEN_QUESTIONS_PATH)
    questions = {case.id: case.question for case in cases}
    if not questions or len(questions) != len(cases):
        raise ValueError("The frozen 53 eval questions must have unique ids and contain at least one question.")

    if not network.strip():
        raise ValueError("--pgvector-network is required to reach the test database.")
    # why: Docker copies DATABASE_URL from this process by name, so stop here if it isn't set.
    configured_database_url()
    local_model = ["-e", "EMBEDDINGS=local"]
    # why: Pass the URL by variable name so it stays out of Docker's command arguments.
    pgvector_options = ["--network", network, *local_model, "-e", "VECTOR_STORE=pgvector", "-e", "DATABASE_URL"]
    # why: Ingest creates the search tables itself. Only make test-pgvector's integration tests
    # need the governance step's ticket request tables.
    load_output = _command_output(
        ["docker", "run", "--rm", *pgvector_options, image_id, "python", "-m", "src.ingest"],
        "Could not load the PostgreSQL index.",
    )
    print(load_output, end="")

    chroma = _search_image(
        image_id, questions, side="Chroma",
        options=["--network", "none", *local_model, "-e", "VECTOR_STORE=chroma"],
    )
    pgvector = _search_image(image_id, questions, side="pgvector", options=pgvector_options)
    chroma_record, pgvector_record = chroma.load_record, pgvector.load_record
    _print_load_record("Chroma", chroma_record)
    _print_load_record("pgvector", pgvector_record)
    if chroma_record is None or pgvector_record is None:
        side = "Chroma" if chroma_record is None else "pgvector"
        raise ValueError(f"{side} load record is missing.")

    # why: An empty data version identifies no files, even when both records agree.
    for side, record in (("Chroma", chroma_record), ("pgvector", pgvector_record)):
        if not record.data_version:
            raise ValueError(f"{side} load record has no data version.")

    for field, label in _LOAD_FIELDS.items():
        if getattr(chroma_record, field) != getattr(pgvector_record, field):
            raise ValueError(f"Load records differ in {label}.")

    return _print_comparison(chroma.candidates, pgvector.candidates)


def _command_output(command: list[str], failure: str, *, stdin: str | None = None) -> str:
    """Run a command in the checkout and return only its standard output.

    Raises ValueError, whose message starts with ``failure``, when the command can't start,
    exits non-zero, or prints text that can't be decoded.
    """

    try:
        completed = subprocess.run(
            command, input=stdin, capture_output=True, text=True, check=True, cwd=PROJECT_ROOT,
        )
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"{failure} Exit code: {exc.returncode}. {exc.stderr.strip()}".rstrip()) from exc
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"{failure} {exc}") from exc
    return completed.stdout


def _search_image(
    image_id: str, questions: dict[str, str], *, side: str, options: list[str],
) -> _ImageSearch:
    """Send questions on standard input and check that the container returns each question's pool."""

    # why: Run the inspected image by id so a later tag change cannot change what we search.
    output = _command_output(
        [
            "docker", "run", "--rm", "-i", *options,
            image_id, "python", "-m", "src.index_parity", "--image-search",
        ],
        f"{side} container failed.",
        stdin=json.dumps(questions),
    )
    try:
        result = _ImageSearch.model_validate_json(output)
    except ValidationError as exc:
        raise ValueError(f"{side} container output does not match the expected JSON.") from exc
    if result.load_record is not None and result.candidates.keys() != questions.keys():
        raise ValueError(f"{side} container output does not contain the requested question ids.")
    if any(len(ids) > candidate_count(EVAL_RETRIEVE_K) for ids in result.candidates.values()):
        raise ValueError(f"{side} container output contains too many candidates for a question.")
    return result


def _write_image_search() -> None:
    """Search the configured store in the container and reserve stdout for the response."""

    questions: dict[str, str] = TypeAdapter(dict[str, str]).validate_json(sys.stdin.read(), strict=True)
    # why: A library that prints during the search would otherwise break the JSON on stdout.
    with redirect_stdout(sys.stderr):
        store = configured_vector_store()
        database_url = configured_database_url() if store == "pgvector" else None
        record = (
            PgvectorVectorStore(database_url).read_load_record()
            if database_url is not None else read_index_load_record(DEFAULT_CHROMA_DIR)
        )
        candidates = _search_questions(questions, store, database_url=database_url) if record is not None else {}
    print(_ImageSearch(load_record=record, candidates=candidates).model_dump_json())


def _search_questions(
    questions: dict[str, str], store: VectorStoreName, *, database_url: str | None = None,
) -> dict[str, list[str]]:
    """Return all candidate chunk ids for each question, in rank order, as the eval ranks them."""

    return {
        question_id: [
            chunk.chunk_id for chunk in retrieve_candidate_pool(
                question, k=EVAL_RETRIEVE_K, vector_store=store, database_url=database_url,
            )
        ]
        for question_id, question in questions.items()
    }


def _print_load_record(side: str, record: IndexLoadRecord | None) -> None:
    """Print the recorded load details that must agree across the two stores."""

    if record is None:
        print(f"{side} load record: missing")
        return
    for field, label in _LOAD_FIELDS.items():
        print(f"{side} {label}: {getattr(record, field) or '(none)'}")


def _print_comparison(chroma: dict[str, list[str]], pgvector: dict[str, list[str]]) -> int:
    """Report the first differing position and all chunks unique to each pool."""

    differences = [question_id for question_id in pgvector if chroma[question_id] != pgvector[question_id]]
    print(f"Questions compared: {len(pgvector)}.")
    print(f"Questions whose candidates differ: {len(differences)}.")
    for question_id in differences:
        left, right = chroma[question_id], pgvector[question_id]
        # why: Use the same one-based positions as the eval's wanted chunk ranks.
        for position, (left_id, right_id) in enumerate(zip_longest(left, right), start=1):
            if left_id != right_id:
                print(f"Question: {question_id}")
                print(
                    f"First differing position: {position}. Chroma: {left_id or '(none)'}. "
                    f"pgvector: {right_id or '(none)'}.",
                )
                break
        print(f"Chroma only: {', '.join(chunk_id for chunk_id in left if chunk_id not in right) or '(none)'}.")
        print(f"pgvector only: {', '.join(chunk_id for chunk_id in right if chunk_id not in left) or '(none)'}.")
    return _DIFFER if differences else _MATCH


def _refuse(reason: str, error: Exception) -> int:
    """Print why the check stopped and keep that outcome distinct from differences."""

    logger.info("index_parity_refused", extra={"error_type": type(error).__name__})
    print(f"Index parity check stopped. {reason}", file=sys.stderr)
    return _REFUSED
