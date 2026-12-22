"""Check review tool orchestration and the reviewed Vulture exemptions."""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from dev.review_tools import scan as review_scan
from dev.review_tools.markdown import likely_passives, long_sentences

ROOT = Path(__file__).resolve().parents[1]


def test_vulture_allowlist_has_one_reason_directly_above_each_name() -> None:
    """Require one written reason beside each name that Vulture ignores."""

    source = (ROOT / "dev" / "review_tools" / "vulture_allowlist.py").read_text(
        encoding="utf-8"
    )
    lines = source.splitlines()
    names = [node for node in ast.parse(source).body
             if isinstance(node, ast.Expr) and isinstance(node.value, ast.Name)]
    why_lines = [index for index, line in enumerate(lines) if line.startswith("# why: ")]
    assert len({node.value.id for node in names}) == len(names)
    assert why_lines == [node.lineno - 2 for node in names]
    assert all(lines[index].removeprefix("# why: ").strip() for index in why_lines)


def test_review_scan_keeps_findings_advisory_and_runs_required_checks(monkeypatch) -> None:
    """Advisory findings and broken parked-loop tests must not stop the source checks."""

    commands = []
    coverage_files = []
    monkeypatch.setattr(review_scan, "prose_files", lambda root: [])

    def fake_run(command: list[str], **kwargs):
        commands.append(command)
        if "coverage" in command:
            coverage_files.append(kwargs["env"]["COVERAGE_FILE"])
            if "--source=improvement_loop" in command or "improvement_loop/tests" in command:
                return SimpleNamespace(returncode=1)
        return SimpleNamespace(returncode={1: 3, 2: 8}.get(len(commands), 0))

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert review_scan.main() == 0
    assert len(commands) == 4
    assert "vulture" in commands[0]
    assert "improvement_loop" in commands[0]
    assert "prompt_loop" in commands[0]
    assert "dev/review_tools/vulture_allowlist.py" in commands[0]
    assert commands[0][commands[0].index("--exclude") + 1] == "improvement_loop/tests,prompt_loop/tests"
    assert commands[0][commands[0].index("--ignore-decorators") + 1] == (
        "@model_validator,@field_validator,@pytest.fixture,@app.*,@server.tool"
    )
    assert "--min-similarity-lines=8" in commands[1]
    assert "improvement_loop" in commands[1]
    assert "prompt_loop" in commands[1]
    assert [command[2] for command in commands[2:]] == ["coverage"] * 2
    assert commands[2][3:] == ["run", "--source=src,prompt_loop", "-m", "pytest", "-q"]
    assert "--include=src/deploydesk/*,src/deploydesk_gateway/*,prompt_loop/*" in commands[3]
    assert "--omit=prompt_loop/tests/*" in commands[3]
    assert len(coverage_files) == 2
    assert len(set(coverage_files)) == 1
    assert not Path(coverage_files[0]).is_relative_to(ROOT)


def test_review_scan_fails_on_tool_error(monkeypatch) -> None:
    """Do not confuse an advisory finding with a broken tool invocation."""

    calls = []
    monkeypatch.setattr(review_scan, "prose_files", lambda root: [])

    def failed_run(command: list[str], **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=2)

    monkeypatch.setattr(subprocess, "run", failed_run)
    assert review_scan.main() == 1
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("local_venv", "interpreter", "install_command"),
    [
        (True, ".venv/bin/python", "make install"),
        (False, "bin/python3", "make install"),
        (True, "another venv/bin/python", "PYTHON='{root}/another venv/bin/python' make install"),
    ],
    ids=["project-venv", "python3-fallback", "custom-venv"],
)
def test_review_scan_names_install_command_when_tool_is_missing(
    monkeypatch, capsys, tmp_path, local_venv, interpreter, install_command,
) -> None:
    """Tell the user how to install review tools for the interpreter that ran the scan."""

    if local_venv:
        local_python = tmp_path / ".venv/bin/python"
        local_python.parent.mkdir(parents=True)
        local_python.touch()
    monkeypatch.setattr(review_scan, "ROOT", tmp_path)
    monkeypatch.setattr(review_scan.sys, "executable", str(tmp_path / interpreter))
    monkeypatch.setattr(review_scan.shutil, "which", lambda name: str(tmp_path / "bin" / name))
    monkeypatch.setattr(review_scan.importlib.util, "find_spec", lambda name: None)

    assert review_scan.main() == 2
    assert capsys.readouterr().err.splitlines()[-1] == (
        f"Install them with: {install_command.format(root=tmp_path)}"
    )


def test_sentence_list_reports_planted_sentence_then_clears_after_repair() -> None:
    """Report a wrapped 26-word sentence, and remove its finding after it becomes two sentences."""

    first = " ".join(f"word{number}" for number in range(1, 14))
    second = " ".join(f"word{number}" for number in range(14, 27))
    assert long_sentences(f"# Heading\n\n{first}\n{second}.\n") == [
        (3, 26, f"{first} {second}.")
    ]
    assert long_sentences(f"{first}.\n{second}.\n") == []
    assert long_sentences(" ".join(["word"] * 25) + ".") == []


def test_sentence_list_reads_table_cells_but_skips_headings_and_both_fence_styles() -> None:
    """Read table bodies while ignoring headings and either style of fenced example."""

    long = " ".join(["word"] * 26) + "."
    text = f"# {long}\n| Header |\n| --- |\n| {long} |\n```mermaid\nA[\"{long}\"]\n```\n~~~text\n{long}\n~~~\n"
    assert long_sentences(text) == [(4, 26, long)]
    assert long_sentences(f"{long}\n===\n\n{long} | Words\n--- | ---\n{long} | Words\n") == [(6, 26, long)]


def test_sentence_list_reports_26_word_table_cell_but_not_25_word_cell_or_header() -> None:
    """Pin the word limit and row number without counting a long table header."""

    long = " ".join(["word"] * 26) + "."
    short = " ".join(["word"] * 25) + "."
    text = f"| {long} | Header |\n| :--- | ---: |\n| {short} | {long} |\n"
    assert long_sentences(text) == [(3, 26, long)]


def test_sentence_list_does_not_join_neighbouring_table_cells() -> None:
    """Keep two short cells separate even when their combined word count exceeds 25."""

    short = " ".join(["word"] * 13)
    assert long_sentences(f"Left | Right\n--- | ---\n{short} | {short}\n") == []


@pytest.mark.parametrize("pipe", ["`left | right`", r"left \| right"])
def test_sentence_list_keeps_code_and_escaped_pipes_inside_table_cells(pipe: str) -> None:
    """A protected pipe must not split one long cell into two short fragments."""

    words = " ".join(["word"] * 12)
    sentence = f"{words} {pipe} {words}."
    text = f"| Header | Next |\n| --- | --- |\n| {sentence} | Short. |\n"
    assert long_sentences(text) == [(3, 26, sentence.replace("`", ""))]


def test_sentence_list_splits_bold_lead_ins_and_keeps_code_names_as_words() -> None:
    """A bold title is separate; code dots and link destinations must not split the sentence."""

    words = " ".join(["word"] * 24)
    for lead in ("**A short title.**", "**A short title:**", "**A short title**:"):
        text = f"{lead} {words} [a link](https://example.com/very.long.path)."
        assert long_sentences(text) == [(1, 26, f"{words} a link.")]
    assert long_sentences(f"{words} `proposal.py` answers.") == [
        (1, 26, f"{words} proposal.py answers.")
    ]


@pytest.mark.parametrize("phrase", [
    "is loaded", "is never edited", "wasn't saved", "isn't saved", "aren't saved", "weren't saved",
    "is not saved", "is safely loaded", "gets written", "was taken", "are found", "is kept",
    "was built", "is made", "is sent", "is set", "is run", "is read", "is held", "is shown",
    "is given", "is done", "is seen", "is lost", "is put", "isn't opened", "isn’t saved",
    "is frozen", "am given", "be read", "being kept", "been made", "get put", "got loaded",
    "getting shown", "gotten taken",
    "is left", "is cut", "is told", "be paid", "is drawn", "is known", "is split",
    "is meant", "is spent", "is brought", "is caught", "is thrown", "is grown",
    "is chosen", "is broken", "is hidden", "is spoken", "is driven", "is proven",
    "is gotten", "is forgotten", "is fallen", "is beaten", "is stolen", "is eaten",
])
def test_passive_list_reports_auxiliary_modifier_and_participle(phrase: str) -> None:
    """Report the required verb forms and participles in a visible sentence."""

    sentence = f"The file {phrase}."
    assert likely_passives(sentence) == [(1, phrase, sentence)]


@pytest.mark.parametrize("text", [
    'A charge is "captured" when the company takes the money.',
    "is then", "is often", "is even", "is between", "is open",
])
def test_passive_list_does_not_treat_other_en_words_as_participles(text: str) -> None:
    """Skipping a quote must not make nearby non-verbs count as passive participles."""

    assert likely_passives(text) == []


def test_passive_list_uses_matched_line_in_wrapped_prose_and_reads_table_cells() -> None:
    """Locate the passive on its own line, and keep separate findings in table cells."""

    text = "The file\nis loaded.\n\n| Header | Next |\n| --- | --- |\n| It was made. | It is kept. |\n"
    assert likely_passives(text) == [
        (2, "is loaded", "The file is loaded."),
        (6, "was made", "It was made."),
        (6, "is kept", "It is kept."),
    ]


def test_passive_list_skips_active_voice_quotes_code_headings_and_fences() -> None:
    """Quoted examples and code cannot become advice to rewrite someone else's words."""

    text = (
        '# The file is loaded\n\nThe script loads the file.\n'
        '"The file is loaded." “The file is never edited.”\n'
        '`The file was saved.`\n[active link](https://example.com/the-file-is-loaded)\n'
        '```text\nThe file is written.\n```\n~~~text\nThe file is found.\n~~~\n'
        '| The file is loaded | Header |\n| --- | --- |\n'
        '| "The file is loaded." | `is kept` |\n'
        '\nThe file is loaded\n===\n'
    )
    assert likely_passives(text) == []


def test_passive_list_skips_wrapped_quotes_but_keeps_the_following_passive() -> None:
    """Hide a quotation across wrapped lines without losing the next finding's line."""

    text = 'She wrote "the file\nis loaded".\nIt was saved.\n'
    assert likely_passives(text) == [(3, "was saved", "It was saved.")]


@pytest.mark.parametrize("ticks", ["`", "``"])
def test_passive_list_skips_wrapped_code_spans_and_preserves_the_next_line(ticks: str) -> None:
    """A code span across lines must hide its passive without moving the following finding."""

    text = f"Example: {ticks}sample\nis loaded{ticks}.\nThe file was saved.\n"
    assert likely_passives(text) == [(3, "was saved", "The file was saved.")]


@pytest.mark.parametrize(("opening", "closing"), [('"', '"'), ("“", "”")])
def test_passive_list_skips_quotes_across_paragraphs(opening: str, closing: str) -> None:
    """A paragraph break inside a quote must not expose the quoted passive."""

    text = f"She wrote {opening}the file\n\nis loaded.{closing}\nThe file was saved.\n"
    assert likely_passives(text) == [(4, "was saved", "The file was saved.")]


def _git(root: Path, *arguments: str) -> None:
    """Run Git in a temporary test repository; raise when an operation fails."""

    subprocess.run(["git", "-C", str(root), *arguments], check=True, capture_output=True, text=True)


def test_review_scan_prose_files_include_changed_adrs_and_always_include_index_and_template(tmp_path) -> None:
    """Read edited, staged and new ADRs while skipping unchanged committed records."""

    adr = tmp_path / "docs" / "adr"
    adr.mkdir(parents=True)
    names = ["README.md", "0000-adr-template.md", "0001-sealed.md", "0002-edited.md",
             "0003-staged.md", "0004-deleted.md"]
    for name in names:
        (adr / name).write_text("Original.\n", encoding="utf-8")
    readme = tmp_path / "README.md"
    guide = tmp_path / "docs" / "guide.md"
    readme.write_text("Reader introduction.\n", encoding="utf-8")
    guide.write_text("Reader guide.\n", encoding="utf-8")
    _git(tmp_path, "init")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "-m", "Create test records")
    (adr / "0002-edited.md").write_text("Edited.\n", encoding="utf-8")
    staged = adr / "0003-staged.md"
    staged.write_text("Staged.\n", encoding="utf-8")
    _git(tmp_path, "add", staged.relative_to(tmp_path).as_posix())
    # why: Restoring the worktree still leaves a staged change that must stay in the review.
    staged.write_text("Original.\n", encoding="utf-8")
    untracked = adr / "0005-untracked.md"
    untracked.write_text("New.\n", encoding="utf-8")
    (adr / "0004-deleted.md").unlink()
    assert set(review_scan.prose_files(tmp_path)) == {
        readme, guide, adr / "README.md", adr / "0000-adr-template.md",
        adr / "0002-edited.md", staged, untracked,
    }


def test_review_scan_prose_files_handle_renamed_adrs_with_spaces(tmp_path) -> None:
    """Read a renamed record's new path without treating its old path as another status."""

    adr = tmp_path / "docs" / "adr"
    adr.mkdir(parents=True)
    old = adr / "0001-old name.md"
    old.write_text("Original.\n", encoding="utf-8")
    _git(tmp_path, "init")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "-m", "Create test record")
    new = adr / "0001-new name.md"
    _git(tmp_path, "mv", old.relative_to(tmp_path).as_posix(), new.relative_to(tmp_path).as_posix())
    (adr / "0002-new.md").write_text("New.\n", encoding="utf-8")
    assert review_scan.prose_files(tmp_path) == [new, adr / "0002-new.md"]


def test_review_scan_fails_when_git_cannot_list_changed_adrs(monkeypatch, capsys, tmp_path) -> None:
    """A Git failure must stop the command instead of silently skipping changed records."""

    monkeypatch.setattr(review_scan, "ROOT", tmp_path)
    monkeypatch.setattr(review_scan.importlib.util, "find_spec", lambda name: True)
    assert review_scan.main() == 1
    assert "Cannot read prose files" in capsys.readouterr().err


def test_review_scan_prints_both_prose_lists_without_failing(monkeypatch, capsys, tmp_path) -> None:
    """Both lists use one file inventory; their findings must not fail the command."""

    docs = tmp_path / "docs"
    docs.mkdir()
    adr = docs / "adr"
    adr.mkdir()
    long = " ".join(["word"] * 26) + ".\nThe file is loaded.\n"
    for path in (tmp_path / "README.md", docs / "guide.md", docs / "discovery-brief.md",
                 adr / "README.md", adr / "0000-adr-template.md", adr / "record.md"):
        path.write_text(long, encoding="utf-8")
    _git(tmp_path, "init")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "-m", "Create test documents")
    monkeypatch.setattr(review_scan, "ROOT", tmp_path)
    monkeypatch.setattr(review_scan.importlib.util, "find_spec", lambda name: True)
    original_run = subprocess.run
    original_files = review_scan.prose_files
    inventories = []

    def files(root):
        inventories.append(root)
        return original_files(root)

    def run(command, **kwargs):
        if command[0] == "git":
            return original_run(command, **kwargs)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(review_scan, "prose_files", files)
    monkeypatch.setattr(subprocess, "run", run)
    assert review_scan.main() == 0
    assert inventories == [tmp_path]
    output = capsys.readouterr().out
    assert "Prose sentences over 25 words (review each finding)" in output
    assert "Likely passive voice (keep one that describes a state; rewrite one that hides who acts)" in output
    assert "README.md:1: 26 words" in output
    assert "README.md:2: is loaded — The file is loaded." in output
    assert "docs/guide.md:1: 26 words" in output
    assert output.count("docs/discovery-brief.md:1: 26 words") == 1
    assert "docs/adr/README.md:1: 26 words" in output
    assert "docs/adr/README.md:2: is loaded" in output
    assert "docs/adr/0000-adr-template.md:1: 26 words" in output
    assert "docs/adr/0000-adr-template.md:2: is loaded" in output
    assert "record.md" not in output


def test_scan_coverage_packages_match_make_check():
    """The advisory scan reads unrun lines from every package in the quality gate."""
    import re
    root = Path(__file__).resolve().parents[1]
    make = (root / "Makefile").read_text()
    scan = (root / "dev/review_tools/scan.py").read_text()
    assert set(re.search(r"--include='([^']+)'", make).group(1).split(",")) == set(
        re.search(r'--include=([^"\']+)', scan).group(1).split(","))
