"""Split the new questions into a working set and a held-out set, once.

``make loop-split SEED=<number>`` runs the draw. Beside each set it writes a ``.meta.json`` that
records the seed and both files the draw read, so the same draw can be made again.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import random
from contextlib import ExitStack
from pathlib import Path

from deploydesk.offline.eval import PROJECT_ROOT, load_adjudication_cases

logger = logging.getLogger(__name__)
# why: The person running the loop agreed on six held-out questions before the first draw. A new
# count needs a new agreement, and a new draw that makes earlier loop results incomparable.
HELD_OUT_COUNT = 6
DEFAULT_SOURCE = PROJECT_ROOT / "evals/datasets/fresh_adjudication.jsonl"
DEFAULT_EXCLUSIONS = PROJECT_ROOT / "prompt_loop/data/held_out_exclusions.json"


def split_questions(source: Path, exclusions: Path, *, seed: int) -> tuple[Path, Path]:
    """Draw the held-out questions, and write both sets beside ``source``.

    The draw picks ``HELD_OUT_COUNT`` different ``defect_class`` values, then one question of each.
    It never picks an id listed in ``exclusions``. Each row is copied from ``source`` byte for byte.

    Args:
        source: The question set to split.
        exclusions: JSON file whose ``ids`` must stay in the working set.
        seed: The number that makes the draw repeatable.

    Returns:
        The working-set path and the held-out-set path. A ``.meta.json`` beside each records the
        seed, the two files the draw read, and the SHA-256 of each.

    Raises:
        FileExistsError: If any of the four output files already exists.
        ValueError: If a question is invalid, or fewer than ``HELD_OUT_COUNT`` kinds remain.
        OSError: If reading or writing a file fails.
    """

    working = source.parent / "loop_working.jsonl"
    held_out = source.parent / "loop_held_out.jsonl"
    paths = (working, held_out, working.with_suffix(".meta.json"), held_out.with_suffix(".meta.json"))
    for path in paths:
        if path.exists():
            raise FileExistsError(f"refusing to replace {path}")
    source_bytes = source.read_bytes()
    cases = load_adjudication_cases(source)
    exclusions_bytes = exclusions.read_bytes()
    excluded = set(json.loads(exclusions_bytes)["ids"])
    groups: dict[str, list[str]] = {}
    for case in cases:
        if case.id not in excluded:
            groups.setdefault(case.defect_class, []).append(case.id)
    if len(groups) < HELD_OUT_COUNT:
        raise ValueError(f"fewer than {HELD_OUT_COUNT} eligible defect_class values remain")
    draw = random.Random(seed)
    kinds = draw.sample(sorted(groups), HELD_OUT_COUNT)
    chosen = {draw.choice(groups[kind]) for kind in kinds}
    meta = (json.dumps({"seed": seed, "source": os.path.relpath(source, PROJECT_ROOT),
                        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
                        "exclusions": os.path.relpath(exclusions, PROJECT_ROOT),
                        "exclusions_sha256": hashlib.sha256(exclusions_bytes).hexdigest()}) + "\n").encode()
    # why: Copying each line, not its parsed value, keeps every row identical to the source,
    # spacing and line ending included. The loader skips blank lines, so this does too.
    lines = [line for line in source_bytes.splitlines(keepends=True) if line.strip()]
    rows = list(zip(cases, lines, strict=True))
    contents = (
        b"".join(line for case, line in rows if case.id not in chosen),
        b"".join(line for case, line in rows if case.id in chosen),
        meta, meta,
    )
    # why: Opening with "x" also refuses when another process creates a file after the check above.
    with ExitStack() as stack:
        streams = [stack.enter_context(path.open("xb")) for path in paths]
        for stream, content in zip(streams, contents, strict=True):
            stream.write(content)
    logger.info("loop_questions_split", extra={"seed": seed, "source": str(source),
                                             "held_out_count": len(chosen)})
    return working, held_out


def main(argv: list[str] | None = None) -> int:
    """Run one draw from the command line.

    Returns 0 after writing both sets, and 1 when the seed is missing or the draw is refused.
    """

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", default="")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--exclusions", type=Path, default=DEFAULT_EXCLUSIONS)
    args = parser.parse_args(argv)
    if not args.seed.strip():
        print("SEED is missing. Run make loop-split SEED=<number>.")
        return 1
    try:
        seed = int(args.seed)
    except ValueError:
        print("SEED must be an integer. Run make loop-split SEED=<number>.")
        return 1
    try:
        paths = split_questions(args.source, args.exclusions, seed=seed)
    except (OSError, ValueError) as exc:
        logger.warning("loop_split_refused", extra={"error_type": type(exc).__name__})
        print(str(exc))
        return 1
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
