"""Small prompt-safety helpers shared by model callers.

This module owns the common operation that prevents untrusted text from closing
a caller's prompt section. The answerer and the offline judge provide their own
section-marker names, while this module keeps the transformation in one place.
"""

from __future__ import annotations

from collections.abc import Iterable


def escape_prompt_boundaries(value: str, *, markers: Iterable[str]) -> str:
    """Break caller-supplied section markers in untrusted prompt text.

    Args:
        value: User, tool, corpus, or stored-result text placed in a prompt.
        markers: Exact section-marker strings reserved by the caller's prompt.

    Returns:
        ``value`` with underscores in every reserved marker replaced by spaces.

    Assumes:
        Callers use markers with underscores and do not treat the spaced form as
        a prompt delimiter.
    """

    escaped = value
    for marker in markers:
        escaped = escaped.replace(marker, marker.replace("_", " "))
    return escaped
