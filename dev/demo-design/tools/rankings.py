"""Rerun one recorded question's search on the local index, and save every chunk's places.

The deep dive "Search the policies" shows one real search. It shows the chunks found, the two
ways they were ranked, the merged list, and the chunks moved down. A scored eval row is the line
that `make eval-live` saves for each question. It keeps only the chunks the search handed
over, so this script runs the same search again and saves each chunk's place at every stage.

It is free. It calls no language model and no network service, and it never downloads the
search model. It reads three things:
- a results file, whose SHA-256 must be the one given;
- the local index in `.chroma`, loaded with the bge-small search model and the summary lines;
- the search's own code in `deploydesk.retrieve`.

The first chunks it finds must match the run's recorded ones exactly: chunk ids, order, base
ranks, scores and text. Otherwise it stops, rather than save a ranking the run didn't make.

For the chunk that the question's answer key names, it also saves the chunk's paragraphs. The
page shows that one chunk in full, so it types no policy text in.

In the file it writes, every code name sits under a key named `ids` or `source`: chunk ids
and document file names. The page prints the words under `shown` and never prints an id.
`tests/test_demo_design.py` checks that no string outside those two keys names code.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from deploydesk.config import configured_embedding_mode
from deploydesk.embeddings import embed_text
from deploydesk.ingest import DEFAULT_CHROMA_DIR, read_index_load_record
from deploydesk.retrieval.chroma_store import ChromaVectorStore
from deploydesk.retrieval.store import IndexLoadRecord

# why: the search returns each chunk's merged score, and keeps the chunk's two places to
# itself. The four underscore helpers are the search's own steps, so the places saved here are
# the ones it used. A copy of their rules in this script could differ from the search, and
# nothing would show it.
from deploydesk.retrieve import (
    _combined_score,
    _lexical_scores,
    _rank_positions,
    _vector_score,
    candidate_count,
    retrieve_candidate_pool,
)
from deploydesk.schema import CaseResult, RetrievalStep, RetrievedChunk

# why: ingest._make_chunk names a chunk "<document>::chunk-<number>", counting from 0.
CHUNK_NUMBER = re.compile(r"::chunk-(\d+)$")


def read_row(results_file: str, sha256: str, question_id: str) -> CaseResult:
    """Return the one row for `question_id` in a results file whose SHA-256 is `sha256`.

    The file holds scored eval rows, one JSON object per line; blank lines are skipped.

    Raises ValueError when:
    - the SHA-256 of the file's exact bytes differs from `sha256`;
    - a line isn't a scored eval row, naming the line;
    - no row, or more than one, has `question_id`.

    Raises OSError if the file can't be read.
    """

    data = Path(results_file).read_bytes()
    found = hashlib.sha256(data).hexdigest()
    if found != sha256:
        raise ValueError(
            f"{Path(results_file).name}: SHA-256 differs. Found: {found}. Expected: {sha256}."
        )
    matches = []
    for number, line in enumerate(data.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = CaseResult.model_validate_json(line)
        except ValidationError as exc:
            raise ValueError(
                f"{Path(results_file).name}:{number}: not a valid scored eval row."
            ) from exc
        if row.case_id == question_id:
            matches.append(row)
    if len(matches) != 1:
        raise ValueError(f"Question {question_id}: matches: {len(matches)}; expected exactly one.")
    return matches[0]


def recorded_search(row: CaseResult) -> RetrievalStep:
    """Return the one search the row recorded, with the chunks it handed over.

    Raises ValueError unless the row holds exactly one search, and that search kept a chunk.
    """

    searches = row.trace.retrieval_steps
    # why: the page shows one search. With two, nothing says which one the page describes.
    if len(searches) != 1:
        raise ValueError(f"Searches in the row: {len(searches)}; expected exactly one.")
    if not searches[0].hits:
        raise ValueError("Chunks the run recorded: 0; nothing to compare the search with.")
    return searches[0]


def check_index(chroma_dir: Path) -> IndexLoadRecord:
    """Return the record of how the local index was loaded, once it suits this page.

    Raises ValueError when:
    - `EMBEDDINGS` isn't `local`, so the question wouldn't go through the bge-small search model;
    - the index has no load record;
    - another search model loaded the index;
    - the index was loaded without the summary lines.
    """

    if configured_embedding_mode() != "local":
        raise ValueError("EMBEDDINGS must be local: the recorded run used the bge-small search model.")
    record = read_index_load_record(chroma_dir)
    if record is None:
        raise ValueError(f"{chroma_dir}: the index has no load record; load the policies first.")
    if record.embedding_mode != "local":
        raise ValueError(
            f"{chroma_dir}: the index was loaded with {record.embedding_model}, "
            "not the bge-small search model."
        )
    # why: ingest.build_load_record saves the summary file's SHA-256 only when the summary
    # lines were loaded. Without them, a chunk's first paragraph isn't a summary line.
    if record.extra_file_sha256 is None:
        raise ValueError(f"{chroma_dir}: the index was loaded without the summary lines.")
    return record


def rank_candidates(query: str, window: int, chroma_dir: Path) -> list[dict[str, Any]]:
    """Return every chunk the search found for `query`, with its place at each stage.

    `window` is the most chunks the search hands over; it asks for `candidate_count(window)`.
    The chunks come in the order the search gives them, after replaced policies moved down.
    Each one holds:
    - `ids`: the code names the search returns, which the page never prints. They are the
      chunk's id as `chunk`, its document as `document`, and the document that replaced it,
      or None, as `replaced_by`;
    - `replaced`, `score` and `text`, as the search returns them;
    - `place_by_meaning` and `place_by_words`: its place in each ranking, counted from 1.
      Chunks with equal scores share a place;
    - `merged_place`: its place once the two rankings are merged;
    - `place_after_move`: its place once replaced policies have moved down.

    Raises ValueError when the two places of a chunk, merged by the search's own rule, don't
    give the score the search returned for it. The search then ranks in a way this script
    doesn't follow. The index's own errors, each a ValueError, pass through.
    """

    final = retrieve_candidate_pool(query, k=window, chroma_dir=chroma_dir, vector_store="chroma")
    found = ChromaVectorStore(chroma_dir).query(embed_text(query), candidate_count(window))
    by_meaning = _rank_positions([_vector_score(candidate.distance) for candidate in found])
    by_words = _rank_positions(_lexical_scores(query, [candidate.text for candidate in found]))
    places = {
        candidate.chunk_id: (meaning, words)
        for candidate, meaning, words in zip(found, by_meaning, by_words, strict=True)
    }
    if len(places) != len(found) or set(places) != {chunk.chunk_id for chunk in final}:
        raise ValueError("The search and this script found different chunks.")
    ranked = []
    for place, chunk in enumerate(final, start=1):
        meaning, words = places[chunk.chunk_id]
        if _combined_score(vector_rank=meaning, lexical_rank=words) != chunk.score:
            raise ValueError(
                f"{chunk.chunk_id}: its two places don't give the score the search returned. "
                "The search has changed how it ranks; change this script to match."
            )
        ranked.append({
            "ids": {
                "chunk": chunk.chunk_id,
                "document": chunk.doc_id,
                "replaced_by": chunk.replaced_by,
            },
            "replaced": chunk.status == "replaced",
            "place_by_meaning": meaning,
            "place_by_words": words,
            "merged_place": chunk.base_rank,
            "place_after_move": place,
            "score": chunk.score,
            "text": chunk.text,
        })
    return ranked


def compare_with_run(candidates: Sequence[dict[str, Any]], hits: Sequence[RetrievedChunk]) -> None:
    """Check that the first chunks of a rerun search are the chunks the run recorded.

    `candidates` come from rank_candidates. `hits` are the chunks the run handed over, in
    order. The two agree when, place by place, the chunk id, the base rank, the score and the
    text are equal. Scores are compared exactly, with no rounding. A hit that recorded no
    text differs from every chunk.

    Raises ValueError, naming the first place that differs. For a chunk id, a base rank or a
    score it gives both values. For a text it gives neither, because a text can be long. When
    the rerun found fewer chunks than the run recorded, it gives the two counts.
    """

    if len(candidates) < len(hits):
        raise ValueError(
            f"Chunks found: {len(candidates)}. Chunks the run recorded: {len(hits)}."
        )
    for place, (candidate, hit) in enumerate(zip(candidates, hits, strict=False), start=1):
        for name, found, recorded in (
            ("chunk id", candidate["ids"]["chunk"], hit.chunk_id),
            ("base rank", candidate["merged_place"], hit.base_rank),
            ("score", candidate["score"], hit.score),
        ):
            if found != recorded:
                raise ValueError(
                    f"Place {place}: {name} differs. Found: {found}. The run recorded: {recorded}."
                )
        # why: a score comes from the chunk's two places alone. Changed wording that keeps
        # every place passes the three checks above, and the page would then show words the
        # run never read.
        if candidate["text"] != hit.text:
            raise ValueError(f"Place {place}: text differs.")


def describe_chunks(candidates: Sequence[dict[str, Any]], row: CaseResult) -> list[dict[str, Any]]:
    """Return the chunks as the page needs them, in the same order.

    Each chunk keeps its ids and places, and gains:
    - `cited` and `expected`: whether the row's answer cites it, and whether the question's
      answer key names it;
    - `paragraph_words`: the word count of each paragraph of the chunk, headings left out;
    - `shown`: the words the page shows for it. They are its document's title as `title`,
      its number within the document, counted from 1, as `chunk`, and its summary line.
      A chunk the answer key names also has `paragraphs`: everything after its summary
      line, in order. Each one holds its words as `text`, and `heading`, which is true for
      a heading. A heading's words come without the "#" marks in front of them.

    A chunk's text starts with its summary line, then a blank line. A document's title is the
    heading that starts with "# ", in one of its chunks. `score` and `text` are left out.

    Raises ValueError for a chunk id that doesn't end in a chunk number, and for a document
    with no title among the chunks found.
    """

    cited = {citation.chunk_id for citation in row.citations}
    expected = set(row.expected_chunk_ids)
    titles: dict[str, str] = {}
    described = []
    for candidate in candidates:
        chunk_id, document = candidate["ids"]["chunk"], candidate["ids"]["document"]
        number = CHUNK_NUMBER.search(chunk_id)
        if number is None:
            raise ValueError(f"{chunk_id}: the chunk id doesn't end in a chunk number.")
        summary, *paragraphs = (
            paragraph.strip() for paragraph in candidate["text"].split("\n\n") if paragraph.strip()
        )
        for paragraph in paragraphs:
            if paragraph.startswith("# "):
                titles[document] = paragraph.removeprefix("# ").strip()
        shown: dict[str, Any] = {"chunk": int(number[1]) + 1, "summary": summary}
        # why: the page shows one chunk in full, to set its summary line apart from the
        # policy's own words. It shows the chunk the answer key names, so only that chunk's
        # paragraphs are saved, and the file stays small.
        if chunk_id in expected:
            shown["paragraphs"] = [
                {"heading": paragraph.startswith("#"), "text": paragraph.lstrip("#").strip()}
                for paragraph in paragraphs
            ]
        described.append({
            **{key: value for key, value in candidate.items() if key not in {"score", "text"}},
            "cited": chunk_id in cited,
            "expected": chunk_id in expected,
            "paragraph_words": [
                len(paragraph.split()) for paragraph in paragraphs if not paragraph.startswith("#")
            ],
            "shown": shown,
        })
    for chunk in described:
        document = chunk["ids"]["document"]
        if document not in titles:
            raise ValueError(f"{document}: no title among the chunks found.")
        # why: the title goes first, so the file reads title, chunk, summary.
        chunk["shown"] = {"title": titles[document], **chunk["shown"]}
    return described


def read_rankings(
    results_file: str, sha256: str, question_id: str, chroma_dir: Path = DEFAULT_CHROMA_DIR,
) -> dict[str, Any]:
    """Return what the page needs: one question's search, rerun and checked against its run.

    The result holds:
    - `source`: the results file's name and SHA-256, the question id, the search model that
      loaded the index, and the SHA-256 of the summary file loaded with it. It keeps only
      the file's name, because a full path can carry a home folder's user name;
    - `search_query`: the exact text the run searched for;
    - `handed_over`: how many chunks the run handed to the answer model;
    - `shown`: the question, as the page shows it;
    - `candidates`: every chunk found, from describe_chunks.

    Raises ValueError for every stop that read_row, check_index, recorded_search,
    rank_candidates, compare_with_run and describe_chunks describe. Raises OSError if the
    results file can't be read.
    """

    row = read_row(results_file, sha256, question_id)
    search = recorded_search(row)
    index = check_index(chroma_dir)
    # why: the row doesn't save how many chunks the search was asked for. It hands over that
    # many whenever the index holds enough, so the count it handed over stands in for it.
    candidates = rank_candidates(search.query, len(search.hits), chroma_dir)
    compare_with_run(candidates, search.hits)
    return {
        "source": {
            "results_file": Path(results_file).name,
            "results_sha256": sha256,
            "question_id": question_id,
            "search_model": index.embedding_model,
            "summaries_sha256": index.extra_file_sha256,
        },
        "search_query": search.query,
        "handed_over": len(search.hits),
        "shown": {"question": row.question},
        "candidates": describe_chunks(candidates, row),
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Write the rankings as JSON, print four counts and the file written, and return 0.

    `argv` holds RESULTS, --sha256, --question and --out; None reads the command line. The
    file is written only after every check passes. On a ValueError, OSError or RuntimeError,
    prints one line on stderr and returns 1; any other exception isn't caught. A missing
    argument exits through argparse, with its usage message.
    """

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results")
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--question", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        report = read_rankings(args.results, args.sha256, args.question)
        output = Path(args.out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    # why: embeddings raises RuntimeError when the search model's library isn't installed.
    except (ValueError, OSError, RuntimeError) as exc:
        print(str(exc).replace("\n", " ").replace("\r", " "), file=sys.stderr)
        return 1
    chunks = report["candidates"]
    moved = sum(chunk["place_after_move"] != chunk["merged_place"] for chunk in chunks
                if chunk["replaced"])
    print(f"Chunks found: {len(chunks)}.")
    print(f"Chunks matching the run's recorded order: {report['handed_over']}.")
    print(f"Replaced chunks moved down: {moved}.")
    print(f"Chunks the answer cites: {sum(chunk['cited'] for chunk in chunks)}.")
    print(f"Written: {args.out}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
