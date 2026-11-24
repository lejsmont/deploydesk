"""Expose the demo recording command on the host and inside the image."""

from deploydesk.offline.demo_record import main

if __name__ == "__main__":
    raise SystemExit(main())
