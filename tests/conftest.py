"""Set the telemetry default before pytest imports test modules."""

import os

# why: Some tests import Chroma before they import DeployDesk.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
