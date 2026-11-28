"""DeployDesk package namespace."""

import os

# why: ONNX Runtime, which Chroma and FastEmbed load, otherwise keeps telemetry and a device id in
# the home folder, or writes ":memory:.ses" in the working folder when it can't. setdefault keeps
# a value that the environment already sets.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
