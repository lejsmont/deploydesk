"""Compatibility module for the operator pgvector migration command."""

from __future__ import annotations

from deploydesk.pgvector_migration import main

if __name__ == "__main__":
    raise SystemExit(main())
