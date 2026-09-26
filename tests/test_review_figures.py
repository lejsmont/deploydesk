"""Check that numeric claims stay paired with a source or a stated decision."""

from __future__ import annotations

import csv
from pathlib import Path

from dev.review_tools.figures import check_inventory, draft_inventory, find_figures

ROOT = Path(__file__).resolve().parents[1]


def test_repository_figures_have_sources_or_decisions() -> None:
    """A changed document figure must name its source or decision in the same commit."""

    assert check_inventory(ROOT, ROOT / "dev" / "review_tools" / "figures.tsv") == []


def _write_inventory(path: Path, rows: list[tuple[str, int, str, str]]) -> None:
    """Write a small reviewed list for the figure check."""

    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(("file", "line", "figure", "source or decision"))
        writer.writerows(rows)


def test_figure_check_requires_every_value_and_existing_source(tmp_path: Path) -> None:
    """Catch a new figure, a missing report, and a repeated value on one line."""

    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "evals" / "reports").mkdir(parents=True)
    (tmp_path / "docs" / "ARCHITECTURE.md").write_text("", encoding="utf-8")
    (tmp_path / "docs" / "threat-model.md").write_text("", encoding="utf-8")
    (tmp_path / "README.md").write_text("Costs $2 and $2 in 5 ms.\n", encoding="utf-8")
    inventory = tmp_path / "figures.tsv"
    assert find_figures(tmp_path) == [
        ("README.md", 1, "$2"), ("README.md", 1, "$2"), ("README.md", 1, "5 ms")
    ]
    _write_inventory(inventory, [("README.md", 1, "$2", "Source: evals/reports/run.md")])
    errors = check_inventory(tmp_path, inventory)
    assert any("missing 1 figure entry" in error for error in errors)
    assert any("missing source" in error for error in errors)

    _write_inventory(inventory, [
        ("README.md", 1, "$2", ""),
        ("README.md", 1, "$2", "Decision: example"),
        ("README.md", 1, "5 ms", "Decision: example"),
        ("README.md", 1, "99%", "Decision: extra"),
    ])
    errors = check_inventory(tmp_path, inventory)
    assert any("no source or decision" in error for error in errors)
    assert any("stale 1 figure entry" in error for error in errors)

    (tmp_path / "evals" / "reports" / "run.md").write_text("source", encoding="utf-8")
    _write_inventory(inventory, [
        ("README.md", 1, "$2", "Source: evals/reports/run.md"),
        ("README.md", 1, "$2", "Source: evals/reports/run.md"),
        ("README.md", 1, "5 ms", "Decision: documented timeout"),
    ])
    assert check_inventory(tmp_path, inventory) == []


def test_figure_reader_covers_time_rates_and_denominators_without_link_paths(tmp_path: Path) -> None:
    """Track the named unit forms and ignore a number in a Markdown link address."""

    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "ARCHITECTURE.md").write_text("", encoding="utf-8")
    (tmp_path / "docs" / "threat-model.md").write_text("", encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "120 seconds, 15 minutes, 2 hours, 3 days; 120s, 5 ms, 3.4%, 50/53, 53 of 53. "
        "[report](reports/2026-08-07.md) and 5 steps.\n",
        encoding="utf-8",
    )
    assert [value for _, _, value in find_figures(tmp_path)] == [
        "120 seconds", "15 minutes", "2 hours", "3 days", "120s", "5 ms",
        "3.4%", "50/53", "53 of 53",
    ]


def test_figure_sources_survive_line_moves_and_new_docs_are_found(tmp_path: Path) -> None:
    """Keep sources by repeated-value order while a new figure still needs review."""

    (tmp_path / "docs" / "adr").mkdir(parents=True)
    readme = tmp_path / "README.md"
    readme.write_text("First $2.\nLater $2.\n", encoding="utf-8")
    inventory = tmp_path / "figures.tsv"
    _write_inventory(inventory, [
        ("README.md", 1, "$2", "Decision: first example"),
        ("README.md", 2, "$2", "Decision: later example"),
    ])

    readme.write_text("\nFirst $2.\nLater $2.\n", encoding="utf-8")
    assert check_inventory(tmp_path, inventory) == []
    assert draft_inventory(tmp_path, inventory) == [
        ("README.md", 2, "$2", "Decision: first example"),
        ("README.md", 3, "$2", "Decision: later example"),
    ]

    (tmp_path / "docs" / "running.md").write_text("Wait 5 ms.\n", encoding="utf-8")
    assert any("missing 1 figure entry" in error for error in check_inventory(tmp_path, inventory))
    assert draft_inventory(tmp_path, inventory)[-1] == ("docs/running.md", 1, "5 ms", "")


def test_new_repeated_figure_does_not_take_an_older_source(tmp_path: Path) -> None:
    """Clear all reviews for a value when its number of occurrences changes."""

    (tmp_path / "docs" / "adr").mkdir(parents=True)
    readme = tmp_path / "README.md"
    readme.write_text("Old $2.\n", encoding="utf-8")
    inventory = tmp_path / "figures.tsv"
    _write_inventory(inventory, [("README.md", 1, "$2", "Decision: old example")])

    readme.write_text("New $2.\nOld $2.\n", encoding="utf-8")
    assert any("missing 1 figure entry" in error for error in check_inventory(tmp_path, inventory))
    assert draft_inventory(tmp_path, inventory) == [
        ("README.md", 1, "$2", ""),
        ("README.md", 2, "$2", ""),
    ]
