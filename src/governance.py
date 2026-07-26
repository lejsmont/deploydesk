"""Compatibility module for the operator ``python3 -m src.governance`` command."""

from __future__ import annotations

from deploydesk.governance import main

if __name__ == "__main__":
    raise SystemExit(main())
