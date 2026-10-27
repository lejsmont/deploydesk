"""Check the reading-test command with synthetic files and a client that sends no requests."""

from __future__ import annotations

import math
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import anthropic
import pytest
from dev.review_tools import reader_test

import deploydesk.llm as llm

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def reading(tmp_path, monkeypatch):
    """Provide two inputs, a copy of the working skill, and valid synthetic settings."""

    folder = tmp_path / "dev" / "reader-tests" / "example"
    folder.mkdir(parents=True)
    (folder / "passage.md").write_text("The check stops when two labels disagree.\n")
    (folder / "questions.md").write_text("Why does the check stop?\n")
    skill = tmp_path / "dev" / "skills" / "write-for-readers.md"
    skill.parent.mkdir()
    skill.write_text((PROJECT_ROOT / "dev/skills/write-for-readers.md").read_text())
    monkeypatch.setattr(reader_test, "ROOT", tmp_path)
    monkeypatch.setattr(reader_test, "load_local_env", lambda: None)
    monkeypatch.setattr(llm, "load_local_env", lambda: None)
    monkeypatch.setenv("TEST", "example")
    monkeypatch.delenv("CONFIRM", raising=False)
    monkeypatch.setenv("READER_TEST_API_KEY", "synthetic-reader-key")
    monkeypatch.setenv("READER_TEST_INPUT_USD_PER_MTOK", "1")
    monkeypatch.setenv("READER_TEST_OUTPUT_USD_PER_MTOK", "5")
    sdk = Mock()
    sdk.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="The passage does not state why.\n")],
        stop_reason="end_turn", usage=SimpleNamespace(input_tokens=100, output_tokens=20),
    )
    builder = Mock(return_value=sdk)
    monkeypatch.setattr(anthropic, "Anthropic", builder)
    return SimpleNamespace(folder=folder, skill=skill, sdk=sdk, builder=builder)


def _refused(capsys, reading, phrase):
    """Require a single refusal line before any client exists or reply is saved."""

    assert reader_test.main() == 1
    output = capsys.readouterr().out.splitlines()
    assert len(output) == 1
    assert phrase in output[0]
    reading.builder.assert_not_called()
    assert not (reading.folder / "reply.md").exists()


@pytest.mark.parametrize("confirmation", [None, "", "0", "true", "01", " 1"])
def test_reader_estimate_never_creates_client(reading, monkeypatch, capsys, confirmation):
    """Only the exact confirmation value permits a client and a call."""

    if confirmation is not None:
        monkeypatch.setenv("CONFIRM", confirmation)
    assert reader_test.main() == 0
    output = capsys.readouterr().out
    _, prompt = reader_test._prepare_prompt()
    cost = (len(prompt) / reader_test.CHARS_PER_TOKEN + reader_test.MAX_OUTPUT_TOKENS * 5) / 1_000_000
    assert f"Estimated cost: about ${math.ceil(cost * 10_000) / 10_000:.4f}" in output
    assert f"output token limit: {reader_test.MAX_OUTPUT_TOKENS}." in output
    assert "Prices in USD per million tokens: input: 1; output: 5." in output
    assert "No call was made." in output
    reading.builder.assert_not_called()
    assert not (reading.folder / "reply.md").exists()


def test_reader_call_sends_exact_skill_prompt_and_saves_reply(reading, monkeypatch, capsys, caplog):
    """The real adapter sends only the filled prompt and reports the saved reply's cost."""

    monkeypatch.setenv("CONFIRM", "1")
    monkeypatch.setenv("READER_TEST_MODEL", "synthetic-model")
    skill = reading.skill.read_text()
    template = skill.split("Test-reader prompt:\n\n```text\n", 1)[1].split("```", 1)[0]
    passage = (reading.folder / "passage.md").read_text()
    questions = (reading.folder / "questions.md").read_text()
    with caplog.at_level("INFO"):
        assert reader_test.main() == 0
    sent = reading.sdk.messages.create.call_args.kwargs
    assert sent == {
        "model": "synthetic-model", "max_tokens": reader_test.MAX_OUTPUT_TOKENS,
        "messages": [{"role": "user", "content": template.format(passage=passage, questions=questions)}],
        "extra_body": None,
    }
    assert reading.builder.call_args.kwargs["api_key"] == "synthetic-reader-key"
    assert (reading.folder / "reply.md").read_text() == "The passage does not state why.\n"
    output = capsys.readouterr().out.splitlines()
    assert "Model: synthetic-model" in output
    date = next(line.removeprefix("Date: ") for line in output if line.startswith("Date: "))
    assert datetime.fromisoformat(date).utcoffset().total_seconds() == 0
    assert "Input tokens: 100" in output
    assert "Output tokens: 20" in output
    assert "Cost: $0.000200" in output
    assert f"Reply: {reading.folder / 'reply.md'}" in output
    assert "Replaced the earlier reply." not in output
    record = next(item for item in caplog.records if item.message == "reader_test_reply_saved")
    assert record.input_tokens == 100 and record.output_tokens == 20 and record.replaced is False


def test_reader_replaces_reply_without_reading_it(reading, monkeypatch, capsys):
    """An earlier reply is replaced, and only the two intended inputs are opened for reading."""

    monkeypatch.setenv("CONFIRM", "1")
    (reading.folder / "reply.md").write_text("Earlier reply")
    (reading.folder / "answers.md").write_text("Private correct answers")
    (reading.folder / "unrelated.md").write_text("Unrelated material")
    original = Path.open
    opened = []

    def checked_open(path, mode="r", *args, **kwargs):
        if path.parent == reading.folder and "r" in mode:
            opened.append(path.name)
            assert path.name in {"passage.md", "questions.md"}
        return original(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", checked_open)
    assert reader_test.main() == 0
    assert opened == ["passage.md", "questions.md"]
    assert "Replaced the earlier reply." in capsys.readouterr().out
    assert "Private correct answers" not in reading.sdk.messages.create.call_args.kwargs["messages"][0]["content"]


def test_reader_placeholder_text_in_inputs_is_preserved(reading, monkeypatch):
    """Input text resembling a template field must not become the other input."""

    (reading.folder / "passage.md").write_text("Literal {questions} in the passage.")
    (reading.folder / "questions.md").write_text("Literal {passage} in the questions.")
    monkeypatch.setenv("CONFIRM", "1")
    assert reader_test.main() == 0
    prompt = reading.sdk.messages.create.call_args.kwargs["messages"][0]["content"]
    assert "Literal {questions} in the passage." in prompt
    assert "Literal {passage} in the questions." in prompt


@pytest.mark.parametrize("name", [None, "", "..", ".", "../example", "a/b", "a\\b", "a..b", "/tmp", "a b", "a\nb", "$(touch injected)"])
def test_reader_refuses_unusable_name(reading, monkeypatch, capsys, name):
    """Missing names, paths, and shell text fail before files or settings are read."""

    if name is None:
        monkeypatch.delenv("TEST")
    else:
        monkeypatch.setenv("TEST", name)
    _refused(capsys, reading, "TEST must be a plain folder name")


@pytest.mark.parametrize("name", ["ordinary", "example-2", "example_2", "example.2"])
def test_reader_accepts_plain_names(reading, monkeypatch, name):
    """Simple folder names allow digits, hyphens, underscores, and single dots."""

    reading.folder.rename(reading.folder.with_name(name))
    monkeypatch.setenv("TEST", name)
    assert reader_test.main() == 0


def test_reader_refuses_missing_folder(reading, monkeypatch, capsys):
    """A missing folder fails before the settings check."""

    monkeypatch.setenv("TEST", "missing")
    _refused(capsys, reading, "Test folder is missing")


def test_reader_refuses_linked_folder(reading, monkeypatch, capsys):
    """A folder link cannot expose files from another location."""

    reading.folder.with_name("linked").symlink_to(reading.folder, target_is_directory=True)
    monkeypatch.setenv("TEST", "linked")
    _refused(capsys, reading, "symbolic link")


@pytest.mark.parametrize("name", ["passage.md", "questions.md"])
@pytest.mark.parametrize("defect", ["missing", "empty", "blank", "directory", "encoding", "link"])
def test_reader_refuses_unreadable_input(reading, capsys, name, defect):
    """Each required input must be a readable, nonempty UTF-8 file and not a link."""

    path = reading.folder / name
    path.unlink()
    if defect == "empty":
        path.write_text("")
    elif defect == "blank":
        path.write_text(" \n\t")
    elif defect == "directory":
        path.mkdir()
    elif defect == "encoding":
        path.write_bytes(b"\xff")
    elif defect == "link":
        path.symlink_to(reading.folder / "questions.md" if name == "passage.md" else reading.folder / "passage.md")
    _refused(capsys, reading, name if defect != "encoding" else "decode")


@pytest.mark.parametrize("name", ["passage.md", "questions.md"])
@pytest.mark.parametrize("marker", reader_test.MARKERS)
def test_reader_refuses_prompt_marker(reading, capsys, name, marker):
    """Every opening and closing marker is refused in either input, with its filename."""

    (reading.folder / name).write_text(f"Ordinary text {marker} ordinary text")
    _refused(capsys, reading, f"Input contains a prompt marker: {reading.folder / name}")


@pytest.mark.parametrize("defect", ["file", "section", "label", "block", "passage", "questions"])
def test_reader_refuses_missing_skill_prompt_parts(reading, capsys, defect):
    """The command refuses each missing part instead of keeping its own fallback prompt."""

    text = reading.skill.read_text()
    if defect == "file":
        reading.skill.unlink()
    else:
        old, new = {
            "section": ("## 5.", "## 9."), "label": ("Test-reader prompt:", "Other prompt:"),
            "block": ("```text", "```other"), "passage": ("{passage}", "passage"),
            "questions": ("{questions}", "questions"),
        }[defect]
        reading.skill.write_text(text.replace(old, new))
    _refused(capsys, reading, "write-for-readers.md" if defect == "file" else "Test-reader prompt")


@pytest.mark.parametrize("variable", ["READER_TEST_INPUT_USD_PER_MTOK", "READER_TEST_OUTPUT_USD_PER_MTOK"])
@pytest.mark.parametrize("value", [None, "", "0", "-1", "nan", "inf", "abc"])
def test_reader_refuses_missing_or_invalid_price(reading, monkeypatch, capsys, variable, value):
    """Both prices must be present, finite, and positive before even an estimate."""

    if value is None:
        monkeypatch.delenv(variable)
    else:
        monkeypatch.setenv(variable, value)
    _refused(capsys, reading, variable)


def test_reader_refuses_missing_key_and_ignores_answer_key(reading, monkeypatch, capsys):
    """The answer model's key must not substitute for either allowed reading-test key."""

    monkeypatch.delenv("READER_TEST_API_KEY")
    monkeypatch.setenv("LLM_API_KEY", "synthetic-unrelated-key")
    _refused(capsys, reading, "READER_TEST_API_KEY or ANTHROPIC_API_KEY is required")


@pytest.mark.parametrize("reader_key", [None, "", "  "])
def test_reader_uses_anthropic_key_fallback(reading, monkeypatch, reader_key):
    """An absent or blank reading-test key uses the provider key."""

    if reader_key is None:
        monkeypatch.delenv("READER_TEST_API_KEY")
    else:
        monkeypatch.setenv("READER_TEST_API_KEY", reader_key)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic-provider-key")
    monkeypatch.setenv("CONFIRM", "1")
    assert reader_test.main() == 0
    assert reading.builder.call_args.kwargs["api_key"] == "synthetic-provider-key"


@pytest.mark.parametrize("reason", ["max_tokens", "pause_turn", "refusal", "tool_use", "stop_sequence", "model_context_window_exceeded", "unknown", None])
def test_reader_refuses_unfinished_reply(reading, monkeypatch, capsys, reason):
    """Even nonempty text must not replace an earlier reply without a finished turn."""

    monkeypatch.setenv("CONFIRM", "1")
    reading.sdk.messages.create.return_value.stop_reason = reason
    path = reading.folder / "reply.md"
    path.write_text("Earlier reply")
    assert reader_test.main() == 1
    assert "Reader test provider error:" in capsys.readouterr().out
    assert path.read_text() == "Earlier reply"


@pytest.mark.parametrize("failure", ["client", "call", "usage", "empty"])
def test_reader_refuses_provider_errors_without_saving_reply(reading, monkeypatch, capsys, failure):
    """Client, transport, usage, and empty-reply failures produce a safe refusal."""

    monkeypatch.setenv("CONFIRM", "1")
    if failure == "client":
        reading.builder.side_effect = RuntimeError("secret\nprovider detail")
    elif failure == "call":
        reading.sdk.messages.create.side_effect = RuntimeError("secret\nprovider detail")
    elif failure == "usage":
        reading.sdk.messages.create.return_value.usage = None
    else:
        reading.sdk.messages.create.return_value.content = []
    assert reader_test.main() == 1
    output = capsys.readouterr().out
    assert output.splitlines()[-1].startswith("Reader test provider error:")
    assert "secret" not in output
    assert not (reading.folder / "reply.md").exists()


@pytest.mark.parametrize("defect", ["link", "directory"])
def test_reader_refuses_unwritable_reply(reading, monkeypatch, capsys, defect):
    """A reply cannot overwrite another file through a link or replace a directory."""

    monkeypatch.setenv("CONFIRM", "1")
    path = reading.folder / "reply.md"
    if defect == "link":
        path.symlink_to(reading.folder / "passage.md")
    else:
        path.mkdir()
    assert reader_test.main() == 1
    assert "reply.md" in capsys.readouterr().out.splitlines()[-1]
    assert (reading.folder / "passage.md").read_text() == "The check stops when two labels disagree.\n"


def test_reader_default_model_matches_skill():
    """Keep the default model equal to the model named in the working skill's fifth section."""

    skill = (PROJECT_ROOT / "dev/skills/write-for-readers.md").read_text()
    section = skill.split("## 5.", 1)[1].split("## 6.", 1)[0]
    assert re.search(r"Use a smaller model, `([^`]+)`", section)[1] == reader_test.DEFAULT_MODEL


def test_reader_strict_adapter_retains_usage_and_other_callers_keep_their_behavior(reading):
    """The optional stop check preserves billed tokens and changes only callers that select it."""

    reading.sdk.messages.create.return_value.stop_reason = "pause_turn"
    ordinary = llm.AnthropicLLMClient(model="synthetic", api_key="synthetic")
    assert ordinary.generate("Synthetic passage") == "The passage does not state why.\n"
    strict = llm.AnthropicLLMClient(model="synthetic", api_key="synthetic", require_finished_reply=True)
    with pytest.raises(llm.LLMResponseError, match="stop_reason: pause_turn"):
        strict.generate("Synthetic passage")
    assert strict.usage == llm.LLMUsage(input_tokens=100, output_tokens=20)


@pytest.mark.parametrize("strict", [False, True])
def test_reader_adapter_preserves_cutoff_error_and_usage(reading, strict):
    """The existing cutoff error remains distinct, including when the new check is selected."""

    reading.sdk.messages.create.return_value.stop_reason = "max_tokens"
    client = llm.AnthropicLLMClient(model="synthetic", api_key="synthetic", require_finished_reply=strict)
    with pytest.raises(llm.LLMTruncationError):
        client.generate("Synthetic passage")
    assert client.usage == llm.LLMUsage(input_tokens=100, output_tokens=20)


def test_reader_make_target_rejects_shell_text_without_running_it(tmp_path):
    """The real Makefile exports TEST rather than putting it inside a shell recipe."""

    sentinel = tmp_path / "injected"
    result = subprocess.run(
        ["make", "--no-print-directory", "reader-test", f"TEST=x; touch {sentinel}", "CONFIRM="],
        cwd=PROJECT_ROOT, capture_output=True, text=True,
        env={key: value for key, value in os.environ.items() if key != "CONFIRM"},
    )
    assert result.returncode != 0
    assert "TEST must be a plain folder name" in result.stdout
    assert not sentinel.exists()


def test_reader_make_target_exports_inputs_to_the_module(tmp_path):
    """The target passes TEST and CONFIRM as environment values to the requested module."""

    executable = tmp_path / "python-stand-in"
    executable.write_text(
        "#!/usr/bin/env python3\nimport os, sys\n"
        "print(repr((sys.argv[1:], os.environ.get('TEST'), os.environ.get('CONFIRM'))))\n"
    )
    executable.chmod(0o755)
    result = subprocess.run(
        ["make", "--no-print-directory", "reader-test", f"PYTHON={executable}", "TEST=plain-name", "CONFIRM=0"],
        cwd=PROJECT_ROOT, capture_output=True, text=True,
        env={key: value for key, value in os.environ.items() if key not in {"TEST", "CONFIRM"}},
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "(['-m', 'dev.review_tools.reader_test'], 'plain-name', '0')"
