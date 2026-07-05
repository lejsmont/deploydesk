"""Compatibility module for the milestone's ``python -m src.cli`` command."""

from __future__ import annotations

from deploydesk.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
