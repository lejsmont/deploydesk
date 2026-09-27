"""Compatibility module for the milestone's ``python3 -m src.eval`` command."""

from __future__ import annotations

from deploydesk.offline.eval import main

if __name__ == "__main__":
    raise SystemExit(main())
