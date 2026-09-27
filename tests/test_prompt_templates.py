"""Check packaged prompt rendering and the default escape for every input marker."""

from __future__ import annotations

import os
import subprocess
import sys
import tomllib
import zipfile
from fnmatch import fnmatchcase
from pathlib import Path

import pytest

from deploydesk import prompting

ROOT = Path(__file__).resolve().parents[1]


def test_trusted_field_names_match_template_scopes() -> None:
    """Every globally approved trust label belongs to a named prompt."""

    scoped_fields = frozenset(
        field
        for allowed in prompting.TRUSTED_PROMPT_FIELDS.values()
        for field in allowed
    )
    assert prompting.TRUSTED_FIELDS == scoped_fields


@pytest.mark.parametrize(
    ("name", "field", "marker"),
    [
        (name, field, marker)
        # why: Every new ordinary field receives every marker without another test edit.
        for name in sorted(prompting.PROMPT_FIELDS)
        for field in sorted(
            prompting.PROMPT_FIELDS[name] - prompting.TRUSTED_PROMPT_FIELDS[name]
        )
        for marker in prompting.PROMPT_MARKERS[name]
    ],
)
def test_each_untrusted_field_escapes_each_marker_by_default(
    name: str, field: str, marker: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each field changes its marker, and removing the escape changes the result."""

    all_fields = prompting.PROMPT_FIELDS[name]
    trusted_fields = prompting.TRUSTED_PROMPT_FIELDS[name]
    ordinary = {key: "ordinary" for key in all_fields - trusted_fields}
    trusted = {
        key: prompting.TrustedPromptText(key, "fixed")
        for key in trusted_fields
    }
    ordinary[field] = marker
    escaped = prompting.render_prompt(name, ordinary, trusted=trusted)
    assert marker.replace("_", " ") in escaped
    with monkeypatch.context() as patch:
        patch.setattr(prompting, "escape_prompt_boundaries", lambda value, *, markers: value)
        raw = prompting.render_prompt(name, ordinary, trusted=trusted)
    assert raw != escaped


def test_missing_and_unknown_placeholders_raise_named_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A caller omission and a typo in template text stop before a model call."""

    with pytest.raises(prompting.PromptTemplateError, match="unfilled"):
        prompting.render_prompt("summary", {"document": "policy"})
    for template, message in (
        ("@{document} @{chunk} @{surprise}", "unknown prompt placeholders"),
        ("@{document}", "missing template placeholders"),
        ("@{document} @{chunk} @{", "malformed prompt placeholder"),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(prompting, "files", lambda package, text=template: _TemplateText(text))
            with pytest.raises(prompting.PromptTemplateError, match=message):
                prompting.render_prompt("summary", {"document": "policy", "chunk": "part"})


def test_unknown_prompt_name_and_extra_caller_field_raise_named_error() -> None:
    """A new name or an extra caller value stops before a model call."""

    with pytest.raises(prompting.PromptTemplateError, match="unknown prompt"):
        prompting.render_prompt("missing", {})
    with pytest.raises(prompting.PromptTemplateError, match="unknown prompt fields"):
        prompting.render_prompt(
            "summary", {"document": "policy", "chunk": "part", "surprise": "extra"}
        )


def test_untrusted_field_cannot_be_marked_trusted() -> None:
    """The caller cannot use the trust map to bypass escaping for a customer field."""

    with pytest.raises(prompting.PromptTemplateError, match="marked trusted"):
        prompting.TrustedPromptText("document", "DOCUMENT_END")
    with pytest.raises(prompting.PromptTemplateError, match="marked trusted"):
        prompting.render_prompt(
            "answer_draft", {"question": "ordinary"},
            trusted={"context": prompting.TrustedPromptText("prompt", "QUESTION_END")},
        )
    with pytest.raises(prompting.PromptTemplateError, match="marked trusted"):
        prompting.render_prompt(
            "reviewer", {"question": "ordinary", "draft": "ordinary", "tools": "ordinary"},
            trusted={"context": prompting.TrustedPromptText("context", "QUESTION_END")},
        )


class _TemplateText:
    """Return an altered template through the same resource interface as the package."""

    def __init__(self, text: str) -> None:
        """Keep replacement text for one negative test."""

        self.text = text

    def joinpath(self, name: str) -> _TemplateText:
        """Accept the selected resource name without reading the actual template."""

        return self

    def read_text(self, *, encoding: str) -> str:
        """Return the replacement UTF-8 prompt text."""

        return self.text


def test_prompt_templates_load_from_package_archive(tmp_path: Path) -> None:
    """Import a copied package archive away from the checkout and render its prompt."""

    package = ROOT / "src" / "deploydesk"
    archive = tmp_path / "deploydesk-package.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        for path in package.rglob("*"):
            if path.is_file() and path.suffix in {".py", ".txt"}:
                zipped.write(path, path.relative_to(package.parent))
    script = (
        "import deploydesk.prompting as prompting; "
        "print(prompting.__file__); "
        "print(prompting.render_prompt('summary', {'document': 'policy', 'chunk': 'selected'}))"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(archive)!r}); {script}"],
        cwd=tmp_path,
        env={key: value for key, value in os.environ.items() if key != "PYTHONPATH"},
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[0].startswith(str(archive) + "/deploydesk/")
    assert "DOCUMENT_START\npolicy\nDOCUMENT_END" in result.stdout


def test_package_data_patterns_include_every_prompt_file() -> None:
    """The package build settings select every reviewed text file."""

    settings = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    setuptools = settings["tool"]["setuptools"]
    patterns = setuptools["package-data"]["deploydesk.prompts"]
    assert "src" in setuptools["packages"]["find"]["where"]
    assert (ROOT / "src" / "deploydesk" / "prompts" / "__init__.py").is_file()
    files = list((ROOT / "src" / "deploydesk" / "prompts").glob("*.txt"))
    assert {path.stem for path in files} == set(prompting.PROMPT_MARKERS)
    assert all(any(fnmatchcase(path.name, pattern) for pattern in patterns) for path in files)
