"""Check the colour that the deep dive "Search the policies" sets for itself.

The page draws an archived policy's chunks in a colour of its own, which `site/css/search.css`
sets from the site's tokens, with one value in light mode and another in dark mode. That
stylesheet names two checks in a comment, as a sample deep dive's stylesheet does:
- `pair: --on-archived on --archived, 4.5`: text on the colour can be read;
- `apart: --archived from --work`: colour-blind readers can tell it from the current policy's.

`tests/test_demo_deep_dive.py` runs those checks for the sample pages, and reads token values
from the chosen look's file. These tests run the same checks on the site's stylesheet, and
hold the site's tokens to the look's values for the tokens the checks read.
"""

from __future__ import annotations

from tests.demo_deep_dive_helpers import (
    APART,
    LOOK_TOKENS,
    PAIR,
    SHARED_TOKENS,
    _page_colour_problems,
)
from tests.demo_design_helpers import SITE, SITE_TOKENS, _linear_colour, _token_modes

SEARCH_STYLES = SITE / "css/search.css"


def _checked_tokens(css: str) -> set[str]:
    """Return the tokens that a stylesheet's `pair:` and `apart:` lines name."""
    return {name for pattern in (PAIR, APART) for found in pattern.findall(css) for name in found if name.startswith("--")}


def test_search_pages_own_colour_can_be_read_and_told_apart() -> None:
    """The archived policy's colour passes the two checks its stylesheet names, in both modes."""
    css = SEARCH_STYLES.read_text()
    assert {"--archived", "--on-archived"} <= _checked_tokens(css), (
        "site/css/search.css must name a pair and an apart check for the archived policy's colour")
    problems = _page_colour_problems("site/css/search.css", css)
    assert not problems, "The page's own colour:\n" + "\n".join(problems)


def test_the_site_shows_the_colours_that_the_check_reads() -> None:
    """Each token the checks read has the same colour in the site's tokens as in the look's.

    The check above takes token values from the chosen look's file. If the site's tokens.css
    held another value, the check would pass on a colour that the site doesn't show.
    """
    css = SEARCH_STYLES.read_text()
    own = _token_modes(css)
    site = _token_modes(SITE_TOKENS.read_text())
    shared, look = (_token_modes(tokens.read_text()) for tokens in (SHARED_TOKENS, LOOK_TOKENS))
    for mode in ("light", "dark"):
        shown = site[mode] | own[mode]
        read = shared[mode] | look[mode] | own[mode]
        for name in sorted(_checked_tokens(css)):
            assert _linear_colour(name, shown) == _linear_colour(name, read), (
                f"{mode}: {name} differs between site/css/tokens.css and the look's tokens")


def test_checked_token_reader_finds_both_kinds_of_line() -> None:
    """The reader returns every token of a pair line and of an apart line, and leaves out the ratio."""
    css = "/* pair: --on-old on --old, 4.5\n * apart: --old from --work */"
    assert _checked_tokens(css) == {"--on-old", "--old", "--work"}
