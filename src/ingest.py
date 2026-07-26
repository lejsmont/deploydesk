"""Compatibility module for the milestone's ``python3 -m src.ingest`` command."""

from __future__ import annotations

from deploydesk.ingest import main

if __name__ == "__main__":
    raise SystemExit(main())
