"""Command shim for generating the offline human answer review sheet."""

from deploydesk.review_sheet import main

if __name__ == "__main__":
    raise SystemExit(main())
