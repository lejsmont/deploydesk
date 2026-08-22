"""Run the offline ``python3 -m src.improvement_proposals`` command.

This shim keeps the command entry point separate from the package implementation.
"""

from deploydesk.improvement_proposals import main

if __name__ == "__main__":
    raise SystemExit(main())
