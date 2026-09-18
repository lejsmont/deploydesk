"""Check source or test links in each OWASP row and local links in the whole file.

The row check requires a code or test citation. The file check requires every
local link to exist. A reviewer judges whether a linked file supports its claim.
"""

from __future__ import annotations

import re
from pathlib import Path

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
MARKDOWN_LINK = re.compile(r"\[[^]]+\]\((?P<target>[^)]+)\)")
LOCAL_EVIDENCE_LINK = re.compile(
    r"\[[^]]+\]\((?P<path>\.\./(?:(?:src|tests)/[^)#]+|pyproject\.toml))(?:#[^)]+)?\)"
)


def _local_link_paths(markdown: str) -> list[str]:
    """Return linked file paths, omitting web addresses and section anchors."""

    targets = (match.group("target") for match in MARKDOWN_LINK.finditer(markdown))
    return [target.split("#", maxsplit=1)[0] for target in targets
            if not target.startswith(("https://", "http://", "#"))]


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


def test_every_local_threat_model_link_resolves() -> None:
    """Check file links in the risk table and in the explanatory sections below it."""

    threat_model = THREAT_MODEL.read_text(encoding="utf-8")
    for path in _local_link_paths(threat_model):
        assert (THREAT_MODEL.parent / path).is_file(), f"missing threat-model link: {path}"


def test_readme_security_section_links_to_the_threat_model() -> None:
    """Assert the project entrypoint exposes the evidence-backed security record."""

    readme = README.read_text(encoding="utf-8")

    assert "# Security" in readme
    assert "[OWASP LLM Top 10 threat model](docs/threat-model.md)" in readme


def test_threat_model_names_the_implementer_brief_and_pre_review_check_risks() -> None:
    """Assert the two T5e execution paths remain visible in their OWASP rows."""

    threat_model = THREAT_MODEL.read_text(encoding="utf-8")

    assert "implementer brief" in threat_model
    assert "fence longer than any backtick run" in threat_model
    assert "before a person reads the diff" in threat_model
    assert "The path check is not a sandbox." in threat_model
