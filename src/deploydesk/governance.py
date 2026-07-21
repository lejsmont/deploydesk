"""Initialize PostgreSQL governance storage before proposal traffic begins.

This standalone operator command keeps table DDL out of HTTP and CLI request
transactions while leaving ordinary read-only DeployDesk runs database-free.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import TextIO

from deploydesk.config import load_local_env
from deploydesk.proposals import ProposalPersistenceError, initialize_governance_schema

SchemaInitializer = Callable[[], None]


def main(
    *,
    initializer: SchemaInitializer = initialize_governance_schema,
    output: TextIO | None = None,
    error: TextIO | None = None,
) -> int:
    """Run the idempotent governance-schema migration.

    Args:
        initializer: Database migration boundary, injectable for deterministic
            command tests.
        output: Stream for successful migration output.
        error: Stream for expected configuration or persistence failures.

    Returns:
        Process-style exit code: ``0`` when ready and ``1`` when the schema
        cannot be initialized.
    """

    load_local_env()
    out = output or sys.stdout
    err = error or sys.stderr
    try:
        initializer()
    except (ProposalPersistenceError, RuntimeError, ValueError) as exc:
        print(f"Governance schema initialization failed: {exc}", file=err)
        return 1

    print("Governance schema is ready.", file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
