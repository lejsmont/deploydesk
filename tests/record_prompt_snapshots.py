"""Rewrite saved agent prompts when their model requests intentionally change."""

from pathlib import Path

from tests.prompt_snapshot_cases import serialized_prompt_cases

SNAPSHOTS = Path(__file__).with_name("prompt_snapshots.jsonl")


def main() -> None:
    """Replace the reviewed prompt record with outputs from the current builders."""

    SNAPSHOTS.write_text(serialized_prompt_cases(), encoding="utf-8")


if __name__ == "__main__":
    main()
