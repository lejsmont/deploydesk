"""List money, time, percentages, and denominators in reader-facing files."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "dev" / "review_tools" / "figures.tsv"
# why: Money, time, rates, and stated denominators are the published claims this review tracks.
FIGURE = re.compile(
    r"(?<![\w])(?:\$-?\d[\d,]*(?:\.\d+)?|-?\d[\d,]*(?:\.\d+)?\s?(?:ms|s|%)"
    r"(?![A-Za-z])|-?\d[\d,]*(?:\.\d+)?\s+"
    r"(?:seconds?|minutes?|hours?|days?)(?![A-Za-z])|\d+(?:/\d+)+|\d+ of \d+)"
)


def find_figures(root: Path) -> list[tuple[str, int, str]]:
    """Return file, line, and value for each named unit in the README and docs."""

    # why: Later reader documents belong at the top of docs; discover them when they arrive.
    paths = [root / "README.md", *sorted((root / "docs").glob("*.md"))]
    paths.extend(sorted((root / "docs" / "adr").glob("*.md")))
    found: list[tuple[str, int, str]] = []
    for path in paths:
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            # why: A number in a link address is a filename, not a published claim.
            line = re.sub(r"\]\([^)]*\)", "]", line)
            found.extend((str(path.relative_to(root)), line_number, match.group())
                         for match in FIGURE.finditer(line))
    return found


def read_inventory(path: Path) -> list[tuple[str, int, str, str]]:
    """Read the reviewed TSV, requiring its four named columns."""

    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != ["file", "line", "figure", "source or decision"]:
            raise ValueError("figure list needs file, line, figure, source or decision columns")
        return [(row["file"], int(row["line"]), row["figure"], row["source or decision"])
                for row in reader]


def draft_inventory(root: Path, path: Path) -> list[tuple[str, int, str, str]]:
    """Refresh line hints, retaining reviews when a figure's count is unchanged."""

    reviewed: dict[tuple[str, str], deque[str]] = defaultdict(deque)
    if path.is_file():
        for file, _, figure, disposition in read_inventory(path):
            reviewed[(file, figure)].append(disposition)
    reviewed_counts = {item: len(decisions) for item, decisions in reviewed.items()}
    found = find_figures(root)
    current_counts = Counter((file, figure) for file, _, figure in found)
    rows = []
    for file, line, figure in found:
        matches = reviewed[(file, figure)]
        # why: An inserted duplicate could otherwise inherit a source checked for an older claim.
        disposition = matches.popleft() if reviewed_counts.get((file, figure)) == current_counts[
            (file, figure)
        ] else ""
        rows.append((file, line, figure, disposition))
    return rows


def check_inventory(root: Path, path: Path) -> list[str]:
    """Report missing, stale, or unsourced figure entries in a reviewed TSV."""

    # why: A line number helps a reviewer find text but must not erase a reviewed source.
    expected = Counter((file, figure) for file, _, figure in find_figures(root))
    actual_rows = read_inventory(path)
    actual = Counter((file, figure) for file, _, figure, _ in actual_rows)
    errors = []
    for item, count in sorted((expected - actual).items()):
        errors.append(f"missing {count} figure entry: {item}")
    for item, count in sorted((actual - expected).items()):
        errors.append(f"stale {count} figure entry: {item}")
    for file, line, figure, disposition in actual_rows:
        if disposition.startswith("Source: "):
            source = root / disposition.removeprefix("Source: ")
            if not source.is_file():
                errors.append(f"missing source for {file}:{line} {figure}: {source}")
        elif not disposition.startswith("Decision: ") or not disposition.removeprefix(
            "Decision: "
        ).strip():
            errors.append(f"no source or decision for {file}:{line} {figure}")
    return errors


def main() -> int:
    """Print a draft TSV or check the saved inventory against the current documents."""

    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--draft", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.draft:
        writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
        writer.writerow(("file", "line", "figure", "source or decision"))
        writer.writerows(draft_inventory(ROOT, INVENTORY))
        return 0
    errors = check_inventory(ROOT, INVENTORY)
    for error in errors:
        print(error, file=sys.stderr)
    print(f"Checked {len(find_figures(ROOT))} figures against {INVENTORY.relative_to(ROOT)}")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
