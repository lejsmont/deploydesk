from deploydesk.greetings import hello


def test_hello_name_returns_greeting() -> None:
    assert hello("Ada") == "Hello, Ada"
