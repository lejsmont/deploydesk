"""Compatibility module for the human-run ``python3 -m src.summarize_chunks`` command."""

from __future__ import annotations

from deploydesk.offline.chunk_summaries import main

if __name__ == "__main__":
    raise SystemExit(main())
