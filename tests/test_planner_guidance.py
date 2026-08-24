"""Tests for the shared planning procedure and its two small entry files."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = PROJECT_ROOT / "dev" / "skills"
FORBIDDEN_SKILL_NAMES = (
    "Claude",
    "Codex",
    "OpenAI",
    "Anthropic",
    "GPT",
    "VS Code",
    "Cursor",
    "Gemini",
)
PLANNER_WRAPPER = "Follow `dev/skills/plan-fix.md` for case `$ARGUMENTS`.\n"


def test_skills_name_no_coding_assistant_or_vendor() -> None:
    """Assert every shared procedure stays usable by any coding assistant."""

    for skill_path in sorted(SKILL_DIR.rglob("*.md")):
        skill_text = skill_path.read_text(encoding="utf-8")
        for forbidden_name in FORBIDDEN_SKILL_NAMES:
            assert forbidden_name not in skill_text, f"{skill_path} names {forbidden_name}"


def test_planner_wrappers_only_select_the_shared_skill_and_case_id() -> None:
    """Assert each entry file delegates all planning rules to the one procedure."""

    for wrapper_path in (
        PROJECT_ROOT / ".claude" / "commands" / "dd-plan.md",
        PROJECT_ROOT / "dev" / "prompts" / "codex" / "dd-plan.md",
    ):
        assert wrapper_path.read_text(encoding="utf-8") == PLANNER_WRAPPER
