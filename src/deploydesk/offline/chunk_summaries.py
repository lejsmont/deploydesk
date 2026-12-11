"""Add a model-written summary line for each corpus chunk that has none, keeping every saved line."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

from deploydesk.chunk_summary_file import (
    DEFAULT_CHUNK_SUMMARIES_PATH,
    ChunkSummaryBatch,
    ChunkSummaryFile,
    ChunkSummaryFileError,
    ChunkSummaryRecord,
    ChunkSummarySource,
    StaleChunkSummaryError,
    chunk_text_sha256,
    load_chunk_summary_file,
    write_chunk_summary_file,
)
from deploydesk.config import (
    configured_answerer_llm_settings,
    configured_llm_model,
    configured_llm_truncation_max_output_tokens,
    load_local_env,
)
from deploydesk.ingest import DEFAULT_CORPUS_DIR, chunk_document, load_corpus_docs
from deploydesk.llm import LLMClient, LLMTruncationError, build_llm_client
from deploydesk.prompting import SUMMARY_PROMPT_MARKERS as SUMMARY_PROMPT_MARKERS
from deploydesk.prompting import render_prompt

logger = logging.getLogger(__name__)
# why: One ordinary call plus one cut-off retry; remeasure repeated cut-offs and paid
# summary cost before increasing this allowance or changing the printed maximum.
# why: A third call repeats the same prompt at the same retry limit, adding cost without more room.
MAX_SUMMARY_CALLS_PER_CHUNK = 2


class PaidChunkSummaryGenerationNotConfirmedError(ValueError):
    """Raised when a caller has not explicitly confirmed the paid model calls."""


class ChunkSummaryGenerationError(RuntimeError):
    """Raised when a model client fails before returning one summary line."""


@dataclass
class _SummaryRun:
    """Hold the files and chunks checked before a preview or a confirmed run."""

    output_path: Path
    documents: Mapping[str, str]
    corpus_sha256: str
    drop_document: str | None
    saved: ChunkSummaryFile | None
    kept: list[ChunkSummaryRecord]
    checkpoint: ChunkSummaryFile | None
    pending: list[dict[str, str]]

    @property
    def checkpoint_path(self) -> Path:
        """Return the restart file path beside this run's output."""

        return chunk_summary_checkpoint_path(self.output_path)


def chunk_summary_checkpoint_path(output_path: Path) -> Path:
    """Return the restart file kept beside a requested summary output.

    Args:
        output_path: Final JSONL destination selected by the caller.

    Returns:
        The sibling path used to retain completed paid calls.
    """

    return output_path.with_name(output_path.name + ".partial")


def write_model_chunk_summaries(
    *,
    corpus_dir: Path,
    output_path: Path,
    paid_api_confirmed: bool,
    client: LLMClient | None = None,
    model: str | None = None,
    written_at: datetime | None = None,
    drop_document: str | None = None,
    output: TextIO | None = None,
) -> Path:
    """Keep current summary lines and ask the model for each line still needed.

    Args:
        corpus_dir: Directory containing the source Markdown documents.
        output_path: Final JSONL path replaced only after all calls succeed.
        paid_api_confirmed: Explicit marker set by the person running the command.
        client: Optional client override, supplied together with its model identifier.
        model: Model identifier for the client override. Omit both to use command settings.
        written_at: Timestamp for the new batch, converted to UTC.
        drop_document: Filename whose summary lines to replace, if it has no first batch lines.
        output: Optional stream for the call counts before any call, then the output path
            and the number of calls made.

    Returns:
        The completed output path. A failed run keeps prior successful calls in
        the sibling ``.partial`` file for the next run.

    Raises:
        PaidChunkSummaryGenerationNotConfirmedError: If the human marker is absent.
        ValueError: If model, retry room, call allowance, or corpus settings are invalid.
        ChunkSummaryGenerationError: If a call or its one larger cut-off retry fails.
        RuntimeError: If the model returns no usable summary text.
        ChunkSummaryFileError: If saved summary lines, the drop, or the restart file fail checks.
        OSError: If the file cannot be written.

    Assumes:
        Each request receives the whole source document and one marked chunk from it.
    """

    require_paid_chunk_summary_confirmation(paid_api_confirmed)
    if (client is None) != (model is None):
        raise ValueError("Supply the model client and its model name together.")
    model = model.strip() if model is not None else None
    if model == "":
        raise ValueError("chunk-summary model must not be blank")
    started_at = written_at or datetime.now(UTC)
    if started_at.tzinfo is None:
        raise ValueError("written_at must include a timezone")
    _check_call_allowance()
    run = _prepare_run(corpus_dir, output_path, drop_document)
    if output is not None:
        _print_call_counts(run, output)

    model_calls = 0
    try:
        settings = None
        if model is not None:
            active_model = model
        elif run.pending:
            settings = configured_answerer_llm_settings(role="summary")
            active_model = settings.model
        elif run.checkpoint is not None or run.saved is None:
            active_model = configured_llm_model()
        else:
            active_model = None
        _check_checkpoint_model(run, active_model)
        if settings is not None:
            client = build_llm_client(settings)

        batch = _new_or_restarted_batch(run, active_model, started_at)
        if run.pending:
            assert client is not None and batch is not None
            ordinary_limit = getattr(client, "max_output_tokens", None)
            retry_limit = configured_llm_truncation_max_output_tokens(
                ordinary_limit=ordinary_limit if isinstance(ordinary_limit, int) else None,
            )
            if run.checkpoint is None:
                # why: Check that the restart file is writable before paying for any replies.
                write_chunk_summary_file(run.checkpoint_path, source=batch.source, summaries=[])
            for chunk in run.pending:
                chunk_id = chunk["chunk_id"]
                prompt = _summary_prompt(
                    document=run.documents[chunk["doc_id"]],
                    chunk=chunk["text"],
                )
                try:
                    for attempt in range(MAX_SUMMARY_CALLS_PER_CHUNK):
                        model_calls += 1
                        try:
                            # why: Only a cut-off reply needs more room than the ordinary request.
                            response = (
                                client.generate(prompt) if attempt == 0
                                else client.generate(prompt, max_output_tokens=retry_limit)
                            )
                        except LLMTruncationError:
                            if attempt + 1 == MAX_SUMMARY_CALLS_PER_CHUNK:
                                raise
                            logger.info(
                                "chunk_summary_truncation_retry",
                                extra={"chunk_id": chunk_id, "max_output_tokens": retry_limit},
                            )
                            continue
                        break
                except Exception as exc:
                    logger.warning(
                        "chunk_summary_model_call_failed",
                        extra={"chunk_id": chunk_id, "error_type": type(exc).__name__},
                    )
                    # why: Provider exceptions can expose the prompt and policy text.
                    raise ChunkSummaryGenerationError(
                        f"model call failed for chunk {chunk_id!r}: {type(exc).__name__}"
                    ) from exc
                batch.summaries.append(
                    ChunkSummaryRecord(
                        chunk_id=chunk_id,
                        doc_id=chunk["doc_id"],
                        summary=_one_line_summary(response),
                        chunk_sha256=chunk_text_sha256(chunk["text"]),
                    )
                )
                write_chunk_summary_file(
                    run.checkpoint_path, source=batch.source, summaries=batch.summaries,
                )
        changed = _finish_run(run, batch)
        if output is not None:
            if changed:
                print(f"Wrote chunk summaries to {output_path}.", file=output)
            else:
                print(f"Chunk summaries already match the corpus at {output_path}.", file=output)
        return output_path
    finally:
        # why: A run that stops partway has still paid for its calls, and a restart counts only
        # its own. So the person needs this number whether or not the run succeeds.
        if output is not None:
            print(f"Model calls made in this run: {model_calls}.", file=output)


def _prepare_run(corpus_dir: Path, output_path: Path, drop_document: str | None) -> _SummaryRun:
    """Find current lines and saved calls before working out which chunks still need a call."""

    documents = load_corpus_docs(corpus_dir)
    # why: Hash and split the same text even if someone edits a document during the run.
    chunks = [
        chunk for doc_id, text in documents.items() for chunk in chunk_document(doc_id, text)
    ]
    corpus_sha256 = _corpus_sha256(documents)
    saved = load_chunk_summary_file(output_path) if output_path.exists() else None
    checkpoint_path = chunk_summary_checkpoint_path(output_path)
    checkpoint = load_chunk_summary_file(checkpoint_path) if checkpoint_path.exists() else None
    if _checkpoint_is_published(saved, checkpoint, corpus_sha256, chunks):
        # why: A stop after publication can leave the finished batch in the restart file.
        if checkpoint is not None and drop_document == checkpoint.source.drop_document:
            drop_document = None
        checkpoint = None
        logger.info(
            "chunk_summary_restart_already_written",
            extra={"output_path": str(output_path), "restart_path": str(checkpoint_path)},
        )
    kept = _kept_summaries(saved, chunks, drop_document)
    covered_ids = {record.chunk_id for record in kept}
    if checkpoint is not None:
        _validate_checkpoint(
            checkpoint,
            checkpoint_path=checkpoint_path,
            chunks=chunks,
            corpus_sha256=corpus_sha256,
            drop_document=drop_document,
            kept_ids=covered_ids,
        )
        covered_ids.update(record.chunk_id for record in checkpoint.summaries)
    return _SummaryRun(
        output_path=output_path,
        documents=documents,
        corpus_sha256=corpus_sha256,
        drop_document=drop_document,
        saved=saved,
        kept=kept,
        checkpoint=checkpoint,
        pending=[chunk for chunk in chunks if chunk["chunk_id"] not in covered_ids],
    )


def _kept_summaries(
    saved: ChunkSummaryFile | None,
    chunks: Sequence[Mapping[str, str]],
    drop_document: str | None,
) -> list[ChunkSummaryRecord]:
    """Protect the first batch, then check the kept lines against the current chunks."""

    summaries = saved.summaries if saved is not None else []
    first_ids = set(saved.batches[0].chunk_ids) if saved is not None else set()
    if drop_document is not None:
        dropped = [record for record in summaries if record.doc_id == drop_document]
        if not dropped:
            raise ChunkSummaryFileError(f"No saved summary lines for document {drop_document!r}.")
        if any(record.chunk_id in first_ids for record in dropped):
            raise ChunkSummaryFileError(
                f"Cannot drop summary lines for {drop_document!r}. The first batch names this document."
            )

    kept = [record for record in summaries if record.doc_id != drop_document]
    chunks_by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
    for record in kept:
        chunk = chunks_by_id.get(record.chunk_id)
        if (
            chunk is not None
            and chunk["doc_id"] == record.doc_id
            and chunk_text_sha256(chunk["text"]) == record.chunk_sha256
        ):
            continue
        if record.chunk_id in first_ids:
            raise _changed_first_batch_document(record.doc_id)
        raise StaleChunkSummaryError(
            f"Summary lines for {record.doc_id!r} no longer match its chunks. "
            f"Use --drop-document {record.doc_id!r} to drop those lines."
        )
    # why: Appending a paragraph can add a chunk without changing any saved chunk hash.
    first_docs = {record.doc_id for record in kept if record.chunk_id in first_ids}
    kept_ids = {record.chunk_id for record in kept}
    for chunk in chunks:
        if chunk["doc_id"] in first_docs and chunk["chunk_id"] not in kept_ids:
            raise _changed_first_batch_document(chunk["doc_id"])
    return kept


def _changed_first_batch_document(doc_id: str) -> StaleChunkSummaryError:
    """Tell the person running the command to restore a first-batch document's text."""

    return StaleChunkSummaryError(
        f"Existing document {doc_id!r} changed. Restore the document text used by the first batch."
    )


def _check_call_allowance() -> None:
    """Report invalid call settings before checking the corpus or contacting the model."""

    if MAX_SUMMARY_CALLS_PER_CHUNK <= 0:
        raise ValueError("MAX_SUMMARY_CALLS_PER_CHUNK must be positive")


def _new_or_restarted_batch(
    run: _SummaryRun, model: str | None, started_at: datetime,
) -> ChunkSummaryFile | None:
    """Reuse saved calls, or prepare the source record for a new batch."""

    if run.checkpoint is not None:
        return run.checkpoint
    if not run.pending and run.saved is not None:
        return None
    source = ChunkSummarySource(
        written_by="model",
        model=model,
        written_on=started_at.astimezone(UTC).date(),
        corpus_sha256=run.corpus_sha256,
        drop_document=run.drop_document,
    )
    return ChunkSummaryFile(source=source, summaries=[])


def _finish_run(run: _SummaryRun, batch: ChunkSummaryFile | None) -> bool:
    """Publish the completed file and report whether its output changed."""

    new_summaries = batch.summaries if batch is not None else []
    if (
        run.saved is not None
        and run.saved.source.corpus_sha256 == run.corpus_sha256
        and run.drop_document is None
        and not new_summaries
    ):
        run.checkpoint_path.unlink(missing_ok=True)
        return False
    source = _finished_source(run, batch)
    summaries = [*run.kept, *new_summaries]
    original = run.saved.summary_lines if run.saved is not None else {}
    write_chunk_summary_file(
        run.output_path,
        source=source,
        summaries=summaries,
        preserved_lines={record.chunk_id: original[record.chunk_id] for record in run.kept},
    )
    run.checkpoint_path.unlink(missing_ok=True)
    logger.info(
        "chunk_summaries_written",
        extra={
            "chunk_count": len(summaries),
            "document_count": len(run.documents),
            "new_chunk_count": len(new_summaries),
            "model": batch.source.model if batch is not None else None,
            "drop_document": run.drop_document,
            "output_path": str(run.output_path),
        },
    )
    return True


def _finished_source(run: _SummaryRun, batch: ChunkSummaryFile | None) -> ChunkSummarySource:
    """Keep each batch's author and date for the lines that will be in the output."""

    if batch is not None and (run.saved is None or not run.saved.summaries):
        return batch.source.model_copy(update={"drop_document": None})
    assert run.saved is not None
    source = run.saved.source
    kept_ids = {record.chunk_id for record in run.kept}
    later_batches: list[ChunkSummaryBatch] = []
    for previous in source.later_batches:
        remaining = [chunk_id for chunk_id in previous.chunk_ids if chunk_id in kept_ids]
        if remaining:
            later_batches.append(previous.model_copy(update={"chunk_ids": remaining}))
    if batch is not None and batch.summaries:
        later_batches.append(batch.batches[0])
    return source.model_copy(
        update={"corpus_sha256": run.corpus_sha256, "later_batches": later_batches},
    )


def require_paid_chunk_summary_confirmation(confirmed: bool) -> None:
    """Stop before any model call unless a person confirmed the paid run.

    Args:
        confirmed: Marker supplied by the command's human-only flag.

    Raises:
        PaidChunkSummaryGenerationNotConfirmedError: If ``confirmed`` is false.
    """

    if not confirmed:
        raise PaidChunkSummaryGenerationNotConfirmedError(
            "paid chunk-summary generation requires --confirm-paid-api"
        )


def main(
    argv: Sequence[str] | None = None,
    *,
    output: TextIO | None = None,
    error: TextIO | None = None,
) -> int:
    """Generate the corpus chunk-summary data file from the command line.

    Args:
        argv: Command-line arguments excluding the executable name.
        output: Stream for the call counts, the output path and the number of calls
            made.
        error: Stream for configuration, confirmation, model, or file errors.

    Returns:
        Process-style exit code: ``0`` on success and ``1`` when generation stops.
    """

    load_local_env()
    parsed = _parse_args(argv)
    out = output or sys.stdout
    err = error or sys.stderr
    try:
        if parsed.count:
            _check_call_allowance()
            run = _prepare_run(parsed.corpus_dir, parsed.output, parsed.drop_document)
            if run.checkpoint is not None:
                _check_checkpoint_model(run, configured_llm_model())
            _print_call_counts(run, out)
            return 0
        write_model_chunk_summaries(
            corpus_dir=parsed.corpus_dir,
            output_path=parsed.output,
            paid_api_confirmed=parsed.confirm_paid_api,
            drop_document=parsed.drop_document,
            output=out,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(str(exc), file=err)
        return 1
    except Exception as exc:
        logger.error(
            "chunk_summary_command_failed",
            extra={"error_type": type(exc).__name__},
        )
        print(f"chunk-summary command failed: {type(exc).__name__}", file=err)
        return 1

    return 0


def _print_call_counts(run: _SummaryRun, output: TextIO) -> None:
    """Show the remaining chunks and the largest possible call count before any request."""

    count = len(run.pending)
    print(f"Chunks without a summary line: {count}.", file=output)
    print(
        f"Maximum model calls with cut-off retries: {count * MAX_SUMMARY_CALLS_PER_CHUNK}.",
        file=output,
        flush=True,
    )


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse the paths, the count and drop flags, and the paid-run confirmation flag."""

    parser = argparse.ArgumentParser(
        description="Ask a paid model for the summary lines the corpus still needs."
    )
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_CHUNK_SUMMARIES_PATH)
    parser.add_argument(
        "--count",
        action="store_true",
        help="Print the number of model calls without reading credentials or calling a model.",
    )
    parser.add_argument(
        "--drop-document",
        metavar="FILENAME",
        help="Replace this document's summary lines if it has no lines in the first batch.",
    )
    parser.add_argument(
        "--confirm-paid-api",
        action="store_true",
        help="Confirm that a person approved paid calls for the missing summary lines.",
    )
    return parser.parse_args(argv)


def _summary_prompt(*, document: str, chunk: str) -> str:
    """Build the model request with the whole document and selected chunk marked."""

    return render_prompt("summary", {"document": document, "chunk": chunk})


def _one_line_summary(response: str) -> str:
    """Turn model whitespace into one nonblank line without changing its words."""

    summary = " ".join(response.split())
    if not summary:
        raise RuntimeError("model returned a blank chunk summary")
    return summary


def _restart_instructions(path: Path) -> str:
    """Explain how to start a new batch when a previous run cannot continue."""

    return f"Move or delete {path}, then rerun the command to start a new paid batch."


def _check_checkpoint_model(run: _SummaryRun, model: str | None) -> None:
    """Refuse to finish a batch with a model other than the one that started it."""

    if run.checkpoint is not None and run.checkpoint.source.model != model:
        raise ChunkSummaryFileError(
            f"chunk-summary restart file was written by {run.checkpoint.source.model!r}, "
            f"not {model!r}. {_restart_instructions(run.checkpoint_path)}"
        )


def _checkpoint_is_published(
    saved: ChunkSummaryFile | None,
    checkpoint: ChunkSummaryFile | None,
    corpus_sha256: str,
    chunks: Sequence[Mapping[str, str]],
) -> bool:
    """Recognize the completed batch if the output was replaced before restart-file cleanup."""

    if (
        saved is None
        or checkpoint is None
        or not checkpoint.summaries
        or checkpoint.source.later_batches
        or checkpoint.source.written_by != "model"
        or saved.source.corpus_sha256 != corpus_sha256
        or checkpoint.source.corpus_sha256 != corpus_sha256
        or saved.summary_lines.keys() != {chunk["chunk_id"] for chunk in chunks}
        or saved.batches[-1] != checkpoint.batches[0]
    ):
        return False
    return all(saved.summary_lines[chunk_id] == line for chunk_id, line in checkpoint.summary_lines.items())


def _validate_checkpoint(
    checkpoint: ChunkSummaryFile,
    *,
    checkpoint_path: Path,
    chunks: Sequence[Mapping[str, str]],
    corpus_sha256: str,
    drop_document: str | None,
    kept_ids: set[str],
) -> None:
    """Check saved replies against the current corpus, drop option, and kept lines."""

    source = checkpoint.source
    summaries = checkpoint.summaries
    recovery_message = _restart_instructions(checkpoint_path)
    if source.written_by != "model" or source.later_batches:
        raise ChunkSummaryFileError(f"chunk-summary restart file must hold one model batch. {recovery_message}")
    if source.corpus_sha256 != corpus_sha256:
        raise StaleChunkSummaryError(
            f"chunk-summary restart file was written from different corpus text. {recovery_message}"
        )
    if source.drop_document != drop_document:
        raise ChunkSummaryFileError(
            f"chunk-summary restart file used a different --drop-document option. {recovery_message}"
        )
    chunks_by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
    unknown_ids = sorted(record.chunk_id for record in summaries if record.chunk_id not in chunks_by_id)
    if unknown_ids:
        raise ChunkSummaryFileError(
            "chunk-summary restart file has unknown chunk ids: "
            + ", ".join(unknown_ids)
            + f". {recovery_message}"
        )
    for summary in summaries:
        chunk = chunks_by_id[summary.chunk_id]
        if summary.doc_id != chunk["doc_id"]:
            raise ChunkSummaryFileError(
                f"chunk-summary restart {summary.chunk_id!r} names document {summary.doc_id!r}, "
                f"not {chunk['doc_id']!r}. {recovery_message}"
            )
        if summary.chunk_sha256 != chunk_text_sha256(chunk["text"]):
            raise StaleChunkSummaryError(
                f"chunk-summary restart {summary.chunk_id!r} was written for different text."
                f" {recovery_message}"
            )
        if summary.chunk_id in kept_ids:
            raise ChunkSummaryFileError(
                f"chunk-summary restart file would replace a kept line for {summary.chunk_id!r}. "
                f"{recovery_message}"
            )


def _corpus_sha256(documents: Mapping[str, str]) -> str:
    """Return one hash for every document name and exact text in a writer input."""

    serialized = json.dumps(
        documents,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
