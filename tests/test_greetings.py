"""Smoke tests for the example greeting helper."""

from deploydesk.greetings import hello


def test_hello_name_returns_greeting() -> None:
    """Assert ``hello`` formats the supplied name."""

    assert hello("Ada") == "Hello, Ada"
