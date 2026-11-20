"""Check the parity command with prepared search results and no running services."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import psycopg
import pytest
from src.index_parity import main

from deploydesk import embeddings, ingest, retrieve
from deploydesk.offline import FROZEN_QUESTIONS_PATH, index_parity
from deploydesk.offline.eval import EVAL_RETRIEVE_K
from deploydesk.retrieval.store import IndexLoadRecord
from deploydesk.retrieve import Chunk, candidate_count

_DATABASE_URL = "postgresql://db.fixture.invalid/deploydesk"
_COMPOSE_NETWORK = "fixture-compose_default"
_HOST_ARGS = ("--pgvector-network", _COMPOSE_NETWORK)
_IMAGE_ID = "sha256:parity-image"
_COMMIT = "frozen-questions-commit"
_DATA_VERSION = "a1b2c3d4e5f6"


@dataclass
class _Indexes:
    """Hold the two prepared loads and record the real command's requests."""

    questions: dict[str, str]
    chroma_record: IndexLoadRecord | None
    pgvector_record: IndexLoadRecord | None
    chroma_pools: dict[str, list[str]]
    pgvector_pool: list[str]
    image_id: str = _IMAGE_ID
    container_commands: list[list[str]] = field(default_factory=list)
    search_inputs: dict[str, str] = field(default_factory=dict)
    search_stdout: dict[str, str] = field(default_factory=dict)
    failed_container: str | None = None
    docker_missing: bool = False


@pytest.fixture
def indexes(monkeypatch: pytest.MonkeyPatch) -> _Indexes:
    """Use the frozen question text and give each store the same full pool by default."""

    source = index_parity.PROJECT_ROOT / FROZEN_QUESTIONS_PATH
    rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line]
    questions = {row["id"]: row["question"] for row in rows}
    record = IndexLoadRecord(
        load_name="chunk summaries", extra_file_sha256="matching-summary", embedding_model="bge-small",
        embedding_mode="local", vector_store="chroma", loaded_at=datetime.now(UTC), data_version=_DATA_VERSION,
    )
    pool = [f"policy.md::chunk-{number}" for number in range(candidate_count(EVAL_RETRIEVE_K))]
    prepared = _Indexes(
        questions, record, record.model_copy(update={"vector_store": "pgvector"}),
        dict.fromkeys(questions, pool), pool.copy(),
    )
    monkeypatch.setenv("DATABASE_URL", _DATABASE_URL)

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if command[:2] == ["git", "rev-parse"]:
            return subprocess.CompletedProcess(command, 0, _COMMIT + "\n", "")
        if command[:2] == ["git", "status"]:
            return subprocess.CompletedProcess(command, 0, "?? worktree-file\n", "")
        if command[:3] == ["docker", "image", "inspect"]:
            if prepared.docker_missing:
                raise FileNotFoundError("docker command unavailable")
            return subprocess.CompletedProcess(command, 0, prepared.image_id + "\n", "")
        assert command[:2] == ["docker", "run"]
        assert kwargs["check"] is True
        assert kwargs["capture_output"] is True
        prepared.container_commands.append(command)
        if command[-1] == "src.ingest":
            assert kwargs["input"] is None
            if prepared.failed_container == "load":
                raise subprocess.CalledProcessError(1, command, stderr="database refused the load")
            return subprocess.CompletedProcess(command, 0, f"Ingested {len(pool)} chunks into pgvector.\n", "")

        assert command[-1] == "--image-search"
        store = "chroma" if "VECTOR_STORE=chroma" in command else "pgvector"
        assert isinstance(kwargs["input"], str)
        prepared.search_inputs[store] = kwargs["input"]
        if prepared.failed_container == store:
            raise subprocess.CalledProcessError(1, command, stderr="search failed in the container")
        stdout = prepared.search_stdout.get(store)
        if stdout is None:
            record = prepared.chroma_record if store == "chroma" else prepared.pgvector_record
            pools = prepared.chroma_pools if store == "chroma" else dict.fromkeys(questions, prepared.pgvector_pool)
            stdout = json.dumps({
                "candidates": pools if record is not None else {},
                "load_record": record.model_dump(mode="json") if record is not None else None,
            })
        return subprocess.CompletedProcess(command, 0, stdout, "")

    def unexpected_on_host(*_args: object, **_kwargs: object) -> None:
        pytest.fail("The host tried to load or search an index.")

    monkeypatch.setattr(index_parity.subprocess, "run", run)
    monkeypatch.setattr(index_parity.PgvectorVectorStore, "read_load_record", unexpected_on_host)
    monkeypatch.setattr(index_parity, "retrieve_candidate_pool", unexpected_on_host)
    monkeypatch.setattr(retrieve, "retrieve_candidate_pool", unexpected_on_host)
    monkeypatch.setattr(embeddings, "configured_embedder", unexpected_on_host)
    monkeypatch.setattr(ingest, "configured_embedder", unexpected_on_host)
    return prepared


def _chunks(ids: list[str]) -> list[Chunk]:
    """Give the search command normal retrieval results with the supplied chunk ids."""

    return [Chunk(doc_id="policy.md", chunk_id=chunk_id, text="Policy text", score=0) for chunk_id in ids]


def test_index_parity_reports_every_question_affected_by_a_missing_chunk(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str],
) -> None:
    """Move the next candidate up and fill the pool from just outside the fetch."""

    # why: Put the missing chunk just outside the answer window so a top-window check would pass.
    missing = indexes.pgvector_pool.pop(EVAL_RETRIEVE_K)
    moved_up = indexes.pgvector_pool[EVAL_RETRIEVE_K]
    replacement = "next-policy.md::chunk-0"
    indexes.pgvector_pool.append(replacement)

    assert main(_HOST_ARGS) == 1

    out = capsys.readouterr().out
    assert f"Questions whose candidates differ: {len(indexes.questions)}." in out
    assert [line.removeprefix("Question: ") for line in out.splitlines() if line.startswith("Question: ")] == list(indexes.questions)
    # why: Printed positions start at one, while the missing chunk's list index starts at zero.
    assert f"First differing position: {EVAL_RETRIEVE_K + 1}. Chroma: {missing}. pgvector: {moved_up}." in out
    assert f"Chroma only: {missing}." in out
    assert f"pgvector only: {replacement}." in out


def test_index_parity_fails_when_only_the_order_differs(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str],
) -> None:
    """A swap changes the ranking even when the chunks are identical."""

    indexes.pgvector_pool.reverse()

    assert main(_HOST_ARGS) == 1

    out = capsys.readouterr().out
    assert "First differing position: 1." in out
    assert "Chroma only: (none)." in out
    assert "pgvector only: (none)." in out


def test_index_parity_reports_the_shorter_side_when_the_prefix_matches(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str],
) -> None:
    """A missing chunk at the end is still a difference."""

    missing = indexes.pgvector_pool.pop()

    assert main(_HOST_ARGS) == 1

    out = capsys.readouterr().out
    assert f"First differing position: {candidate_count(EVAL_RETRIEVE_K)}. Chroma: {missing}. pgvector: (none)." in out


def test_index_parity_matches_all_frozen_questions_and_sends_them_on_stdin(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str],
) -> None:
    """Use the frozen questions on both sides and report the exact loads that matched."""

    assert main(_HOST_ARGS) == 0

    captured = capsys.readouterr()
    assert f"Commit: {_COMMIT}" in captured.out
    assert "Uncommitted changes: yes" in captured.out
    assert f"Image id: {_IMAGE_ID}" in captured.out
    assert f"Ingested {candidate_count(EVAL_RETRIEVE_K)} chunks into pgvector." in captured.out
    for side in ("Chroma", "pgvector"):
        assert f"{side} load name: chunk summaries" in captured.out
        assert f"{side} summary file SHA-256: matching-summary" in captured.out
        assert f"{side} search model: bge-small" in captured.out
        assert f"{side} data version: {_DATA_VERSION}" in captured.out
    assert f"Questions compared: {len(indexes.questions)}." in captured.out
    assert "Questions whose candidates differ: 0." in captured.out
    assert "Question: " not in captured.out
    pgvector_options = [
        "--network", _COMPOSE_NETWORK, "-e", "EMBEDDINGS=local",
        "-e", "VECTOR_STORE=pgvector", "-e", "DATABASE_URL",
    ]
    assert indexes.container_commands == [
        ["docker", "run", "--rm", *pgvector_options, _IMAGE_ID, "python", "-m", "src.ingest"],
        [
            "docker", "run", "--rm", "-i", "--network", "none",
            "-e", "EMBEDDINGS=local", "-e", "VECTOR_STORE=chroma",
            _IMAGE_ID, "python", "-m", "src.index_parity", "--image-search",
        ],
        [
            "docker", "run", "--rm", "-i", *pgvector_options,
            _IMAGE_ID, "python", "-m", "src.index_parity", "--image-search",
        ],
    ]
    assert {store: json.loads(payload) for store, payload in indexes.search_inputs.items()} == {
        "chroma": indexes.questions, "pgvector": indexes.questions,
    }


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        ("chroma", "Chroma container failed. Exit code: 1. search failed in the container"),
        ("pgvector", "pgvector container failed. Exit code: 1. search failed in the container"),
        ("load", "Could not load the PostgreSQL index. Exit code: 1. database refused the load"),
        ("docker", "Could not read the Docker image id. docker command unavailable"),
    ],
)
def test_index_parity_refuses_an_unreachable_search_side(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str], failure: str, reason: str,
) -> None:
    """Name the failed service without reporting a partial comparison."""

    if failure == "docker":
        indexes.docker_missing = True
    else:
        indexes.failed_container = failure

    assert main(_HOST_ARGS) == 2

    captured = capsys.readouterr()
    assert captured.err.strip() == f"Index parity check stopped. {reason}"
    assert "Questions compared" not in captured.out
    if failure == "load":
        assert not indexes.search_inputs


def test_index_parity_refuses_when_docker_returns_no_image_id(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str],
) -> None:
    """Stop when Docker cannot identify the image to search."""

    indexes.image_id = ""

    assert main(_HOST_ARGS) == 2
    assert "Docker did not return an image id for deploydesk." in capsys.readouterr().err
    assert not indexes.container_commands


@pytest.mark.parametrize("repeat_question", [False, True])
def test_index_parity_refuses_an_empty_question_set_or_repeated_id(
    indexes: _Indexes, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    repeat_question: bool,
) -> None:
    """Require at least one question and keep every id distinct for reporting."""

    first, *_ = index_parity.load_cases(index_parity.PROJECT_ROOT / FROZEN_QUESTIONS_PATH)
    monkeypatch.setattr(index_parity, "load_cases", lambda _: [first, first] if repeat_question else [])

    assert main(_HOST_ARGS) == 2
    assert "must have unique ids and contain at least one question." in capsys.readouterr().err
    assert not indexes.container_commands


@pytest.mark.parametrize(
    ("network", "url", "reason"),
    [
        ("", _DATABASE_URL, "--pgvector-network is required to reach the test database."),
        (_COMPOSE_NETWORK, "", "DATABASE_URL is required for PostgreSQL-backed features"),
    ],
)
def test_index_parity_refuses_missing_container_settings(
    indexes: _Indexes, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    network: str, url: str, reason: str,
) -> None:
    """Stop before starting a container if it has no way to reach the database."""

    monkeypatch.setenv("DATABASE_URL", url)

    assert main(["--pgvector-network", network]) == 2
    assert reason in capsys.readouterr().err
    assert not indexes.container_commands


@pytest.mark.parametrize("stdout", ["an extra log line", '{"load_record":null,"candidates":{"id":[7]}}'])
@pytest.mark.parametrize(("store", "side"), [("chroma", "Chroma"), ("pgvector", "pgvector")])
def test_index_parity_refuses_container_output_outside_the_json_shape(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str], stdout: str, store: str, side: str,
) -> None:
    """Require a JSON response with candidate ids as strings."""

    indexes.search_stdout[store] = stdout

    assert main(_HOST_ARGS) == 2
    assert f"{side} container output does not match the expected JSON." in capsys.readouterr().err


@pytest.mark.parametrize("malformed_pools", ["missing question", "extra chunk"])
def test_index_parity_refuses_a_container_response_outside_the_requested_search(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str], malformed_pools: str,
) -> None:
    """Reject responses with a missing question or a larger candidate pool than requested."""

    question = next(iter(indexes.questions))
    if malformed_pools == "missing question":
        del indexes.chroma_pools[question]
        reason = "does not contain the requested question ids."
    else:
        indexes.chroma_pools[question] = [*indexes.chroma_pools[question], "extra"]
        reason = "contains too many candidates for a question."

    assert main(_HOST_ARGS) == 2
    assert f"Chroma container output {reason}" in capsys.readouterr().err


@pytest.mark.parametrize(("record", "side"), [("chroma_record", "Chroma"), ("pgvector_record", "pgvector")])
def test_index_parity_refuses_a_missing_load_record(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str], record: str, side: str,
) -> None:
    """Name the store that cannot show what it loaded."""

    setattr(indexes, record, None)

    assert main(_HOST_ARGS) == 2
    captured = capsys.readouterr()
    assert f"{side} load record is missing." in captured.err
    assert "Questions compared" not in captured.out


@pytest.mark.parametrize(
    ("field_name", "label"),
    [
        ("load_name", "load name"),
        ("extra_file_sha256", "summary file SHA-256"),
        ("embedding_model", "search model"),
        ("data_version", "data version"),
    ],
)
def test_index_parity_refuses_different_load_records(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str], field_name: str, label: str,
) -> None:
    """Require the load name, summary hash, search model and data version to match."""

    assert indexes.pgvector_record is not None
    indexes.pgvector_record = indexes.pgvector_record.model_copy(update={field_name: "changed"})

    assert main(_HOST_ARGS) == 2
    captured = capsys.readouterr()
    assert f"pgvector {label}: changed" in captured.out
    assert f"Load records differ in {label}." in captured.err
    assert "Questions compared" not in captured.out


@pytest.mark.parametrize(
    ("record_names", "side"),
    [
        (("chroma_record",), "Chroma"),
        (("pgvector_record",), "pgvector"),
        (("chroma_record", "pgvector_record"), "Chroma"),
    ],
)
def test_index_parity_refuses_empty_data_versions(
    indexes: _Indexes, capsys: pytest.CaptureFixture[str], record_names: tuple[str, ...], side: str,
) -> None:
    """Require a data version on both sides, including when both values are empty."""

    for record_name in record_names:
        record = getattr(indexes, record_name)
        setattr(indexes, record_name, record.model_copy(update={"data_version": ""}))

    assert main(_HOST_ARGS) == 2

    captured = capsys.readouterr()
    assert f"{side} data version: (none)" in captured.out
    assert f"{side} load record has no data version." in captured.err
    assert "Questions compared" not in captured.out


@pytest.mark.parametrize("loaded", [True, False])
@pytest.mark.parametrize("store", ["chroma", "pgvector"])
def test_index_parity_image_writes_only_json_to_stdout(
    indexes: _Indexes, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    loaded: bool, store: str,
) -> None:
    """Read stdin in the image command and keep search messages away from its response."""

    search_text = 'Question with "quotes" and a new\nline'
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"sample": search_text})))
    monkeypatch.setenv("VECTOR_STORE", store)
    record = getattr(indexes, f"{store}_record") if loaded else None
    expected_url = _DATABASE_URL if store == "pgvector" else None

    def read_record(path: Path) -> IndexLoadRecord | None:
        assert store == "chroma"
        assert path == index_parity.DEFAULT_CHROMA_DIR
        return record

    class PgvectorLoad:
        """Read the load record from the database used by the search container."""

        def __init__(self, database_url: str) -> None:
            assert (store, database_url) == ("pgvector", _DATABASE_URL)

        def read_load_record(self) -> IndexLoadRecord | None:
            return record

    def retrieve(query: str, k: int, *, vector_store: str, database_url: str | None) -> list[Chunk]:
        assert loaded
        assert (query, k, vector_store, database_url) == (search_text, EVAL_RETRIEVE_K, store, expected_url)
        print("search diagnostic")
        return _chunks(indexes.pgvector_pool)

    monkeypatch.setattr(index_parity, "read_index_load_record", read_record)
    monkeypatch.setattr(index_parity, "PgvectorVectorStore", PgvectorLoad)
    monkeypatch.setattr(index_parity, "retrieve_candidate_pool", retrieve)

    assert main(["--image-search"]) == 0

    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert result["load_record"] == (record.model_dump(mode="json") if record else None)
    assert result["candidates"] == ({"sample": indexes.pgvector_pool} if loaded else {})
    assert captured.err == ("search diagnostic\n" if loaded else "")


def test_index_parity_image_reports_database_errors_without_the_connection_string(
    indexes: _Indexes, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Keep connection details out of the reason the search container prints."""

    monkeypatch.setenv("VECTOR_STORE", "pgvector")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(indexes.questions)))

    def unavailable(_store: object) -> IndexLoadRecord:
        raise psycopg.OperationalError(_DATABASE_URL)

    monkeypatch.setattr(index_parity.PgvectorVectorStore, "read_load_record", unavailable)

    assert main(["--image-search"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip() == "Index parity check stopped. Could not read the PostgreSQL index (OperationalError)."
