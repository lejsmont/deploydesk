"""Compatibility ASGI entrypoint for ``uvicorn src.app:app``.

The implementation lives in ``deploydesk.app`` so the package owns runtime
behavior; this shim preserves the milestone command shape.
"""

from deploydesk.app import app

__all__ = ["app"]
