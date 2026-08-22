"""Compatibility module for the offline ``python3 -m src.loop`` command."""

from __future__ import annotations

from deploydesk.loop import main

if __name__ == "__main__":
    raise SystemExit(main())
