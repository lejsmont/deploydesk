"""Compatibility module for the offline ``python3 -m src.diagnose`` command."""

from __future__ import annotations

from deploydesk.diagnose import main

if __name__ == "__main__":
    raise SystemExit(main())
