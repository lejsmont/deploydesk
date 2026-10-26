"""Check a person's category choices, and count failures per category from saved answers.

`import` checks every choice before it replaces the tags file. `rates` reads saved runs and a
person's judgments of them; it makes no model call and no network request.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, ValidationError

from deploydesk.config import project_root_from

logger = logging.getLogger(__name__)
PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_DATASETS = PROJECT_ROOT / "evals" / "datasets"
DEFAULT_RESULTS = PROJECT_ROOT / "evals" / "results"
DEFAULT_ADJUDICATIONS = PROJECT_ROOT / "evals" / "adjudications"
DEFAULT_LABELS = PROJECT_ROOT / "evals" / "labels"
DEFAULT_TAGS = DEFAULT_DATASETS / "question_categories_v1.jsonl"
# why: Twelve characters match the judgment file names; before shortening, check local runs stay distinct.
HASH_DISPLAY_LENGTH = 12


class _Category(BaseModel):
    id: str
    label: str
    kind: Literal["intent", "topic", "fallback"]
    documents: list[str] = []
    covers: str | None = None


class CategoryList(BaseModel):
    """Category definitions in precedence order, with the version imports must match."""

    version: StrictInt
    categories: list[_Category]
    documents_without_topic: list[str]


class _Question(BaseModel):
    id: str
    category: str | None = None
    expected_docs: list[str] = []
    expects_escalation: StrictBool | None = None


class _Choice(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    id: str
    category: str
    decided: bool
    proposed: str
    basis: Literal["rule", "judgment"]
    note: str


class _Tag(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    id: str
    category: str
    proposed: str
    proposed_by: Literal["rule", "claude"]
    note: str


class _Handoff(BaseModel):
    needs_escalation: StrictBool


class _Review(BaseModel):
    reviewed_draft: _Handoff


class _Trace(BaseModel):
    reviews: list[_Review] = []


class _RunRow(BaseModel):
    case_id: str
    runner: str
    # why: Runner and question ids alone choose a run; a bad `passed` then stops the count, never drops the run.
    passed: object = None
    needs_escalation: object = None
    answer: object = None
    trace: object = None


class _Judgment(BaseModel):
    # why: Only the fields the counts use; reusing the review page's model would tie these counts to its checks.
    case_id: str
    artifact_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    # why: Positions start at zero, matching the review page's saved answer_index.
    answer_index: StrictInt | None = Field(default=None, ge=0)
    claims_supported: Literal["supported", "unsupported", "uncertain"] | None = None
    escalation_necessary: Literal["necessary", "unnecessary", "uncertain"] | None = None
    initial_claims_supported: Literal["supported", "unsupported", "uncertain"] | None = None


@dataclass
class _SavedRun:
    path: Path
    sha256: str
    rows: list[_RunRow]
    problem: str | None = None


@dataclass
class Reading:
    """The questions a person graded in one saved run, grouped by result.

    Where a grade covers the first draft, the groups describe that draft. Each set holds a
    question once, and one question can have both kinds of defect.
    """

    path: Path
    unsupported: set[str] = field(default_factory=set)
    wrong_handoff: set[str] = field(default_factory=set)
    supported: set[str] = field(default_factory=set)
    correct_handoff: set[str] = field(default_factory=set)

    @property
    def defects(self) -> set[str]:
        """Return questions with an unsupported claim or a wrong handoff decision."""
        return self.unsupported | self.wrong_handoff


@dataclass
class CategoryReport:
    """Counts and file evidence used to render a category report without writing files."""

    categories: CategoryList
    tags: dict[str, _Tag]
    comparison_ids: set[str]
    fresh_ids: set[str]
    failed_any: set[str]
    failed_newest: set[str]
    key_wrong: set[str]
    readings: list[Reading]
    used: list[_SavedRun]
    skipped: list[tuple[_SavedRun, str]]
    newest_run: Path


def _json_rows(data: bytes, path: Path) -> list[dict[str, Any]]:
    rows = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"{path}: JSONL rows must be objects")
    return rows


def load_categories(path: Path = DEFAULT_DATASETS / "categories_v1.json") -> CategoryList:
    """Read the category list; raise ValueError for invalid or repeated definitions."""
    categories = CategoryList.model_validate_json(path.read_bytes())
    ids = [category.id for category in categories.categories]
    documents = categories.documents_without_topic + [
        doc for category in categories.categories for doc in category.documents
    ]
    if not ids or len(ids) != len(set(ids)) or len(documents) != len(set(documents)):
        raise ValueError(f"{path}: empty category list, repeated category id, or repeated document")
    return categories


def _questions(datasets_dir: Path) -> tuple[list[_Question], list[_Question]]:
    groups = [
        [_Question.model_validate(row) for row in _json_rows(path.read_bytes(), path)]
        for path in (
            datasets_dir / "comparison_53.jsonl", datasets_dir / "fresh_adjudication.jsonl",
        )
    ]
    ids = [question.id for group in groups for question in group]
    if len(ids) != len(set(ids)):
        raise ValueError("question sets contain a repeated id")
    comparison, fresh = groups
    return comparison, fresh


def rule_tags(
    categories: CategoryList, *, datasets_dir: Path = DEFAULT_DATASETS,
) -> dict[str, str]:
    """Propose comparison tags from test type and first expected document.

    Fresh and adversarial questions receive no rule tag. An unknown expected
    document raises ValueError instead of guessing a category.
    """
    comparison, _ = _questions(datasets_dir)
    topics = {
        doc: category.id for category in categories.categories if category.kind == "topic"
        for doc in category.documents
    }
    tags: dict[str, str] = {}
    for question in comparison:
        if question.category == "adversarial":
            continue
        if question.category == "out_of_scope":
            tags[question.id] = "out_of_scope"
        elif question.expected_docs:
            # why: Only the first expected document defines this experiment's rule tag.
            document = question.expected_docs[0]
            if document not in topics:
                raise ValueError(f"{question.id}: first expected document has no topic: {document}")
            tags[question.id] = topics[document]
        else:
            raise ValueError(f"{question.id}: no first expected document for a rule tag")
    return tags


def _checked_tags(
    rows: Sequence[dict[str, Any]], categories: CategoryList, datasets_dir: Path,
    *, choices: bool,
) -> list[_Tag]:
    comparison, fresh = _questions(datasets_dir)
    questions = comparison + fresh
    known = {question.id for question in questions}
    allowed = {category.id for category in categories.categories}
    proposed = rule_tags(categories, datasets_dir=datasets_dir)
    tags: dict[str, _Tag] = {}
    for row in rows:
        question_id = row.get("id", "<missing id>")
        try:
            if choices:
                choice = _Choice.model_validate(row)
                if choice.decided is not True:
                    raise ValueError("decided must be true")
                tag = _Tag(id=choice.id, category=choice.category, proposed=choice.proposed,
                           proposed_by="rule" if choice.basis == "rule" else "claude",
                           note=choice.note)
            else:
                tag = _Tag.model_validate(row)
            if tag.id not in known:
                raise ValueError("unknown question id")
            if tag.id in tags:
                raise ValueError("repeated question id")
            if tag.category not in allowed or tag.proposed not in allowed:
                raise ValueError("category or proposed value is not in the category list")
            if tag.proposed_by == "rule":
                if tag.id not in proposed:
                    raise ValueError("basis is rule but the question has no rule tag")
                if tag.proposed != proposed[tag.id]:
                    raise ValueError(f"proposed differs from rule tag {proposed[tag.id]}")
            elif tag.id in proposed:
                raise ValueError("basis is judgment but the question has a rule tag")
        except ValidationError as exc:
            fields = ", ".join(".".join(map(str, error["loc"])) for error in exc.errors())
            raise ValueError(f"{question_id}: invalid or missing field: {fields}") from exc
        except ValueError as exc:
            raise ValueError(f"{question_id}: {exc}") from exc
        tags[tag.id] = tag
    missing = known - tags.keys()
    if missing:
        raise ValueError(f"missing question ids: {', '.join(sorted(missing))}")
    return [tags[question.id] for question in questions]


def question_tags(
    tags_path: Path = DEFAULT_TAGS, *, datasets_dir: Path = DEFAULT_DATASETS,
) -> dict[str, str]:
    """Return question ids mapped to checked categories; raise ValueError for invalid tags.

    Read the same category list and question sets as category_report. Storage errors pass through.
    """
    categories = load_categories(datasets_dir / "categories_v1.json")
    tags = _checked_tags(_json_rows(tags_path.read_bytes(), tags_path), categories,
                         datasets_dir, choices=False)
    return {tag.id: tag.category for tag in tags}


def import_choices(
    choices_path: Path, *, datasets_dir: Path = DEFAULT_DATASETS, output_path: Path = DEFAULT_TAGS,
) -> Path:
    """Check all page choices and replace the tags file only after every check passes.

    Return the output path. Invalid choices raise ValueError without touching
    earlier output. File errors raise OSError; temporary output is removed.
    """
    categories = load_categories(datasets_dir / "categories_v1.json")
    choices = json.loads(choices_path.read_bytes())
    if not isinstance(choices, dict):
        raise ValueError("choices must be a JSON object")
    version = choices.get("list_version")
    if type(version) is not int or version != categories.version:
        raise ValueError(f"list_version must equal category list version {categories.version}")
    rows = choices.get("choices")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("choices must be a list of question objects")
    tags = _checked_tags(rows, categories, datasets_dir, choices=True)
    text = "".join(json.dumps(tag.model_dump(), ensure_ascii=False) + "\n" for tag in tags)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output_path.parent,
                                         delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(text)
        # why: Readers must see either the earlier complete file or the new complete file.
        os.replace(temporary, output_path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    logger.info("category_choices_imported", extra={"question_count": len(tags),
                                                  "output_path": str(output_path)})
    return output_path


def _saved_runs(results_dir: Path) -> list[_SavedRun]:
    saved: list[_SavedRun] = []
    paths = [*results_dir.glob("*.jsonl"), *(results_dir / "loop").glob("*.jsonl")]
    for path in sorted(paths, key=lambda path: path.name):
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        try:
            rows = [_RunRow.model_validate(row) for row in _json_rows(data, path)]
        except (ValueError, UnicodeError):
            saved.append(_SavedRun(path, digest, [], "not a readable saved answer run"))
        else:
            saved.append(_SavedRun(path, digest, rows))
    return saved


def _skip_reason(run: _SavedRun, comparison_ids: set[str]) -> str | None:
    if run.problem:
        return run.problem
    if not run.rows:
        return "empty file"
    if any(row.runner != "product_live" for row in run.rows):
        return "not exclusively product_live"
    if len(run.rows) != len(comparison_ids) or {row.case_id for row in run.rows} != comparison_ids:
        return "question ids are not exactly the comparison questions, once each"
    return None


def _failed(run: _SavedRun) -> set[str]:
    for row in run.rows:
        if type(row.passed) is not bool:
            raise ValueError(f"{run.path}: {row.case_id}: missing passed boolean or invalid value")
    return {row.case_id for row in run.rows if row.passed is False}


def _handoff(row: _RunRow, decision: _Judgment, path: Path) -> bool:
    if decision.initial_claims_supported is not None:
        try:
            trace = _Trace.model_validate(row.trace)
        except ValidationError as exc:
            raise ValueError(f"{path}: {row.case_id}: invalid saved first draft") from exc
        if not trace.reviews:
            raise ValueError(f"{path}: {row.case_id}: first-draft judgment has no saved first draft")
        # why: Later reviews contain revised drafts; this reading grades the first draft only.
        return trace.reviews[0].reviewed_draft.needs_escalation
    if row.answer is not None:
        try:
            return _Handoff.model_validate(row.answer).needs_escalation
        except ValidationError as exc:
            raise ValueError(f"{path}: {row.case_id}: invalid saved handoff decision") from exc
    if type(row.needs_escalation) is not bool:
        raise ValueError(f"{path}: {row.case_id}: missing saved handoff decision")
    return row.needs_escalation


@dataclass(frozen=True)
class HandoffJudgment:
    """A person's handoff choice and the file that supplied it."""

    needs_escalation: bool
    path: Path


class _HandoffLabel(BaseModel):
    # why: Each judgment needs a question; reconsider this minimum if question ids change.
    case_id: str = Field(min_length=1)
    needs_escalation: StrictBool | None = None


class _HandoffDecision(BaseModel):
    # why: Only the question and the handoff choice count here, so this reader ignores the other review fields.
    # why: Each judgment needs a question; reconsider this minimum if question ids change.
    case_id: str = Field(min_length=1)
    escalation_necessary: Literal["necessary", "unnecessary", "uncertain"] | None = None


def _handoff_rows(path: Path) -> list[dict[str, Any]]:
    name = _display_path(path)
    try:
        text = path.read_bytes().decode("utf-8")
    except OSError as exc:
        raise ValueError(f"{name}: file can't be read.") from exc
    except UnicodeDecodeError as exc:
        raise ValueError(f"{name}: file isn't valid UTF-8 text.") from exc
    rows: list[dict[str, Any]] = []
    # why: People count lines and rows from one; blank lines count only toward the line number.
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{name}: line {line_number} isn't valid JSON.") from exc
        if not isinstance(row, dict):
            # why: The next non-blank row follows the rows already read, using the same numbering as validation below.
            raise ValueError(f"{name}: row {len(rows) + 1} is invalid: use a JSON object.")
        rows.append(row)
    return rows


def handoff_judgments(*, labels_dir: Path = DEFAULT_LABELS,
                      adjudications_dir: Path = DEFAULT_ADJUDICATIONS) -> dict[str, list[HandoffJudgment]]:
    """Return each question's handoff judgments, each with the file it came from.

    Labels come first, then review decisions, each in file-name and row order. A blank label, or a
    decision marked uncertain or missing its choice, gives no judgment. A missing folder gives none.
    The reader keeps judgments that disagree; the caller decides what to do with them.

    Raises:
        ValueError: The reader can't read or parse a file. The one-line message names the file, and
            the line or row when there is one.
    """
    judgments: dict[str, list[HandoffJudgment]] = {}
    for folder, labels in ((labels_dir, True), (adjudications_dir, False)):
        for path in sorted(folder.glob("*.jsonl")):
            # why: People count the non-blank judgment rows from one.
            for number, raw in enumerate(_handoff_rows(path), start=1):
                try:
                    if labels:
                        label = _HandoffLabel.model_validate(raw)
                        case_id, needed = label.case_id, label.needs_escalation
                    else:
                        decision = _HandoffDecision.model_validate(raw)
                        case_id = decision.case_id
                        needed = (decision.escalation_necessary == "necessary"
                                  if decision.escalation_necessary in {"necessary", "unnecessary"} else None)
                except ValidationError as exc:
                    reasons = {
                        "case_id": "case_id must be text and must name a question.",
                        "needs_escalation": "needs_escalation must be true, false or blank.",
                        "escalation_necessary": "escalation_necessary must be necessary, unnecessary, uncertain or blank.",
                    }
                    # why: Report only the first invalid field, so the refusal stays on one line.
                    field = str(exc.errors()[0]["loc"][0])
                    raise ValueError(f"{_display_path(path)}: row {number} is invalid: {reasons[field]}") from exc
                if needed is not None:
                    judgments.setdefault(case_id, []).append(HandoffJudgment(needed, path))
    return judgments


def answer_keys_judged_wrong(
    *, adjudications_dir: Path = DEFAULT_ADJUDICATIONS,
    comparison_path: Path = DEFAULT_DATASETS / "comparison_53.jsonl",
) -> set[str]:
    """Return the questions of the 53 whose answer key a person judged wrong.

    The key says DeployDesk should answer, but the person found the answer supported and a handoff
    necessary. This reads only ``comparison_53.jsonl`` and the decision files, not the saved runs
    Git ignores, so it works in a fresh checkout.

    Raises:
        ValueError: A question or decision row is invalid.
    """
    questions = [_Question.model_validate(row) for row in _json_rows(comparison_path.read_bytes(), comparison_path)]
    comparison = {question.id: question for question in questions}
    wrong: set[str] = set()
    for path in sorted(adjudications_dir.glob("*.jsonl")):
        for raw in _json_rows(path.read_bytes(), path):
            decision = _Judgment.model_validate(raw)
            question = comparison.get(decision.case_id)
            if (question is not None and question.expects_escalation is False
                    and decision.claims_supported == "supported"
                    and decision.escalation_necessary == "necessary"):
                wrong.add(decision.case_id)
    return wrong


def _readings(
    saved: list[_SavedRun], adjudications_dir: Path, comparison: list[_Question], fresh_ids: set[str],
) -> list[Reading]:
    # why: Identical copies share one hash, so judgments attach to the copy whose name sorts last.
    by_hash = {run.sha256: run for run in saved}
    expected_handoff = {question.id: question.expects_escalation for question in comparison}
    known = expected_handoff.keys() | fresh_ids
    readings: dict[Path, Reading] = {}
    seen: set[tuple[str, int]] = set()
    for path in sorted(adjudications_dir.glob("*.jsonl")):
        for raw in _json_rows(path.read_bytes(), path):
            decision = _Judgment.model_validate(raw)
            case_id = decision.case_id
            if case_id not in known:
                raise ValueError(f"{path}: {case_id}: unknown question id")
            run = by_hash.get(decision.artifact_sha256)
            if run is None:
                raise ValueError(f"{path}: {case_id}: missing run file for SHA-256 {decision.artifact_sha256}")
            if run.problem:
                raise ValueError(f"{run.path}: {case_id}: judgment needs exactly one saved answer")
            answer_index = decision.answer_index
            if answer_index is None:
                matches = [index for index, row in enumerate(run.rows) if row.case_id == case_id]
                if len(matches) != 1:
                    raise ValueError(f"{run.path}: {case_id}: judgment needs exactly one saved answer")
                answer_index = matches[0]
            if answer_index >= len(run.rows) or run.rows[answer_index].case_id != case_id:
                raise ValueError(f"{run.path}: {case_id}: judgment answer index does not match saved answer")
            # why: An indexed grade and an older unindexed grade may name the same unique answer.
            identity = (decision.artifact_sha256, answer_index)
            if identity in seen:
                raise ValueError(f"{path}: {case_id}: repeated judgment for the same run")
            seen.add(identity)
            if case_id in expected_handoff:
                continue
            reading = readings.setdefault(run.path, Reading(run.path))
            # why: Claim support and handoff must describe the same saved draft.
            claims = decision.initial_claims_supported or decision.claims_supported
            handoff = _handoff(run.rows[answer_index], decision, run.path)
            if claims == "unsupported":
                reading.unsupported.add(case_id)
            if claims == "supported":
                reading.supported.add(case_id)
            necessity = decision.escalation_necessary
            if necessity in {"necessary", "unnecessary"}:
                if handoff == (necessity == "necessary"):
                    reading.correct_handoff.add(case_id)
                else:
                    reading.wrong_handoff.add(case_id)
    return sorted(readings.values(), key=lambda reading: reading.path.name)


def category_report(
    *, tags_path: Path = DEFAULT_TAGS, newest_run: Path,
    datasets_dir: Path = DEFAULT_DATASETS, results_dir: Path = DEFAULT_RESULTS,
    adjudications_dir: Path = DEFAULT_ADJUDICATIONS,
) -> CategoryReport:
    """Read local evidence and return question counts without writing any files.

    Raise ValueError for invalid tags, missing judgment sources, or an unusable
    newest run. Positions can select repeated saved answers. Counts exclude answer-key mistakes from both failure columns.
    """
    categories = load_categories(datasets_dir / "categories_v1.json")
    tags = _checked_tags(_json_rows(tags_path.read_bytes(), tags_path), categories,
                         datasets_dir, choices=False)
    comparison, fresh = _questions(datasets_dir)
    comparison_ids = {question.id for question in comparison}
    fresh_ids = {question.id for question in fresh}
    saved = _saved_runs(results_dir)
    used: list[_SavedRun] = []
    skipped: list[tuple[_SavedRun, str]] = []
    for run in saved:
        reason = _skip_reason(run, comparison_ids)
        if reason is None:
            used.append(run)
        else:
            skipped.append((run, reason))
    newest = next((run for run in used if run.path.resolve() == newest_run.resolve()), None)
    if newest is None:
        raise ValueError(f"{newest_run}: newest run must be a complete product_live comparison run")
    readings = _readings(saved, adjudications_dir, comparison, fresh_ids)
    key_wrong = answer_keys_judged_wrong(adjudications_dir=adjudications_dir,
                                         comparison_path=datasets_dir / "comparison_53.jsonl")
    failed_any = set().union(*(_failed(run) for run in used)) - key_wrong
    report = CategoryReport(categories, {tag.id: tag for tag in tags}, comparison_ids,
                            fresh_ids, failed_any, _failed(newest) - key_wrong,
                            key_wrong, readings, used, skipped, newest.path)
    logger.info("category_rates_counted", extra={"live_run_count": len(used),
                                               "reading_count": len(readings)})
    return report


def _display_path(path: Path) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(PROJECT_ROOT.resolve()))
    except ValueError:
        return str(resolved)


def render_report(report: CategoryReport) -> str:
    """Return Markdown with category counts, question ids, and source file hashes."""
    columns = [
        ("53: failed in any live run", report.failed_any, report.comparison_ids),
        ("53: failed in the newest run", report.failed_newest, report.comparison_ids),
        ("53: answer key judged wrong", report.key_wrong, report.comparison_ids),
        ("18: defect in any reading", set().union(*(r.defects for r in report.readings)), report.fresh_ids),
        ("18: defect in the newest reading",
         report.readings[-1].defects if report.readings else set(), report.fresh_ids),
    ]
    lines = ["| Category | Questions (53 / 18) | " + " | ".join(c[0] for c in columns) + " |",
             "| --- | --- | " + " | ".join("---" for _ in columns) + " |"]
    groups = [(category.label, {tag.id for tag in report.tags.values() if tag.category == category.id})
              for category in report.categories.categories]
    groups.append(("Total", set(report.tags)))
    for label, ids in groups:
        counts = [f"{len(ids & report.comparison_ids)} / {len(ids & report.fresh_ids)}"]
        counts += [f"{len(ids & failures)} / {len(ids & questions)}"
                   for _, failures, questions in columns]
        lines.append("| " + " | ".join([label, *counts]) + " |")
    lines += ["", "Question ids behind non-zero counts:"]
    for label, ids in groups[:-1]:
        for column, failures, _ in columns:
            matching = ids & failures
            if matching:
                lines.append(f"- {label}, {column}: {', '.join(sorted(matching))}")
    lines += ["", f"Newest comparison run: {_display_path(report.newest_run)}",
              "Newest reading: " + (_display_path(report.readings[-1].path) if report.readings else "none"),
              "", "Live comparison files used:"]
    lines += [f"- {_display_path(run.path)} — {run.sha256[:HASH_DISPLAY_LENGTH]}" for run in report.used]
    lines += ["", "Files skipped from live comparison counts:"]
    lines += [f"- {_display_path(run.path)} — {run.sha256[:HASH_DISPLAY_LENGTH]} — {reason}"
              for run, reason in report.skipped]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Run import or rates and return zero; invalid input exits through argparse.

    Args:
        argv: Command arguments, or None to read the process arguments.

    Raises:
        SystemExit: With status two when arguments or local files are invalid.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import", help="Check choices and save category tags")
    importer.add_argument("choices", type=Path)
    rates = commands.add_parser("rates", help="Print failure counts from saved local runs")
    rates.add_argument("--newest-run", type=Path, required=True)
    rates.add_argument("--tags", type=Path, default=DEFAULT_TAGS)
    args = parser.parse_args(argv)
    try:
        if args.command == "import":
            print(f"Category tags: {import_choices(args.choices)}")
        else:
            print(render_report(category_report(tags_path=args.tags, newest_run=args.newest_run)), end="")
    except (OSError, ValueError) as exc:
        logger.warning("category_command_refused", extra={"command": args.command,
                                                        "error_type": type(exc).__name__})
        parser.error(str(exc))
    return 0
