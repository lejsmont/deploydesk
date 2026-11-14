"""Tests for the script that reruns one recorded search and saves every chunk's places.

No test reads the local index or loads the bge-small search model. A stand-in index returns
five hand-made chunks, and the search's own code ranks them. The chunks are chosen so that
each place can be worked out by hand:
- the old notice is closest in meaning and holds every word of the question;
- two chunks hold none of the question's words, so they share a place in the word ranking;
- the old notice is replaced by the new notice, which is among the chunks found.

Each row starts from `evals/results/sample-case-result.jsonl`, a committed scored eval row.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

import deploydesk.retrieve as retrieve_module
from deploydesk.ingest import write_index_load_record
from deploydesk.retrieval.store import Candidate
from deploydesk.schema import CaseResult

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "dev/demo-design/tools/rankings.py"
KEPT = ROOT / "dev/demo-design/deep-dive/search/rankings.json"
SPEC = importlib.util.spec_from_file_location("demo_rankings", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
rankings = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rankings)

QUERY = "lantern refund window"
OLD, NEW, OTHER = "old-notice.md", "new-notice.md", "other-note.md"
FOUND = [
    Candidate(OLD, f"{OLD}::chunk-0", "Old summary.\n\n# Former notice\n\n"
              "lantern refund window lantern", 0.10, "replaced", NEW),
    Candidate(NEW, f"{NEW}::chunk-0", "New summary.\n\n# Current notice\n\nrefund terms apply\n\n"
              "## More\n\nthree more words", 0.20),
    Candidate(NEW, f"{NEW}::chunk-1", "Second summary.\n\nordinary words only here", 0.30),
    Candidate(OTHER, f"{OTHER}::chunk-0", "Other summary.\n\n# Other note\n\nnothing matching", 0.40),
    Candidate(OTHER, f"{OTHER}::chunk-1", "Fifth summary.\n\nwindow lantern", 0.50),
]
# The places worked out by hand, in the order after the old notice moves down:
# chunk id, place by meaning, place by words, merged place.
EXPECTED = [
    (f"{NEW}::chunk-0", 2, 3, 2),
    (f"{OTHER}::chunk-1", 5, 2, 3),
    (f"{NEW}::chunk-1", 3, 4, 4),
    (f"{OTHER}::chunk-0", 4, 4, 5),
    (f"{OLD}::chunk-0", 1, 1, 1),
]
TEXTS = {candidate.chunk_id: candidate.text for candidate in FOUND}


class _Index:
    """A stand-in for the local index: every search finds the same hand-made chunks."""

    found = FOUND

    def __init__(self, chroma_dir: Path) -> None:
        self.chroma_dir = chroma_dir

    def query(self, embedding: list[float], n_results: int) -> list[Candidate]:
        return list(self.found[:n_results])


@pytest.fixture
def index(monkeypatch):
    """Put the stand-in index in place of the local one, for the search and for the script."""
    monkeypatch.delenv("EMBEDDINGS", raising=False)
    monkeypatch.setattr(_Index, "found", FOUND)
    monkeypatch.setattr(retrieve_module, "ChromaVectorStore", _Index)
    monkeypatch.setattr(rankings, "ChromaVectorStore", _Index)
    return _Index


def _score(meaning: int, words: int) -> float:
    """Return the merged score for two places, as retrieve.py's docstring defines it."""
    return 1.0 / (60 + meaning) + 1.0 / (60 + words)


def _row(hits=EXPECTED[:2], searches=1, texts=TEXTS) -> CaseResult:
    """Return a row whose one search handed over `hits`, citing the first and expecting the second.

    `texts` gives each hit's recorded text by chunk id; a hit it leaves out recorded none.
    """
    raw = json.loads((ROOT / "evals/results/sample-case-result.jsonl").read_text())
    step = {"query": QUERY, "hits": [
        {"doc_id": chunk_id.split("::")[0], "chunk_id": chunk_id, "rank": rank,
         "score": _score(meaning, words), "score_method": "reciprocal_rank_fusion",
         "base_rank": merged, "text": texts.get(chunk_id)}
        for rank, (chunk_id, meaning, words, merged) in enumerate(hits, start=1)
    ]}
    raw["case_id"] = "lantern-question"
    raw["question"] = "Which lantern refund window applies?"
    raw["trace"]["retrieval_steps"] = [step] * searches
    raw["citations"] = [{"doc_id": NEW, "chunk_id": f"{NEW}::chunk-0"}]
    raw["expected_chunk_ids"] = [f"{OTHER}::chunk-1"]
    return CaseResult.model_validate(raw)


def _results(tmp_path: Path, *rows: CaseResult) -> tuple[Path, str]:
    """Write `rows` as a results file, and return its path and SHA-256."""
    results = tmp_path / "rows.jsonl"
    results.write_text("".join(row.model_dump_json() + "\n" for row in rows))
    return results, hashlib.sha256(results.read_bytes()).hexdigest()


def _load_record(chroma_dir: Path, monkeypatch, *, mode="local", summaries=True) -> None:
    """Save a load record saying the index was loaded in `mode`, with or without summary lines."""
    chroma_dir.mkdir(exist_ok=True)
    summary_file = chroma_dir / "summaries.jsonl"
    summary_file.write_text("{}\n")
    monkeypatch.setenv("EMBEDDINGS", mode)
    write_index_load_record(
        chroma_dir, load_name="chunk summaries" if summaries else "plain",
        extra_file=summary_file if summaries else None, vector_store="chroma",
        loaded_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


@pytest.fixture
def local_run(index, tmp_path, monkeypatch):
    """Set up a whole run: the stand-in index, its load record, and local mode with no model.

    Returns the index folder, which the script reads in place of `.chroma`.
    """
    chroma_dir = tmp_path / "chroma"
    _load_record(chroma_dir, monkeypatch)
    # why: local mode would load the bge-small search model. The stand-in index ignores the
    # question's numbers, so any list does.
    for module in (retrieve_module, rankings):
        monkeypatch.setattr(module, "embed_text", lambda text: [0.0])
    monkeypatch.setattr(rankings, "DEFAULT_CHROMA_DIR", chroma_dir)
    # why: read_rankings took its default folder when the script was loaded.
    monkeypatch.setattr(rankings.read_rankings, "__defaults__", (chroma_dir,))
    return chroma_dir


def test_rank_candidates_gives_each_chunk_its_place_at_every_stage(index, tmp_path):
    """Each chunk gets its place by meaning and by words, its merged place, and its place
    after the old notice moves down. Two chunks with no matching word share place 4."""
    ranked = rankings.rank_candidates(QUERY, 2, tmp_path)
    assert [(chunk["ids"]["chunk"], chunk["place_by_meaning"], chunk["place_by_words"],
             chunk["merged_place"]) for chunk in ranked] == EXPECTED
    assert [chunk["place_after_move"] for chunk in ranked] == [1, 2, 3, 4, 5]
    assert (ranked[-1]["ids"], ranked[-1]["replaced"]) == (
        {"chunk": f"{OLD}::chunk-0", "document": OLD, "replaced_by": NEW}, True,
    ), "the old notice must be marked replaced, with the notice that replaced it"
    assert not any(chunk["replaced"] for chunk in ranked[:-1])
    assert ranked[0]["score"] == _score(2, 3) and ranked[0]["text"] == FOUND[1].text


def test_rank_candidates_stops_when_the_search_ranks_another_way(index, tmp_path, monkeypatch):
    """If the script's word ranking no longer gives the search's scores, it stops.

    The plant: the script's copy of the word ranking scores every chunk zero.
    """
    monkeypatch.setattr(rankings, "_lexical_scores", lambda query, texts: [0.0] * len(texts))
    with pytest.raises(ValueError, match="two places don't give the score the search returned"):
        rankings.rank_candidates(QUERY, 2, tmp_path)


def test_rank_candidates_stops_when_the_two_searches_find_different_chunks(index, tmp_path, monkeypatch):
    """The script searches once more for the two places. Another set of chunks stops it."""

    class _Changed(_Index):
        found = FOUND[:4] + [Candidate(OTHER, f"{OTHER}::chunk-2", "Sixth summary.\n\nwindow", 0.5)]

    monkeypatch.setattr(rankings, "ChromaVectorStore", _Changed)
    with pytest.raises(ValueError, match="found different chunks"):
        rankings.rank_candidates(QUERY, 2, tmp_path)


def test_compare_with_run_accepts_the_recorded_chunks(index, tmp_path):
    """The rerun's first chunks equal the run's: same ids, order, base ranks, scores and text."""
    ranked = rankings.rank_candidates(QUERY, 2, tmp_path)
    rankings.compare_with_run(ranked, _row().trace.retrieval_steps[0].hits)


@pytest.mark.parametrize("hits,message", [
    ([EXPECTED[1], EXPECTED[0]],
     f"Place 1: chunk id differs. Found: {NEW}::chunk-0. The run recorded: {OTHER}::chunk-1."),
    ([EXPECTED[0], (f"{OTHER}::chunk-1", 5, 2, 9)],
     "Place 2: base rank differs. Found: 3. The run recorded: 9."),
    ([(f"{NEW}::chunk-0", 2, 4, 2)],
     f"Place 1: score differs. Found: {_score(2, 3)}. The run recorded: {_score(2, 4)}."),
    (EXPECTED + [(f"{OTHER}::chunk-2", 6, 6, 6)], "Chunks found: 5. Chunks the run recorded: 6."),
])
def test_compare_with_run_names_the_first_difference(index, tmp_path, hits, message):
    """A swapped order, another base rank, another score, or a missing chunk stops the
    script. For a changed value, the message names the place and both values. For a missing
    chunk, it gives both counts."""
    ranked = rankings.rank_candidates(QUERY, 2, tmp_path)
    with pytest.raises(ValueError) as stopped:
        rankings.compare_with_run(ranked, _row(hits).trace.retrieval_steps[0].hits)
    assert str(stopped.value) == message


@pytest.mark.parametrize("recorded", ["window Lantern", None])
def test_compare_with_run_stops_on_other_text_without_printing_it(index, tmp_path, recorded):
    """A hit whose text differs from the rerun chunk's stops the script, though its id, base
    rank and score all match. So does a hit that recorded no text.

    The plant: the second hit's text has one capital letter changed. The word ranking ignores
    capitals, so every place and score stays the same. The message names the place and
    prints neither text.
    """
    ranked = rankings.rank_candidates(QUERY, 2, tmp_path)
    second = EXPECTED[1][0]
    changed = {**TEXTS, second: TEXTS[second].replace("window lantern", recorded)
               if recorded else None}
    with pytest.raises(ValueError) as stopped:
        rankings.compare_with_run(ranked, _row(texts=changed).trace.retrieval_steps[0].hits)
    assert str(stopped.value) == "Place 2: text differs."


def test_read_row_returns_the_question_row(tmp_path):
    """The row comes back when the file's SHA-256 matches; blank lines are skipped."""
    other = _row().model_copy(update={"case_id": "another-question"})
    results = tmp_path / "rows.jsonl"
    results.write_text("\n" + other.model_dump_json() + "\n\n" + _row().model_dump_json() + "\n")
    sha = hashlib.sha256(results.read_bytes()).hexdigest()
    assert rankings.read_row(str(results), sha, "lantern-question") == _row()


def test_read_row_stops_on_another_sha256(tmp_path):
    """One changed byte gives another SHA-256, and the script stops before reading a row."""
    results, sha = _results(tmp_path, _row())
    results.write_text(results.read_text() + "\n")
    found = hashlib.sha256(results.read_bytes()).hexdigest()
    with pytest.raises(ValueError) as stopped:
        rankings.read_row(str(results), sha, "lantern-question")
    assert str(stopped.value) == f"rows.jsonl: SHA-256 differs. Found: {found}. Expected: {sha}."


def test_read_row_stops_on_a_line_that_is_not_a_row(tmp_path):
    """A line that isn't a scored eval row stops the script, even after the question's row."""
    results = tmp_path / "rows.jsonl"
    results.write_text(_row().model_dump_json() + '\n{"case_id": "broken"}\n')
    sha = hashlib.sha256(results.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="rows.jsonl:2: not a valid scored eval row"):
        rankings.read_row(str(results), sha, "lantern-question")


@pytest.mark.parametrize("count", [0, 2])
def test_read_row_stops_unless_one_row_matches(tmp_path, count):
    """The question must be in exactly one row. None, or two, stops the script."""
    results, sha = _results(tmp_path, *[_row()] * count)
    with pytest.raises(ValueError, match=f"matches: {count}; expected exactly one"):
        rankings.read_row(str(results), sha, "lantern-question")


@pytest.mark.parametrize("searches", [0, 2])
def test_recorded_search_stops_unless_the_row_made_one_search(searches):
    """The page shows one search, so a row with none, or with two, stops the script."""
    with pytest.raises(ValueError, match=f"Searches in the row: {searches}; expected exactly one"):
        rankings.recorded_search(_row(searches=searches))


def test_recorded_search_stops_when_the_search_kept_no_chunk():
    """A search that handed over nothing leaves nothing to compare, so the script stops."""
    with pytest.raises(ValueError, match="Chunks the run recorded: 0"):
        rankings.recorded_search(_row(hits=[]))


def test_recorded_search_returns_the_search():
    """The one search comes back with its query and the chunks it handed over."""
    search = rankings.recorded_search(_row())
    assert search.query == QUERY and [hit.chunk_id for hit in search.hits] == [
        EXPECTED[0][0], EXPECTED[1][0]]


def test_check_index_returns_the_load_record(tmp_path, monkeypatch):
    """An index loaded in local mode with the summary lines passes, and its record comes back."""
    _load_record(tmp_path, monkeypatch)
    record = rankings.check_index(tmp_path)
    assert record.embedding_model == "BAAI/bge-small-en-v1.5"
    assert record.extra_file_sha256 == hashlib.sha256(b"{}\n").hexdigest()


@pytest.mark.parametrize("fault,message", [
    ("hash setting", "EMBEDDINGS must be local"),
    ("no record", "the index has no load record"),
    ("hash index", "the index was loaded with deploydesk-token-hash-v1"),
    ("no summaries", "the index was loaded without the summary lines"),
])
def test_check_index_stops_on_each_wrong_set_up(tmp_path, monkeypatch, fault, message):
    """Each set-up the recorded run didn't use stops the script. One is the hash search model,
    for the question or for the index. The others are no load record, and an index without
    summary lines."""
    if fault != "no record":
        _load_record(tmp_path, monkeypatch, mode="hash" if fault == "hash index" else "local",
                     summaries=fault != "no summaries")
    monkeypatch.setenv("EMBEDDINGS", "hash" if fault == "hash setting" else "local")
    with pytest.raises(ValueError, match=message):
        rankings.check_index(tmp_path)


def test_describe_chunks_adds_the_words_the_page_shows(index, tmp_path):
    """Each chunk gains its document's title, its number, its summary line and its paragraph
    sizes. A title found in one chunk names every chunk of that document. Only the chunk the
    answer key names keeps its paragraphs."""
    described = rankings.describe_chunks(rankings.rank_candidates(QUERY, 2, tmp_path), _row())
    assert [chunk["shown"] for chunk in described] == [
        {"title": "Current notice", "chunk": 1, "summary": "New summary."},
        {"title": "Other note", "chunk": 2, "summary": "Fifth summary.",
         "paragraphs": [{"heading": False, "text": "window lantern"}]},
        {"title": "Current notice", "chunk": 2, "summary": "Second summary."},
        {"title": "Other note", "chunk": 1, "summary": "Other summary."},
        {"title": "Former notice", "chunk": 1, "summary": "Old summary."},
    ]
    assert described[0]["paragraph_words"] == [3, 3], "headings must be left out of the sizes"
    assert [(chunk["cited"], chunk["expected"]) for chunk in described[:3]] == [
        (True, False), (False, True), (False, False)]
    assert all("text" not in chunk and "score" not in chunk for chunk in described)
    assert described[4]["place_by_meaning"] == 1, "the places must be kept"


def test_describe_chunks_saves_the_expected_chunks_headings_without_their_marks(index, tmp_path):
    """The chunk the answer key names keeps every paragraph after its summary line, in order.
    A heading is marked as one, and loses the "#" marks in front of its words."""
    row = _row().model_copy(update={"expected_chunk_ids": [f"{NEW}::chunk-0"]})
    described = rankings.describe_chunks(rankings.rank_candidates(QUERY, 2, tmp_path), row)
    assert described[0]["shown"]["paragraphs"] == [
        {"heading": True, "text": "Current notice"},
        {"heading": False, "text": "refund terms apply"},
        {"heading": True, "text": "More"},
        {"heading": False, "text": "three more words"},
    ]
    assert all("paragraphs" not in chunk["shown"] for chunk in described[1:])


@pytest.mark.parametrize("change,message", [
    ({"chunk": f"{NEW}::part-one"}, "the chunk id doesn't end in a chunk number"),
    ({"document": "untitled.md"}, "untitled.md: no title among the chunks found"),
])
def test_describe_chunks_stops_without_a_chunk_number_or_a_title(index, tmp_path, change, message):
    """A chunk id with no number, or a document with no title among the chunks, stops it."""
    ranked = rankings.rank_candidates(QUERY, 2, tmp_path)
    ranked[2] = {**ranked[2], "ids": {**ranked[2]["ids"], **change}}
    with pytest.raises(ValueError, match=message):
        rankings.describe_chunks(ranked, _row())


def test_main_writes_the_rankings_and_prints_counts(local_run, tmp_path, capsys):
    """The command saves the source, the question and every chunk, and prints the counts."""
    results, sha = _results(tmp_path, _row())
    output = tmp_path / "new/rankings.json"
    assert rankings.main([str(results), "--sha256", sha, "--question", "lantern-question",
                          "--out", str(output)]) == 0
    report = json.loads(output.read_text())
    assert report["source"] == {
        "results_file": "rows.jsonl", "results_sha256": sha, "question_id": "lantern-question",
        "search_model": "BAAI/bge-small-en-v1.5",
        "summaries_sha256": hashlib.sha256(b"{}\n").hexdigest(),
    }
    assert report["search_query"] == QUERY and report["handed_over"] == 2
    assert report["shown"] == {"question": "Which lantern refund window applies?"}
    assert [chunk["ids"]["chunk"] for chunk in report["candidates"]] == [item[0] for item in EXPECTED]
    assert capsys.readouterr().out.splitlines() == [
        "Chunks found: 5.", "Chunks matching the run's recorded order: 2.",
        "Replaced chunks moved down: 1.", "Chunks the answer cites: 1.", f"Written: {output}.",
    ]


@pytest.mark.parametrize("failure", ["sha256", "order", "read", "write", "set-up"])
def test_main_failure_prints_one_line_and_keeps_the_file(local_run, tmp_path, capsys, monkeypatch, failure):
    """Each stop prints one line on stderr and returns 1.

    Unless the output path itself can't be written, a file already there stays as it was.
    """
    hits = [EXPECTED[1], EXPECTED[0]] if failure == "order" else EXPECTED[:2]
    results, sha = _results(tmp_path, _row(hits))
    output = tmp_path / "existing.json"
    output.write_text("keep this")
    if failure == "sha256":
        sha = "0" * 64
    elif failure == "read":
        results.unlink()
    elif failure == "write":
        output = tmp_path
    elif failure == "set-up":
        monkeypatch.setenv("EMBEDDINGS", "hash")
    assert rankings.main([str(results), "--sha256", sha, "--question", "lantern-question",
                          "--out", str(output)]) == 1
    printed = capsys.readouterr()
    assert len(printed.err.splitlines()) == 1, "failures must print one line"
    assert printed.out == ""
    assert (tmp_path / "existing.json").read_text() == "keep this"


def test_make_target_passes_the_kept_run_and_uses_the_local_search_model(tmp_path):
    """The target names the script, the run's file, SHA-256 and question, and the page's file.

    It sets local mode and the Chroma index. The kept rankings file names the same run.
    """
    executable, captured = tmp_path / "capture", tmp_path / "captured.json"
    executable.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\nfrom pathlib import Path\n"
        f"Path({str(captured)!r}).write_text(json.dumps([sys.argv[1:], "
        "os.environ['EMBEDDINGS'], os.environ['VECTOR_STORE']]))\n"
    )
    executable.chmod(0o755)
    result = subprocess.run(["make", "--no-print-directory", "demo-rankings", f"PYTHON={executable}"],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    arguments, embeddings, store = json.loads(captured.read_text())
    assert (embeddings, store) == ("local", "chroma")
    script, results, flag_sha, sha, flag_question, question, flag_out, output = arguments
    assert (script, flag_sha, flag_question, flag_out, output) == (
        "dev/demo-design/tools/rankings.py", "--sha256", "--question", "--out",
        "dev/demo-design/deep-dive/search/rankings.json")
    source = json.loads(KEPT.read_text())["source"]
    assert (source["results_file"], source["results_sha256"], source["question_id"]) == (
        Path(results).name, sha, question), "the kept file must come from the run the target names"


def test_kept_rankings_hold_whole_rankings():
    """In the kept file, the places after the move count from 1, with none missing. The merged
    places are the same numbers in another order, and every chunk has its shown words. One
    chunk is the expected one, and it alone has its paragraphs."""
    report = json.loads(KEPT.read_text())
    chunks = report["candidates"]
    places = list(range(1, len(chunks) + 1))
    assert [chunk["place_after_move"] for chunk in chunks] == places
    assert sorted(chunk["merged_place"] for chunk in chunks) == places
    assert all(1 <= chunk[key] <= len(chunks) for chunk in chunks
               for key in ("place_by_meaning", "place_by_words"))
    assert 0 < report["handed_over"] <= len(chunks)
    assert report["shown"]["question"].strip()
    assert all(str(value).strip() for chunk in chunks for value in chunk["shown"].values())
    for chunk in chunks:
        # The page shows the expected chunk in full, so only that chunk keeps its paragraphs.
        words = {"title", "chunk", "summary"} | ({"paragraphs"} if chunk["expected"] else set())
        assert set(chunk["shown"]) == words
        assert all(paragraph["text"].strip() for paragraph in chunk["shown"].get("paragraphs", []))
    assert sum(chunk["expected"] for chunk in chunks) == 1, "the page shows one chunk in full"
