"""Text helpers for tests that read the README and the running guide."""

import re

MARKDOWN_LINK = re.compile(r"\[[^]]+\]\((?P<target>(?:[^()]|\([^()]*\))*)\)")
REFERENCE_LINK = re.compile(r"^\s{0,3}\[[^]]+\]:\s*(?P<target><[^>]+>|\S+)", re.MULTILINE)


def collapse_whitespace(text: str) -> str:
    """Replace each run of spaces and line breaks with one space.

    Assertions on the result keep passing when a paragraph is rewrapped.
    """

    return " ".join(text.split())
