"""Text helpers for tests that read the README and the running guide."""


def collapse_whitespace(text: str) -> str:
    """Replace each run of spaces and line breaks with one space.

    Assertions on the result keep passing when a paragraph is rewrapped.
    """

    return " ".join(text.split())
