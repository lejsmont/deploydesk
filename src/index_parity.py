"""Entry point for checking that Chroma and pgvector return the same candidates."""

from __future__ import annotations

from deploydesk.offline.index_parity import main

if __name__ == "__main__":
    raise SystemExit(main())
