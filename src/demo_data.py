"""Expose the offline command that writes the demo site's data."""

from deploydesk.offline.demo_data import main

if __name__ == "__main__":
    raise SystemExit(main())
