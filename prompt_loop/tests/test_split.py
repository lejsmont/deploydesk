"""Check the held-out draw using temporary copies of the question sets."""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from prompt_loop.tests._commands import _make

ROOT = Path(__file__).resolve().parents[2]


def test_split_records_seed_excludes_defects_and_refuses_second_draw(tmp_path: Path) -> None:
    """Keep six different kinds, all other questions, and refuse replacement."""

    split = importlib.import_module("prompt_loop.split")
    source = tmp_path / "fresh_adjudication.jsonl"
    shutil.copyfile(ROOT / "evals/datasets/fresh_adjudication.jsonl", source)
    exclusions = ROOT / "prompt_loop/data/held_out_exclusions.json"
    working, held_out = split.split_questions(source, exclusions, seed=47)
    working_rows = [json.loads(line) for line in working.read_text().splitlines()]
    held_rows = [json.loads(line) for line in held_out.read_text().splitlines()]
    excluded = set(json.loads(exclusions.read_text())["ids"])
    assert len(held_rows) == 6
    assert len({row["defect_class"] for row in held_rows}) == 6
    assert not excluded.intersection(row["id"] for row in held_rows)
    assert len(working_rows) == 12
    originals = [json.loads(line) for line in source.read_text().splitlines()]
    assert sorted(working_rows + held_rows, key=lambda row: row["id"]) == originals
    for path in (working, held_out):
        meta = json.loads(path.with_suffix(".meta.json").read_text())
        assert meta == {"seed": 47, "source": os.path.relpath(source, ROOT),
                        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                        "exclusions": os.path.relpath(exclusions, ROOT),
                        "exclusions_sha256": hashlib.sha256(exclusions.read_bytes()).hexdigest()}
    before = {path: path.read_bytes() for path in tmp_path.iterdir()}
    with pytest.raises(FileExistsError):
        split.split_questions(source, exclusions, seed=12)
    assert {path: path.read_bytes() for path in tmp_path.iterdir()} == before


def test_every_loop_question_id_has_only_set_prefix_and_number(tmp_path: Path) -> None:
    """Check every drawn id and any real loop files once a person draws them."""

    split = importlib.import_module("prompt_loop.split")
    source = tmp_path / "fresh_adjudication.jsonl"
    shutil.copyfile(ROOT / "evals/datasets/fresh_adjudication.jsonl", source)
    paths = list(split.split_questions(
        source, ROOT / "prompt_loop/data/held_out_exclusions.json", seed=19,
    ))
    paths.extend((ROOT / "evals/datasets").glob("loop_*.jsonl"))
    for path in paths:
        for line in path.read_text().splitlines():
            assert re.fullmatch(r"fresh_[0-9]+", json.loads(line)["id"]), path


@pytest.mark.parametrize("existing", ["loop_working.jsonl", "loop_held_out.jsonl",
                                     "loop_working.meta.json", "loop_held_out.meta.json"])
def test_split_refuses_when_any_output_exists(tmp_path: Path, existing: str) -> None:
    """Even one existing set or receipt prevents a draw from creating more files."""

    split = importlib.import_module("prompt_loop.split")
    path = tmp_path / existing
    path.write_text("keep these bytes")
    with pytest.raises(FileExistsError):
        split.split_questions(tmp_path / "missing.jsonl", tmp_path / "missing.json", seed=5)
    assert list(tmp_path.iterdir()) == [path]
    assert path.read_text() == "keep these bytes"


def test_split_too_few_kinds_refuses_without_output(tmp_path: Path) -> None:
    """Stop before writing when exclusions leave fewer than six different kinds."""

    split = importlib.import_module("prompt_loop.split")
    source = tmp_path / "questions.jsonl"
    source.write_text(json.dumps({"id": "set_1", "question": "Why?", "defect_class": "policy"}))
    exclusions = tmp_path / "excluded.json"
    exclusions.write_text('{"ids": []}')
    with pytest.raises(ValueError, match="fewer than 6"):
        split.split_questions(source, exclusions, seed=3)
    assert not list(tmp_path.glob("loop_*"))


def test_same_seed_draws_same_questions_in_temporary_copies(tmp_path: Path) -> None:
    """The source order and recorded seed reproduce both question sets."""

    split = importlib.import_module("prompt_loop.split")
    contents = []
    for directory in (tmp_path / "first", tmp_path / "second"):
        directory.mkdir()
        source = directory / "questions.jsonl"
        shutil.copyfile(ROOT / "evals/datasets/fresh_adjudication.jsonl", source)
        paths = split.split_questions(source, ROOT / "prompt_loop/data/held_out_exclusions.json", seed=18)
        contents.append([path.read_bytes() for path in paths])
    assert contents[0] == contents[1]


def test_make_split_refuses_second_draw_on_temporary_datasets(tmp_path: Path) -> None:
    """Run the Make target twice in a temporary tree; preserve every first-draw byte."""

    datasets = tmp_path / "evals/datasets"
    datasets.mkdir(parents=True)
    shutil.copyfile(ROOT / "evals/datasets/fresh_adjudication.jsonl", datasets / "fresh_adjudication.jsonl")
    command = ["make", "--no-print-directory", "-f", str(ROOT / "Makefile"), "loop-split",
               f"PYTHON={sys.executable}", "SEED=47"]
    environment = dict(os.environ, PYTHONPATH=f"{ROOT / 'src'}{os.pathsep}{ROOT}")
    first = subprocess.run(command, cwd=tmp_path, env=environment, capture_output=True, text=True,
                           check=False, timeout=30)
    assert first.returncode == 0, first.stderr
    before = {path: path.read_bytes() for path in datasets.iterdir()}
    second = subprocess.run(command, cwd=tmp_path, env=environment, capture_output=True, text=True,
                            check=False, timeout=30)
    assert second.returncode != 0
    assert "refusing to replace" in second.stdout
    assert {path: path.read_bytes() for path in datasets.iterdir()} == before


def test_split_cli_prints_outputs_then_refuses_second_draw(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Show both written paths and explain a refused second draw."""

    split = importlib.import_module("prompt_loop.split")
    source = tmp_path / "questions.jsonl"
    shutil.copyfile(ROOT / "evals/datasets/fresh_adjudication.jsonl", source)
    args = ["--source", str(source), "--seed", "47"]
    assert split.main(args) == 0
    output = capsys.readouterr().out
    assert str(tmp_path / "loop_working.jsonl") in output
    assert str(tmp_path / "loop_held_out.jsonl") in output
    assert split.main(args) == 1
    assert "refusing to replace" in capsys.readouterr().out


def test_split_preserves_each_source_row_byte_for_byte(tmp_path: Path) -> None:
    """Preserve source key order, spacing, Unicode, line endings, and the final newline choice."""

    split = importlib.import_module("prompt_loop.split")
    source = tmp_path / "questions.jsonl"
    rows = [json.loads(line) for line in (ROOT / "evals/datasets/fresh_adjudication.jsonl").read_text().splitlines()]
    lines = [json.dumps({"question": row["question"] + " £", "id": row["id"],
                         "defect_class": row["defect_class"]}, ensure_ascii=False).encode() + b"\r\n"
             for row in rows]
    lines[-1] = lines[-1].rstrip(b"\r\n")
    source.write_bytes(b"\r\n" + b"".join(lines))
    paths = split.split_questions(source, ROOT / "prompt_loop/data/held_out_exclusions.json", seed=47)
    written = [line for path in paths for line in path.read_bytes().splitlines(keepends=True)]
    assert sorted(written) == sorted(lines)


def test_split_message_uses_held_out_count(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The refusal names the required count even when that count changes."""

    split = importlib.import_module("prompt_loop.split")
    monkeypatch.setattr(split, "HELD_OUT_COUNT", 2)
    source = tmp_path / "questions.jsonl"
    source.write_text('{"id":"set_1","question":"Why?","defect_class":"policy"}\n')
    exclusions = tmp_path / "exclusions.json"
    exclusions.write_text('{"ids": []}')
    with pytest.raises(ValueError, match="fewer than 2 eligible defect_class values remain"):
        split.split_questions(source, exclusions, seed=1)


@pytest.mark.parametrize("seed", ["", " ", "bad"])
def test_split_invalid_seed_explains_command(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, seed: str,
) -> None:
    """A missing or unreadable seed stops before any draw and names the correct command."""

    split = importlib.import_module("prompt_loop.split")
    draw = Mock(side_effect=AssertionError("must not draw"))
    monkeypatch.setattr(split, "split_questions", draw)
    assert split.main(["--seed", seed]) == 1
    assert "make loop-split SEED=<number>" in capsys.readouterr().out
    draw.assert_not_called()


def test_make_split_missing_seed_explains_command(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A missing seed names the required value and exits without argparse's error block."""

    result = _make("loop-split", "SEED=")
    assert result.returncode != 0
    assert len(result.stdout.splitlines()) == 1
    assert "SEED is missing" in result.stdout
    assert "make loop-split SEED=<number>" in result.stdout
    assert "Traceback" not in result.stderr
    assert "usage:" not in result.stderr
    with capsys.disabled():
        print(f"Missing seed:\n{result.stdout}", end="")


def test_split_metadata_records_both_inputs_relative_to_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Default absolute inputs become portable repository paths with both hashes."""

    import hashlib

    split = importlib.import_module("prompt_loop.split")
    monkeypatch.setattr(split, "PROJECT_ROOT", tmp_path)
    source = tmp_path / "evals/datasets/fresh_adjudication.jsonl"
    exclusions = tmp_path / "prompt_loop/data/held_out_exclusions.json"
    source.parent.mkdir(parents=True)
    exclusions.parent.mkdir(parents=True)
    source.write_bytes((ROOT / "evals/datasets/fresh_adjudication.jsonl").read_bytes())
    exclusions.write_bytes((ROOT / "prompt_loop/data/held_out_exclusions.json").read_bytes())
    for path in split.split_questions(source, exclusions, seed=12):
        meta = json.loads(path.with_suffix(".meta.json").read_text())
        assert meta == {"seed": 12, "source": "evals/datasets/fresh_adjudication.jsonl",
                        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                        "exclusions": "prompt_loop/data/held_out_exclusions.json",
                        "exclusions_sha256": hashlib.sha256(exclusions.read_bytes()).hexdigest()}


def test_exclusions_match_report_defects_and_name_existing_questions() -> None:
    """Keep every reported defect out of the held-out draw, using only known question ids."""

    exclusions = json.loads((ROOT / "prompt_loop/data/held_out_exclusions.json").read_text())
    questions = [json.loads(line) for line in (ROOT / "evals/datasets/fresh_adjudication.jsonl").read_text().splitlines()]
    known_ids = {row["id"] for row in questions}
    excluded = set(exclusions["ids"])
    assert excluded <= known_ids
    assert exclusions["sources"] == [
        {"report": "evals/reports/2026-10-15-question-categories.md", "column": "defect in any reading"},
        {"report": "evals/reports/2026-10-21-sonnet-5-5-judge-check.md", "column": "judge failure in any run"},
    ]
    report_ids = set()
    for source in exclusions["sources"]:
        source_ids = set()
        for line in (ROOT / source["report"]).read_text().splitlines():
            cells = [cell.strip() for cell in line.split("|")]
            if len(cells) == 5 and cells[2].startswith(source["column"]):
                source_ids.update(re.findall(r"`([^`]+)`", cells[3]))
        assert source_ids, source["report"]
        report_ids.update(source_ids)
    assert excluded == report_ids


@pytest.mark.parametrize("seed", [0, 19, 47])
@pytest.mark.parametrize("extra_exclusion", [False, True])
def test_split_draws_each_eligible_kind_after_exclusions(tmp_path: Path, seed: int, extra_exclusion: bool) -> None:
    """Count eligible questions and kinds from the files, including an additional excluded question."""

    split = importlib.import_module("prompt_loop.split")
    source = tmp_path / "fresh_adjudication.jsonl"
    shutil.copyfile(ROOT / "evals/datasets/fresh_adjudication.jsonl", source)
    exclusions_path = ROOT / "prompt_loop/data/held_out_exclusions.json"
    if extra_exclusion:
        data = json.loads(exclusions_path.read_text())
        rows = [json.loads(line) for line in source.read_text().splitlines()]
        eligible_rows = [row for row in rows if row["id"] not in data["ids"]]
        extra = next(row for row in eligible_rows
                     if sum(other["defect_class"] == row["defect_class"] for other in eligible_rows) > 1)
        data["ids"].append(extra["id"])
        exclusions_path = tmp_path / "exclusions.json"
        exclusions_path.write_text(json.dumps(data))
    excluded = set(json.loads(exclusions_path.read_text())["ids"])
    eligible = [json.loads(line) for line in source.read_text().splitlines()
                if json.loads(line)["id"] not in excluded]
    kinds = {row["defect_class"] for row in eligible}
    working, held_out = split.split_questions(source, exclusions_path, seed=seed)
    drawn = [json.loads(line) for line in held_out.read_text().splitlines()]
    remaining = [json.loads(line) for line in working.read_text().splitlines()
                 if json.loads(line)["id"] not in excluded]
    assert len(remaining) + len(drawn) == len(eligible)
    assert len(drawn) == len(kinds)
    assert {row["defect_class"] for row in drawn} == kinds
    assert not excluded.intersection(row["id"] for row in drawn)
