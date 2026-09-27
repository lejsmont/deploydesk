"""Compatibility module for the human-run ``python3 -m src.judge`` command."""

from __future__ import annotations

from deploydesk.offline.judge import main

if __name__ == "__main__":
    raise SystemExit(main())
