"""Check the README and the running guide: the facts and commands they must keep, where results
may appear, that their links and command comments hold, and that the README's pictures exist."""

from __future__ import annotations

import json
import os
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
from dev.review_tools.markdown import INLINE_CODE

from deploydesk.answer import (
    CODE_HANDOFF_REPLY,
    DECLINE_REASONS,
    DECLINE_REPLY,
    LOOK_UP_FAILURE_REPLIES,
    REVIEW_DECLINE_REASONS,
)
from tests._repo_files import repo_markdown
from tests.documentation_text import MARKDOWN_LINK, REFERENCE_LINK, collapse_whitespace

PROJECT_ROOT = Path(__file__).resolve().parents[1]
README = PROJECT_ROOT / "README.md"
BRIEF = PROJECT_ROOT / "docs/discovery-brief.md"
RUNNING = PROJECT_ROOT / "docs/running.md"
PROMPT_LOOP = PROJECT_ROOT / "docs/prompt-loop.md"
REFERENCE = PROJECT_ROOT / "docs/reference.md"
IMPROVEMENT_LOOP = PROJECT_ROOT / "docs/improvement-loop.md"
CASES = PROJECT_ROOT / "evals/datasets/golden_53.jsonl"
_PERCENTAGE_PATTERN = re.compile(r"\b\d+(?:\.\d+)?%")
_LOOP_COVERAGE_FLOOR_PATTERN = re.compile(
    r"`make improvement-check`.*?\bat least (?P<percentage>99%)"
)
_ISO_DATE_PATTERN = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_VENDOR_MODEL_PATTERN = re.compile(r"\b[A-Za-z][A-Za-z0-9.-]*\s+`[^`\s]+`")
_DATED_EVAL_ARTIFACT_PATTERN = re.compile(
    r"evals/(?:reports|results)/[^\s`|)]*\d{4}-\d{2}-\d{2}[^\s`|)]*"
)
_DOLLAR_AMOUNT_PATTERN = re.compile(r"\$\d+(?:\.\d+)?")
_DECIMAL_NUMBER_PATTERN = re.compile(r"(?<![\w.-])\d+\.\d+(?![\w.-])")
_MEASURED_DURATION_PATTERN = re.compile(r"\b\d+\.\d+\s*(?:ms|s)\b")
_COUNTED_RATE_PATTERN = re.compile(r"\b\d+\s+of\s+\d+\b")
_FIXED_CASE_COUNT_PATTERN = re.compile(r"\b\d+\s+(?:test\s+)?cases\b")
_MARKDOWN_LINK_PATTERN = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
# why: In `srcset`, a comma ends an address only before a space or after a size such as `2x`.
# Any other comma is part of the file's name.
_SRCSET_ADDRESS_PATTERN = re.compile(r"([^\s,](?:\S*[^\s,])?)(?:,|\s[^,]*|$)")


def _eval_case_ids() -> tuple[str, ...]:
    """Read the current question identifiers from the question set."""

    return tuple(
        sorted(
            json.loads(line)["id"]
            for line in CASES.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    )


def _visible_text(line: str) -> str:
    """Return a Markdown line as a reader sees it: each link keeps its label and loses its target."""

    return _MARKDOWN_LINK_PATTERN.sub(lambda match: match.group().split("](", 1)[0] + "]", line)


def _run_result_findings(text: str, *, readme: bool) -> list[str]:
    """Return one finding per run-specific result, as "line N: kind `value`".

    With ``readme=True``, figures may appear only under "## How well it works", and a date a
    reader can see fails anywhere. With ``readme=False``, every result fails, except the loop's
    configured 99% floor on the same line as ``make improvement-check``.
    """

    findings: list[str] = []
    in_results = False
    case_ids = _eval_case_ids()
    for line_number, line in enumerate(text.splitlines(), start=1):
        if line.startswith("## "):
            in_results = readme and line == "## How well it works"
        for case_id in case_ids:
            if case_id in line:
                findings.append(f"line {line_number}: eval case id `{case_id}`")

        visible = _visible_text(line)
        checked = visible if readme else line
        if readme:
            for match in _ISO_DATE_PATTERN.finditer(visible):
                findings.append(f"line {line_number}: date `{match.group()}`")
            if in_results:
                continue
        else:
            for match in _DATED_EVAL_ARTIFACT_PATTERN.finditer(line):
                findings.append(
                    f"line {line_number}: dated eval artifact `{match.group()}`"
                )

        coverage_floor = _LOOP_COVERAGE_FLOOR_PATTERN.search(checked) if not readme else None
        for match in _PERCENTAGE_PATTERN.finditer(checked):
            if coverage_floor and match.span() == coverage_floor.span("percentage"):
                continue
            findings.append(f"line {line_number}: percentage `{match.group()}`")
        if not readme:
            for match in _ISO_DATE_PATTERN.finditer(checked):
                findings.append(f"line {line_number}: date `{match.group()}`")
        for pattern, label in (
            (_DOLLAR_AMOUNT_PATTERN, "dollar amount"),
            (_MEASURED_DURATION_PATTERN, "measured duration"),
            (_COUNTED_RATE_PATTERN, "counted rate"),
            (_FIXED_CASE_COUNT_PATTERN, "fixed case count"),
        ):
            for match in pattern.finditer(checked):
                findings.append(f"line {line_number}: {label} `{match.group()}`")
        decimals = _DECIMAL_NUMBER_PATTERN.findall(checked)
        if checked.lstrip().startswith("|") and len(decimals) >= 2:
            findings.append(
                f"line {line_number}: numeric result table row with {', '.join(decimals)}"
            )
    return findings


def _assert_no_run_results(text: str, *, readme: bool) -> None:
    """Fail with line numbers when a document carries results in the wrong place."""

    findings = _run_result_findings(text, readme=readme)
    assert not findings, "Documentation carries run-specific results:\n" + "\n".join(findings)


def _section(text: str, heading: str) -> str:
    """Return a second-level Markdown section, ending at the next second-level heading."""

    return text.split(heading, 1)[1].split("\n## ", 1)[0]


def _tracked_files(pattern: str) -> set[Path]:
    """List Git-tracked paths so evidence links cannot rely on uncommitted files."""

    result = subprocess.run(
        ["git", "ls-files", "-z", "--", pattern],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
    )
    return {
        PROJECT_ROOT / path.decode("utf-8")
        for path in result.stdout.split(b"\0")
        if path
    }


def _links(text: str) -> list[str]:
    """Return destinations of inline and reference Markdown links, without optional titles."""

    targets = [match.group("target") for match in MARKDOWN_LINK.finditer(text)]
    targets.extend(match.group("target") for match in REFERENCE_LINK.finditer(text))
    return [target[1:target.index(">")] if target.startswith("<") and ">" in target
            else target.split()[0] for target in targets if target.strip()]


def _heading_anchor(heading: str) -> str:
    """Return the anchor GitHub gives a heading: lower case, punctuation removed, spaces as hyphens."""

    title = re.sub(r"^#{1,6}\s+", "", heading).lower()
    title = re.sub(r"[^\w -]", "", title)
    return title.replace(" ", "-")


def _anchors(text: str) -> set[str]:
    """Return every heading anchor in a document, numbering repeats as GitHub does: `name-1`."""

    counts: dict[str, int] = {}
    anchors: set[str] = set()
    fence_char = ""
    fence_length = 0
    for line in text.splitlines():
        fence = re.match(r"^ {0,3}(?P<marker>`{3,}|~{3,})(?P<rest>.*)$", line)
        if fence:
            marker = fence.group("marker")
            if not fence_char:
                fence_char = marker[0]
                fence_length = len(marker)
            elif (
                marker[0] == fence_char
                and len(marker) >= fence_length
                and not fence.group("rest").strip()
            ):
                fence_char = ""
                fence_length = 0
            continue
        if fence_char:
            continue
        if not re.match(r"^#{1,6} ", line):
            continue
        slug = _heading_anchor(line)
        count = counts.get(slug, 0)
        anchors.add(f"{slug}-{count}" if count else slug)
        counts[slug] = count + 1
    return anchors


def _broken_heading_links(
    sources: dict[Path, str], destinations: dict[Path, set[str]]
) -> list[str]:
    """Find local Markdown heading links whose target heading does not exist."""

    findings: list[str] = []
    for source, text in sources.items():
        for target in _links(text):
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.fragment:
                continue
            path = unquote(parsed.path)
            base = PROJECT_ROOT if path.startswith("/") else source.parent
            resolved = (base / path.lstrip("/")).resolve() if path else source.resolve()
            if resolved.suffix.lower() != ".md":
                continue
            anchors = destinations.get(resolved)
            if anchors is None and resolved.is_file():
                anchors = _anchors(resolved.read_text(encoding="utf-8"))
            if anchors is None or unquote(parsed.fragment) not in anchors:
                findings.append(f"{source.relative_to(PROJECT_ROOT)}: {target}")
    return findings


def _assert_heading_links_resolve(
    sources: dict[Path, str], destinations: dict[Path, set[str]]
) -> None:
    """Fail when a local Markdown link names no heading."""

    findings = _broken_heading_links(sources, destinations)
    assert not findings, "Broken heading links:\n" + "\n".join(findings)


class _PictureAddresses(HTMLParser):
    """Collect the line and address of each picture that a document names in HTML.

    An address comes from `src` on an `<img>`, or from `srcset` on an `<img>` or a `<source>`.
    """

    def __init__(self) -> None:
        super().__init__()
        self.found: list[tuple[int, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Keep the addresses on one tag, in the order the tag names them."""

        if tag not in {"img", "source"}:
            return
        fields = dict(attrs)
        addresses = [fields["src"] or ""] if tag == "img" and "src" in fields else []
        if "srcset" in fields:
            addresses += _SRCSET_ADDRESS_PATTERN.findall(fields["srcset"] or "") or [""]
        self.found += [(self.getpos()[0], address) for address in addresses]


def _picture_files(text: str) -> list[tuple[int, str]]:
    """Return the line and path of each picture in the text's HTML.

    Leaves out pictures on other sites, and tags shown as code between backticks.
    """

    reader = _PictureAddresses()
    # why: Blank out the code but keep its line breaks, so that each picture keeps its line number.
    reader.feed(INLINE_CODE.sub(lambda code: re.sub(r"[^\n]", " ", code.group()), text))
    reader.close()
    parsed = [(line, urlsplit(address)) for line, address in reader.found]
    return [(line, unquote(address.path)) for line, address in parsed if not address.scheme and not address.netloc]


def _missing_picture_files(text: str, folder: Path) -> list[str]:
    """Return the line and path of each picture file that the text names and the folder lacks.

    `folder` is the repository's root, where a path that starts with `/` starts too.
    """

    return [
        f"line {line}: {path}" for line, path in _picture_files(text)
        if not (folder / path.lstrip("/")).is_file()
    ]


def _uncommented_bash_commands(text: str) -> list[str]:
    """Return each command in a bash block whose line above is not a `#` comment.

    Continuation lines, after a trailing backslash, and blank lines are not commands.
    """

    findings: list[str] = []
    in_bash = False
    previous = ""
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped == "```bash":
            in_bash = True
            previous = ""
            continue
        if in_bash and stripped == "```":
            in_bash = False
            continue
        if not in_bash:
            continue
        if stripped and not stripped.startswith("#") and not previous.rstrip().endswith("\\"):
            if not previous.lstrip().startswith("#"):
                findings.append(f"line {line_number}: {stripped}")
        previous = line
    return findings


def test_guides_keep_run_test_and_reference_sections_in_order() -> None:
    """Keep run before test, settings before commands and scores, and each option's needs."""

    text = RUNNING.read_text(encoding="utf-8")
    assert text.index("# How to run it") < text.index("# How to test it")
    assert text.count("**You need:**") >= 8
    reference = REFERENCE.read_text(encoding="utf-8")
    assert reference.index("# Settings reference") < reference.index("# What the commands do")
    assert reference.index("# What the commands do") < reference.index("# Reading the scores")


def test_running_explains_what_each_scored_runner_proves() -> None:
    """Keep the stand-in run distinct from real-model answer quality."""

    text = REFERENCE.read_text(encoding="utf-8")
    section = _section(text, "## What each scored run can tell you")
    for runner in ("product_mock", "product_live", "baseline_extract"):
        assert f"**`{runner}`**" in section
    assert "not** a claim" in section
    assert "automated check" in section
    assert "never the gate" in collapse_whitespace(section)


def test_readme_explains_action_limits_and_decline() -> None:
    """Keep the three-look-up limit, up to two repairs per draft, and declining in the README."""

    section = _section(
        README.read_text(encoding="utf-8"), "## How DeployDesk decides what to do"
    )
    collapsed = collapse_whitespace(section)
    assert "at most three look-ups per question" in collapsed
    assert "up to two repairs" in collapsed
    assert "declines" in collapsed


def test_running_documents_cli_and_summary_commands() -> None:
    """Keep the guide's commands, and the facts that let a reader check the summary file."""

    text = RUNNING.read_text(encoding="utf-8") + REFERENCE.read_text(encoding="utf-8")
    for command in (
        "python3 -m src.eval --runner product_mock",
        "python3 -m src.eval --report",
        "python3 -m src.summarize_chunks --count",
        "python3 -m src.summarize_chunks --confirm-paid-api",
        "python3 -m src.ingest --no-chunk-summaries",
        "python3 -m src.ingest --chunk-summaries <path>",
        "python3 -m src.eval --use-loaded-index --report",
        "python3 -m src.validate sample",
        "python3 -m improvement_loop.diagnose",
        "python3 -m improvement_loop.improve scan",
        "python3 -m improvement_loop.improve decide",
        "python3 -m improvement_loop.improve plan",
        "python3 -m improvement_loop.improve approve-plan",
        "python3 -m improvement_loop.improve brief",
        "python3 -m improvement_loop.improve ingest",
        "python3 -m improvement_loop.improve view",
    ):
        assert command in text
    for fact in (
        "one call for each chunk without a line",
        "`.partial` file",
        "SHA-256",
        "Chroma",
        "PostgreSQL",
        "claude-haiku-4-5-20251001",
        "Different summary lines can rank chunks differently",
    ):
        assert fact in text
    summary = collapse_whitespace(_section(text, "## Using one-line chunk summaries"))
    assert "Loading or scoring them needs no model provider's API key" in summary
    for fact in (
        "one small, made-up set of documents",
        "one search model",
        "one model wrote on one day",
    ):
        assert fact in summary


def test_running_documents_judge_and_improvement_commands() -> None:
    """Keep the saved-result grading and human review commands discoverable."""

    text = "\n".join(path.read_text(encoding="utf-8")
                     for path in (RUNNING, REFERENCE, IMPROVEMENT_LOOP))
    for value in (
        "make eval-live",
        "LIVE_EVAL_INPUT_USD_PER_MTOK",
        "LIVE_EVAL_OUTPUT_USD_PER_MTOK",
        "python3 -m src.judge --results evals/results/YYYY-MM-DDTHHMMSS.ffffffZ-live.jsonl",
        "export JUDGE_PROVIDER=openai",
        "export JUDGE_API_KEY=<judge-provider-api-key>",
        "export JUDGE_BASE_URL=<judge-openai-compatible-base-url>",
        "JUDGE_MODEL",
        "JUDGE_INPUT_USD_PER_MTOK",
        "JUDGE_OUTPUT_USD_PER_MTOK",
        "--refresh-judge-hash",
        "dev/prompts/codex/dd-plan.md",
        "dev/prompts/codex/dd-implement.md",
        "${CODEX_HOME:-$HOME/.codex}/prompts",
        "git diff master",
        '--implementer-prompt "<text>"',
        "--expected-effect increase\\|decrease",
        "improvement_loop/data/loop/events.jsonl",
        "IMPROVEMENT_LOOP_DIR",
    ):
        assert value in text
    assert "Human-label rate sample coverage" in collapse_whitespace(text)
    assert '"Result status"' in text
    assert "adds `-2`" in text


def test_running_says_scan_needs_one_runner_result() -> None:
    """Distinguish the worksheet input from a multi-runner diagnosis file."""

    text = RUNNING.read_text(encoding="utf-8") + IMPROVEMENT_LOOP.read_text(encoding="utf-8")
    scan = text.split("Make a review worksheet", 1)[1].split(
        "python3 -m improvement_loop.improve decide", 1
    )[0]
    assert "YYYY-MM-DD-live.jsonl" in scan
    assert "YYYY-MM-DDTHHMMSS.ffffffZ-live.jsonl" not in scan
    assert "result file with a single runner" in scan
    for fact in (
        "--judge evals/results/YYYY-MM-DD-judge.jsonl",
        "needs_escalation",
        "25-question rate sample",
        "--fixtures-dir data/fixtures",
        'python3 -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline',
        'python3 -m src.cli "What plan and renewal date does cus_acme have for this workspace?"',
        "DEPLOYDESK_LLM_MODEL",
        "LLM_API_KEY",
        "python3 -m src.governance",
        "python3 -m src.cli --approve <id> --actor billing-ops",
        "python3 -m src.cli --reject <id> --actor billing-ops",
    ):
        assert fact in text


def test_running_lists_runtime_model_settings_and_optional_defaults() -> None:
    """Keep the settings table for both model callers and the loop."""

    text = REFERENCE.read_text(encoding="utf-8")
    for name in (
        "LLM_PROVIDER", "LLM_BASE_URL", "LLM_MAX_OUTPUT_TOKENS",
        "LLM_OUTPUT_TOKEN_PARAMETER", "LLM_EXTRA_PARAMS", "JUDGE_PROVIDER",
        "JUDGE_API_KEY", "JUDGE_BASE_URL", "JUDGE_MAX_OUTPUT_TOKENS",
        "JUDGE_OUTPUT_TOKEN_PARAMETER", "JUDGE_EXTRA_PARAMS", "IMPROVEMENT_LOOP_DIR",
    ):
        assert f"| `{name}` | optional" in text


@pytest.mark.parametrize("path", [RUNNING, PROMPT_LOOP, REFERENCE, IMPROVEMENT_LOOP])
def test_running_carries_no_result_from_a_particular_run(path: Path) -> None:
    """Keep measurements in reports and the README results section."""

    _assert_no_run_results(path.read_text(encoding="utf-8"), readme=False)


def test_readme_keeps_results_in_how_well_it_works() -> None:
    """Allow figures only in the public results section and reject visible dates."""

    _assert_no_run_results(README.read_text(encoding="utf-8"), readme=True)


@pytest.mark.parametrize(
    ("example", "expected_finding"),
    [
        ("Escalation disagreement: 4 of 25 disagree (16%).", "percentage `16%`"),
        ("`make improvement-check` reached 99% coverage.", "percentage `99%`"),
        ("Escalation disagreement was 6 of 25.", "counted rate `6 of 25`"),
        ("The suite runs 53 test cases.", "fixed case count `53 test cases`"),
        ("The suite runs 53 cases.", "fixed case count `53 cases`"),
        ("| product_live | 53 | 0.81 | 0.98 | $0.1430 |", "numeric result table row"),
        ("Median response time was 3.66 s.", "measured duration `3.66 s`"),
        ("The 2026-08-07 judge report", "date `2026-08-07`"),
        ("verified locally on 2026-07-10", "date `2026-07-10`"),
        (
            "Report: evals/reports/2026-08-07-judge.md",
            "dated eval artifact `evals/reports/2026-08-07-judge.md`",
        ),
        ("The run cost $0.1430.", "dollar amount `$0.1430`"),
        (f"The failing case was {_eval_case_ids()[0]}.", "eval case id"),
    ],
    ids=[
        "rate-with-words", "measured-loop-coverage", "counted-rate-without-percentage",
        "fixed-test-case-count", "fixed-case-count", "numeric-score-table",
        "measured-latency", "judge-report-date", "verification-date", "dated-eval-path",
        "dollar-amount", "eval-case-id",
    ],
)
def test_running_result_guard_rejects_run_specific_examples(
    example: str, expected_finding: str
) -> None:
    """Prove that each stale result shape fails with its line and value."""

    current = RUNNING.read_text(encoding="utf-8")
    line_number = len(current.splitlines()) + 1
    with pytest.raises(AssertionError) as error:
        _assert_no_run_results(f"{current.rstrip()}\n{example}\n", readme=False)
    assert f"line {line_number}" in str(error.value)
    assert expected_finding in str(error.value)


def test_readme_result_guard_rejects_case_ids_even_inside_results() -> None:
    """A published result must not expose a question identifier."""

    case_id = _eval_case_ids()[0]
    assert f"eval case id `{case_id}`" in _run_result_findings(
        f"## How well it works\n{case_id}\n", readme=True
    )[0]


def test_readme_result_guard_rejects_visible_dates_inside_results() -> None:
    """Keep report dates in link targets, outside visible README text."""

    findings = _run_result_findings("## How well it works\n2026-08-07\n", readme=True)
    assert findings == ["line 2: date `2026-08-07`"]


def test_readme_result_guard_rejects_figures_after_next_heading() -> None:
    """End the figure allowance at the next second-level heading."""

    findings = _run_result_findings(
        "## How well it works\n16%\n## Instructions\n20%\n", readme=True
    )
    assert findings == ["line 4: percentage `20%`"]


def test_readme_result_guard_allows_dates_in_link_targets() -> None:
    """A dated report filename may be linked with an undated label."""

    _assert_no_run_results(
        "## How well it works\n[Run report](evals/reports/2026-08-07-judge.md)\n",
        readme=True,
    )


def test_running_result_guard_rejects_dated_link_targets() -> None:
    """Keep specific run artifacts out of operational instructions."""

    findings = _run_result_findings(
        "[Run report](evals/reports/2026-08-07-judge.md)\n", readme=False
    )
    assert "dated eval artifact `evals/reports/2026-08-07-judge.md`" in findings[0]


def test_running_result_guard_allows_placeholders_and_gate_floor() -> None:
    """Keep reusable date placeholders and the configured gate floor."""

    _assert_no_run_results(
        "Reports go to evals/reports/YYYY-MM-DD-judge.md.\n"
        "`make improvement-check` requires at least 99% loop source coverage.\n",
        readme=False,
    )


def test_running_result_guard_limits_floor_to_same_line_and_command() -> None:
    """Do not exempt a nearby percentage from the loop's configured floor."""

    assert _run_result_findings("At least 99% coverage.\n", readme=False)
    assert _run_result_findings(
        "`make improvement-check` requires at least 99% coverage and 98% recall.\n",
        readme=False,
    ) == ["line 1: percentage `98%`"]


def test_running_documents_live_eval_size_and_dependencies() -> None:
    """Give readers the question count command and paid-run prerequisites."""

    live = _section(RUNNING.read_text(encoding="utf-8"), "## Test option 4 — Quality scores with a real model")
    for fact in (
        "evals/datasets/golden_53.jsonl", "wc -l < evals/datasets/golden_53.jsonl",
        "EMBEDDINGS=local python3 -m src.ingest", "du -sh .fastembed",
        "different model id", "does not run a tool",
    ):
        assert fact in live
    assert not _FIXED_CASE_COUNT_PATTERN.search(live)


def test_running_documents_search_modes_and_model_download() -> None:
    """Preserve the hash default and the local model's load behavior."""

    text = REFERENCE.read_text(encoding="utf-8")
    section = _section(text, "## The two search modes")
    for fact in (
        "**`hash`** (default)", "EMBEDDINGS=local python3 -m src.ingest",
        "only step allowed to download the model", "clear error", "ADR-0008",
        "--no-chunk-summaries",
    ):
        assert fact in section


def test_running_documents_pgvector_http_path() -> None:
    """Keep the standalone database load and HTTP request workflow."""

    text = RUNNING.read_text(encoding="utf-8")
    url = "postgresql://deploydesk:deploydesk@localhost:5432/deploydesk"
    for fact in (
        "### 2b. With Postgres (the same setup the cloud version uses)",
        "docker compose up -d db", f"DATABASE_URL={url} python3 -m src.governance",
        f"VECTOR_STORE=pgvector DATABASE_URL={url} python3 -m src.ingest",
        f"VECTOR_STORE=pgvector DATABASE_URL={url} uvicorn src.app:app --reload",
        "curl --fail http://localhost:8000/health",
        "Please issue a refund for the last invoice on cus_acme.",
        "POST http://localhost:8000/proposals/<id>/approve",
        "POST http://localhost:8000/proposals/<id>/reject",
        "curl --fail http://localhost:8000/proposals/<id>",
    ):
        assert fact in text


def test_running_documents_pgvector_test_model_and_report() -> None:
    """Preserve the first-run download and PostgreSQL test cleanup."""

    section = _section(RUNNING.read_text(encoding="utf-8"), "## Test option 2 — Postgres integration tests")
    for fact in (
        "internet access on the first run", "BAAI/bge-small-en-v1.5",
        "about 65 MB", "/tmp/deploydesk-pgvector-reports/",
        "PGVECTOR_REPORT_DIR", "make stop-pgvector",
    ):
        assert fact in section


def test_running_summary_load_has_local_postgres_route() -> None:
    """Connect summary loading to the local database setup."""

    section = _section(REFERENCE.read_text(encoding="utf-8"), "## Using one-line chunk summaries")
    assert "#2b-with-postgres-the-same-setup-the-cloud-version-uses" in section
    assert "postgresql://deploydesk:deploydesk@localhost:5432/deploydesk" in section


def test_running_documents_runnable_decline_and_handoff() -> None:
    """Keep the missing customer example and the handoff in the manual checks."""

    section = _section(RUNNING.read_text(encoding="utf-8"), "## Test option 5 — Try it by hand")
    for fact in (
        "What plan is customer cus_unknown on?",
        "python3 -m src.cli", "decision=abstained",
        "deficiency=account_record_unreadable", "decision=escalated deficiency=none",
    ):
        assert fact in section
    assert "--k 0" not in section


def test_running_documents_query_auth_and_rate_limit() -> None:
    """Keep the HTTP key and the per-instance rate limit visible."""

    text = RUNNING.read_text(encoding="utf-8")
    for fact in (
        "X-API-Key", "API_KEY", "RATE_LIMIT_REQUESTS",
        "RATE_LIMIT_WINDOW_SECONDS", "one instance only", "--max-instances",
    ):
        assert fact in text


def test_running_documents_cloud_sql_load_and_measurement() -> None:
    """Keep the database load on Secret Manager's credentials, and keep the measurement steps."""

    text = RUNNING.read_text(encoding="utf-8")
    cloud = _section(text, "## Option 4 — Run it on Google Cloud Run")
    for fact in (
        "gcloud run jobs create deploydesk-load",
        "--set-cloudsql-instances=deploydesk:europe-central2:deploydesk-pg",
        "--set-secrets=DATABASE_URL=deploydesk-db-url:latest",
        "--set-env-vars=VECTOR_STORE=pgvector,EMBEDDINGS=local",
        "--max-retries=0",
        "--args='-c,python -m src.governance && python -m src.ingest'",
    ):
        assert fact in cloud
    assert "cloud-sql-proxy deploydesk:" not in cloud
    assert "DB_PASSWORD" not in cloud
    assert "<password>" not in cloud
    assert "postgresql://deploydesk:deploydesk@localhost" not in cloud
    scores = collapse_whitespace(_section(
        REFERENCE.read_text(encoding="utf-8"), "## Measuring the deployed service yourself"
    ))
    assert "curl --write-out '%{time_total}'" in scores
    assert "Throw the first result away" in scores
    assert "make test-pgvector" in scores


def test_readme_problem_precedes_first_bash_command() -> None:
    """Keep the problem statement before the three-command path."""

    text = README.read_text(encoding="utf-8")
    assert "```bash" not in text.split("## Try it in three commands", 1)[0]


def test_readme_links_existing_discovery_brief() -> None:
    """Check that `docs/discovery-brief.md` exists, and that the README links it."""

    brief = PROJECT_ROOT / "docs/discovery-brief.md"
    assert brief.is_file(), "The reader's brief must exist."
    assert "docs/discovery-brief.md" in _links(README.read_text(encoding="utf-8")), (
        "The README must link the reader's brief."
    )


def test_readme_headline_rows_cite_committed_evidence_and_model() -> None:
    """Tie each headline row to a vendor, model, and committed eval file."""

    section = _section(README.read_text(encoding="utf-8"), "## How well it works")
    headline = section.split("### The headline", 1)[1].split("### ", 1)[0]
    rows = [line for line in headline.splitlines() if line.startswith("| ")][2:]
    tracked = _tracked_files("evals")
    assert rows
    for row in rows:
        assert _VENDOR_MODEL_PATTERN.search(row), row
        links = _links(row)
        assert links, row
        for target in links:
            assert (PROJECT_ROOT / target) in tracked, target


def test_brief_reviewer_tradeoffs_match_saved_comparison() -> None:
    """Keep the brief's answer review decision and rounded figures tied to its saved comparison."""

    costs = _section(BRIEF.read_text(encoding="utf-8"), "## What it costs")
    lesson = costs.split("**Answer review costs more.", 1)[1]
    report = (PROJECT_ROOT / "evals/reports/2026-09-20-t12-reviewer-comparison.md").read_text(
        encoding="utf-8"
    )
    assert "Claude Opus 5" in lesson and "claude-opus-5" in report
    for rounded, measured in (("3.3 s", "3,286.030"), ("16.0 s", "16,027.800"),
                              ("$0.0086", "$0.008563"), ("$0.063", "$0.062926")):
        assert rounded in lesson and measured in report
    assert "one of five defects" in lesson
    assert "1/5" in report
    assert "off by default" in lesson


def _assert_reference_run_rows_match_reports(text: str) -> None:
    """Compare each reference run row with the model and scores in its linked report."""

    headline = _section(text, "## How well it works").split(
        "### The headline", 1
    )[1].split("### ", 1)[0]
    rows = [line for line in headline.splitlines() if line.startswith("| Reference run, run ")]
    assert rows, "The headline must include reference run rows."
    for row in rows:
        _, model, passed, recall, precision, median, cost, _ = (
            cell.strip() for cell in row.strip("|").split("|")
        )
        report_path, = _links(row)
        report = (PROJECT_ROOT / report_path).read_text(encoding="utf-8")
        provider, model_id = model.replace("`", "").split()
        assert f"provider `{provider.lower()}`, model `{model_id}`" in _section(
            report, "## Live-model usage"
        ), row
        lines = _section(report, "## Metrics").splitlines()[1:]
        lines = [line for line in lines if line.startswith("|")]
        columns = [cell.strip() for cell in lines[0].strip("|").split("|")]
        values = next(line for line in lines if line.startswith("| product_live |"))
        scores = dict(zip(columns, (cell.strip() for cell in values.strip("|").split("|")), strict=True))
        for cell, label, metric in (
            (recall, "recall", "esc recall"),
            (precision, "precision", "esc precision"),
        ):
            match = re.search(rf"\b{label} (\d+(?:\.\d+)?)\b", cell)
            assert match is not None, row
            assert match[1] == scores[metric], row
        passed_count, total = map(int, passed.split("/"))
        assert total == int(scores["cases"]), row
        assert f"{passed_count / total:.2f}" == scores["pass-rate"], row
        assert cost == scores["total cost"], row
        assert median == f"{float(scores['p50 ms']) / 1000:.1f} s", row


def test_readme_reference_run_rows_match_saved_reports() -> None:
    """Keep every headline figure tied to the report linked in the same row."""

    _assert_reference_run_rows_match_reports(README.read_text(encoding="utf-8"))


@pytest.mark.parametrize("run", [1, 2, 3])
@pytest.mark.parametrize(
    ("column", "replacement"),
    [
        (1, "Anthropic `wrong-model`"),
        (2, "50/53"),
        (3, "none (recall 0.99)"),
        (4, "two questions (precision 0.90)"),
        (5, "9.9 s"),
        (6, "$9.9999"),
    ],
    ids=["model", "passed", "recall", "precision", "median", "cost"],
)
def test_readme_reference_run_check_rejects_changed_figure(
    run: int, column: int, replacement: str,
) -> None:
    """A changed model or figure in any one reference run row must fail the check."""

    text = README.read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith(f"| Reference run, run {run} |"))
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    cells[column] = replacement
    changed = "| " + " | ".join(cells) + " |"
    with pytest.raises(AssertionError, match=re.escape(changed)):
        _assert_reference_run_rows_match_reports(text.replace(row, changed))


def test_brief_cloud_figures_match_saved_deployment() -> None:
    """Keep the brief's cloud time and model cost tied to the deployed run."""

    costs = _section(BRIEF.read_text(encoding="utf-8"), "## What it costs")
    lesson = costs.split("**In one cloud test", 1)[1].split("\n- **", 1)[0]
    report = (PROJECT_ROOT / "evals/reports/2026-09-19-deployed.md").read_text(
        encoding="utf-8"
    )
    assert "Claude Sonnet 5" in costs and "claude-sonnet-5" in report
    for value in ("3.582 s", "$0.009203"):
        assert value in lesson and value in report


def test_readme_has_improvements_section() -> None:
    """Keep the author's next system changes visible."""

    assert "## What I'd improve next" in README.read_text(encoding="utf-8")


def test_readme_describes_how_deploydesk_handles_failed_look_ups() -> None:
    """Keep when failed look-ups cause a decline, how they count, and how the reply names them."""

    request = _section(
        README.read_text(encoding="utf-8"), "## How DeployDesk decides what to do"
    )
    assert "account look-up fails" in request
    assert "account facts" in request
    collapsed = collapse_whitespace(request)
    assert "If every look-up has run and none found a record, decline." in collapsed
    assert "the look-up still counts" in collapsed
    assert "If a look-up failed, code adds a sentence to the end that names it." in collapsed


def test_documented_replies_match_deploydesk_reply_text() -> None:
    """Check quoted replies and reasons after removing Markdown line wraps."""

    architecture = "docs/ARCHITECTURE.md"
    adr = "docs/adr/0059-plan-decides-how-a-question-ends.md"
    empty_search = DECLINE_REPLY.format(reason=DECLINE_REASONS["empty_search"])
    unknown_record = LOOK_UP_FAILURE_REPLIES["not_found"].format(id="cus_unknown")
    # why: Find each quote by its introduction so changing the reply's first words still fails.
    quotes = (
        (architecture, r'Every decline replies\s+"([^"]+)"', DECLINE_REPLY),
        (architecture, r'The last two reply "([^"]+)"', CODE_HANDOFF_REPLY),
        (architecture, r'The reply\'s reason is "([^"]+)"',
         LOOK_UP_FAILURE_REPLIES["timeout"].format(id="cus_acme")),
        (architecture, r'Its text is\s+`([^`]+)`', empty_search),
        ("docs/running.md", r'The first line is the reply: "([^"]+)"', DECLINE_REPLY.format(reason=unknown_record)),
        ("docs/reference.md", r'Its reply gives the reason "([^"]+)"',
         REVIEW_DECLINE_REASONS["missing_evidence"]),
        (adr, r'The reply is "([^"]+)"', CODE_HANDOFF_REPLY),
        (adr, r'What a decline says:\*\* "([^"]+)"', DECLINE_REPLY),
        (adr, r'Decline-->>Agent: ([^\n]+)', unknown_record),
        (adr, r'The support agent reads: "([^"]+)"', DECLINE_REPLY.format(reason=unknown_record)),
    )
    for path, pattern, expected in quotes:
        document = (PROJECT_ROOT / path).read_text(encoding="utf-8")
        match = re.search(pattern, document)
        assert match is not None, f"{path} is missing the quote introduced by {pattern}"
        quoted = collapse_whitespace(match[1])
        assert quoted == expected, f"{path} quotes {quoted!r}, expected {expected!r}"


def test_running_keeps_all_run_and_test_options() -> None:
    """Keep every documented operating and testing option after the split."""

    text = RUNNING.read_text(encoding="utf-8")
    for number in range(1, 6):
        assert re.search(rf"(?m)^## Option {number} — ", text)
    for number in range(1, 7):
        assert re.search(rf"(?m)^## Test option {number} — ", text)
    assert "## Test option 3 — Quality scores with a stand-in answer model" in text


def test_heading_anchor_handles_em_dash() -> None:
    """Preserve the double hyphen created when GitHub removes an em dash."""

    assert _heading_anchor("## Option 1 — Ask questions from the terminal") == (
        "option-1--ask-questions-from-the-terminal"
    )


def test_heading_anchors_skip_fenced_code_comments() -> None:
    """A shell comment inside a bash fence must not become a Markdown heading."""

    text = "## Real heading\n```bash\n# Not a heading\n```\n## Next heading\n"
    assert _anchors(text) == {"real-heading", "next-heading"}


def test_every_markdown_heading_link_resolves() -> None:
    """Check local heading links across repository Markdown, skipping third-party source files."""

    sources = {
        source: source.read_text(encoding="utf-8")
        for source in repo_markdown()
    }
    destinations = {source.resolve(): _anchors(text) for source, text in sources.items()}
    _assert_heading_links_resolve(sources, destinations)


def test_same_file_link_to_missing_heading_fails() -> None:
    """Check that a missing target in a same-file link produces a finding."""

    with pytest.raises(AssertionError, match="docs/running.md: #missing-heading"):
        _assert_heading_links_resolve(
            {RUNNING: "[missing](#missing-heading)\n"},
            {RUNNING: {"existing-heading"}},
        )


def test_heading_link_check_rejects_planted_error_then_accepts_repair() -> None:
    """Check a third document, a same-file link, reference links, and escaped heading names."""

    source = PROJECT_ROOT / "docs/discovery-brief.md"
    destination = PROJECT_ROOT / "docs/ARCHITECTURE.md"
    sources = {source: "[missing](ARCHITECTURE.md#missing-heading)\n"}
    destinations = {destination: _anchors("## Existing heading\n## Existing heading\n"),
                    source: _anchors("## Same file\n")}
    with pytest.raises(AssertionError, match="discovery-brief.md: ARCHITECTURE.md#missing-heading"):
        _assert_heading_links_resolve(sources, destinations)
    sources[source] = (
        '[good](<ARCHITECTURE.md#existing%2Dheading-1> "title")\n'
        "[same](#same-file) [reference][ref]\n"
        '[ref]: /docs/ARCHITECTURE.md#existing-heading "title"\n'
        "[external](https://example.com/page#other) [code](file.py#L10)\n"
    )
    _assert_heading_links_resolve(sources, destinations)


def test_heading_link_check_reports_missing_markdown_file() -> None:
    """A missing Markdown target cannot escape the check because its anchors were not loaded."""

    assert _broken_heading_links({README: "[missing](missing.md#heading)"}, {}) == [
        "README.md: missing.md#heading"
    ]


def test_heading_link_check_loads_target_outside_source_inventory(tmp_path: Path) -> None:
    """A local target omitted from source discovery still has its heading checked."""

    target = tmp_path / "third-party.md"
    target.write_text("## Existing heading\n", encoding="utf-8")
    # why: A relative path can point into third-party files that are skipped as link sources.
    relative = os.path.relpath(target, README.parent)
    _assert_heading_links_resolve({README: f"[good]({relative}#existing-heading)"}, {})
    assert _broken_heading_links({README: f"[missing]({relative}#missing)"}, {}) == [
        f"README.md: {relative}#missing"
    ]


def test_every_picture_file_the_readme_names_exists() -> None:
    """Check the README's `<picture>`, which the link tests skip because they read only Markdown links."""

    text = README.read_text(encoding="utf-8")
    assert _picture_files(text), "The README names no picture file."
    missing = _missing_picture_files(text, README.parent)
    assert not missing, "The README names picture files that don't exist:\n" + "\n".join(missing)


def test_picture_check_names_each_missing_file(tmp_path: Path) -> None:
    """Report a missing light or dark file, and pass a file that exists or a picture on another site."""

    for name in ("loop light.png", "one.png", "two.png"):
        (tmp_path / name).write_bytes(b"")
    text = (
        "# A title\n<picture>\n"
        '  <source media="(prefers-color-scheme: dark)" srcset="gone-dark.png 2x, https://example.com/a,b.png">\n'
        '  <img alt="The loop." src="loop%20light.png">\n</picture>\n'
        '<img alt="Another." src="gone-light.png">\n<img alt="No address." src="">\n'
        '<img alt="From the repository\'s root." src="/loop%20light.png">\n'
        '<img alt="One name with a comma." srcset="one.png,two.png 2x">\n'
        '<img alt="Two names." srcset="one.png 2x,gone.png">\n<img alt="No address." srcset="">\n'
    )
    assert _missing_picture_files(text, tmp_path) == [
        "line 3: gone-dark.png", "line 6: gone-light.png", "line 7: ",
        "line 9: one.png,two.png", "line 10: gone.png", "line 11: ",
    ]


def test_picture_check_skips_code_examples() -> None:
    """A picture tag shown as code is no picture, and the lines after it keep their numbers."""

    text = (
        'Write `<img src="inline.png">`.\n```html\n<img src="fenced.png">\n```\n'
        '<img alt="The loop." src="loop.png">\n'
    )
    assert _picture_files(text) == [(5, "loop.png")]


def test_bash_blocks_label_each_command() -> None:
    """Apply the plain-language command comment rule to the README and all four guides."""

    for path in (README, RUNNING, PROMPT_LOOP, REFERENCE, IMPROVEMENT_LOOP):
        findings = _uncommented_bash_commands(path.read_text(encoding="utf-8"))
        assert not findings, f"{path.name}: " + ", ".join(findings)


@pytest.mark.parametrize("indent", ["", "    "])
def test_bash_comment_guard_rejects_unlabeled_command(indent: str) -> None:
    """Prove an unlabelled command fails while a continuation is exempt."""

    example = "```bash\n# Explain the first command\nfirst \\\n  argument\nsecond\n```\n"
    example = "\n".join(indent + line for line in example.splitlines())
    assert _uncommented_bash_commands(example) == ["line 5: second"]


def test_every_loop_target_has_a_guide_entry() -> None:
    """Require a bash command in the prompt guide for each Makefile loop target."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")
    targets = {
        target
        for rule in re.finditer(r"^(loop-[\w-]+(?:[ \t]+loop-[\w-]+)*):([^\n]*)$", makefile, re.M)
        if not rule[2].lstrip().startswith("export ")
        for target in rule[1].split()
    }
    section = _section(PROMPT_LOOP.read_text(encoding="utf-8"), "## Improve the prompts")
    commands = {
        command[1]
        for block in re.finditer(r"(?ms)^[ \t]*```bash[ \t]*\n(.*?)^[ \t]*```[ \t]*$", section)
        for command in re.finditer(r"(?m)^[ \t]*make (loop-[\w-]+)(?=\s|$)", block[1])
    }
    assert targets, "No loop targets found in the Makefile."
    assert not targets - commands, "Missing guide commands: " + ", ".join(sorted(targets - commands))
