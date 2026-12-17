"""Entry point for checking DeployDesk's live Cloud Run service."""

from deploydesk.offline.live_service_check import main

if __name__ == "__main__":
    raise SystemExit(main())
