"""Small greeting example kept as a minimal package smoke-test target."""


def hello(name: str) -> str:
    """Return a greeting for a supplied name.

    Args:
        name: Name to include in the greeting.

    Returns:
        Greeting string in ``Hello, {name}`` format.
    """

    return f"Hello, {name}"
