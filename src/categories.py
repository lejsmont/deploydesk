"""Compatibility module for the human-run ``python3 -m src.categories`` command."""

from __future__ import annotations

from deploydesk.offline.categories import main

if __name__ == "__main__":
    raise SystemExit(main())
