"""Check source or test links in each OWASP row and local links in the whole file.

The row check requires a code or test citation. The file check requires every
local link to exist. A reviewer judges whether a linked file supports its claim.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

from tests._repo_files import repo_markdown

PROJECT_ROOT = Path(__file__).resolve().parents[1]
THREAT_MODEL = PROJECT_ROOT / "docs" / "threat-model.md"
README = PROJECT_ROOT / "README.md"
OWASP_2025_RISKS = (
    "LLM01:2025 Prompt Injection",
    "LLM02:2025 Sensitive Information Disclosure",
    "LLM03:2025 Supply Chain",
    "LLM04:2025 Data and Model Poisoning",
    "LLM05:2025 Improper Output Handling",
    "LLM06:2025 Excessive Agency",
    "LLM07:2025 System Prompt Leakage",
    "LLM08:2025 Vector and Embedding Weaknesses",
    "LLM09:2025 Misinformation",
    "LLM10:2025 Unbounded Consumption",
)
MARKDOWN_LINK = re.compile(r"\[[^]]+\]\((?P<target>(?:[^()]|\([^()]*\))*)\)")
REFERENCE_LINK = re.compile(r"^\s{0,3}\[[^]]+\]:\s*(?P<target><[^>]+>|\S+)", re.MULTILINE)
LOCAL_EVIDENCE_LINK = re.compile(
    r"\[[^]]+\]\((?P<path>\.\./(?:(?:src|tests)/[^)#]+|pyproject\.toml))(?:#[^)]+)?\)"
)


def _local_link_paths(markdown: str) -> list[str]:
    """Return relative linked file paths, omitting web addresses and section anchors."""

    targets = [match.group("target") for match in MARKDOWN_LINK.finditer(markdown)]
    targets.extend(match.group("target") for match in REFERENCE_LINK.finditer(markdown))
    paths = []
    for target in targets:
        # why: Markdown permits an angle-wrapped path or a title after the path.
        if not target.strip():
            continue
        target = target[1:target.index(">")] if target.startswith("<") and ">" in target else target.split()[0]
        parsed = urlsplit(target)
        if parsed.scheme or parsed.netloc or not parsed.path or parsed.path.startswith("/"):
            continue
        paths.append(unquote(parsed.path))
    return paths


def _broken_relative_links(sources: list[Path], root: Path) -> list[str]:
    """Return each missing relative link with its source file for review."""

    return [f"{source.relative_to(root)}: {target}"
            for source in sources
            for target in _local_link_paths(source.read_text(encoding="utf-8"))
            if not (source.parent / target).exists()]


def test_threat_model_maps_every_owasp_2025_risk_to_local_evidence() -> None:
    """Assert each current OWASP risk mitigation cites a local evidence path.

    A separate test checks that the file exists; a person judges whether it
    supports the mitigation claim.
    """

    threat_model = THREAT_MODEL.read_text(encoding="utf-8")
    # why: The risk labels are backticked so the plain-language check reads them as identifiers
    # from an external standard rather than as our own wording.
    risk_rows = [line for line in threat_model.splitlines() if line.startswith("| `LLM")]

    assert [row.split("|", maxsplit=2)[1].strip(" `") for row in risk_rows] == list(
        OWASP_2025_RISKS
    )
    for row in risk_rows:
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        assert len(cells) == 4, f"{row} must retain the four threat-model columns"
        evidence_paths = [match.group("path") for match in LOCAL_EVIDENCE_LINK.finditer(cells[2])]

        assert evidence_paths, f"{row} mitigation needs a local source or test evidence link"


def test_every_relative_markdown_link_resolves() -> None:
    """Check relative links in every repository Markdown file, including new files."""

    broken = _broken_relative_links(repo_markdown(include_vendored=True), PROJECT_ROOT)
    assert not broken, "missing Markdown links:\n" + "\n".join(broken)


def test_relative_link_reader_accepts_inline_and_reference_paths() -> None:
    """Keep both Markdown link forms in the check without treating web URLs as local files."""

    markdown = ("[one](../docs/a.md#part) [web](https://example.com/a) "
                "[named][ref] [space](<../docs/a%20b.md>)\n[ref]: ../tests/test_a.py\n")
    assert _local_link_paths(markdown) == ["../docs/a.md", "../docs/a b.md", "../tests/test_a.py"]
    assert _local_link_paths("[blank]( )") == []


def test_relative_link_check_reports_missing_target(tmp_path: Path) -> None:
    """Show that a new broken link fails instead of merely listing its target."""

    page = tmp_path / "page.md"
    page.write_text("[gone](missing.md)\n", encoding="utf-8")
    assert _broken_relative_links([page], tmp_path) == ["page.md: missing.md"]


def test_readme_security_section_links_to_the_threat_model() -> None:
    """Assert the project entrypoint exposes the evidence-backed security record."""

    readme = README.read_text(encoding="utf-8")

    assert "# Security" in readme
    assert "[OWASP LLM Top 10 threat model](docs/threat-model.md)" in readme


def test_threat_model_names_the_implementer_brief_and_pre_review_check_risks() -> None:
    """Assert implementer-brief and pre-review checks remain visible in their OWASP rows."""

    threat_model = THREAT_MODEL.read_text(encoding="utf-8")

    assert "implementer brief" in threat_model
    assert "fence longer than any backtick run" in threat_model
    assert "before a person reads the diff" in threat_model
    assert "The path check is not a sandbox." in threat_model
