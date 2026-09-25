"""Rewrite the saved loop prompt text when its model request intentionally changes."""

from pathlib import Path

from improvement_loop.tests.prompt_snapshot_cases import serialized_prompt_cases

SNAPSHOTS = Path(__file__).with_name("prompt_snapshots.jsonl")


def main() -> None:
    """Write the loop judge's current rendered prompts for review."""

    SNAPSHOTS.write_text(serialized_prompt_cases(), encoding="utf-8")


if __name__ == "__main__":
    main()
