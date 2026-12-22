"""A parser that reads a site page's files, its menu and its noscript words."""

from __future__ import annotations

from html.parser import HTMLParser


class _Page(HTMLParser):
    """Collect what these tests read from a page: its files, its menu and its noscript words."""

    def __init__(self) -> None:
        super().__init__()
        self.files: list[str] = []
        # The address of each menu link marked as the current page.
        self.current: list[str] = []
        self.noscript_paragraphs: list[str] = []
        self._open: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Keep a stylesheet's or a script's address, and a current menu link's address."""
        fields = {name: value or "" for name, value in attrs}
        if tag == "link" and "stylesheet" in fields.get("rel", "").split():
            self.files.append(fields.get("href", ""))
        if tag == "script" and fields.get("src"):
            self.files.append(fields["src"])
        if tag == "a" and "nav" in self._open and fields.get("aria-current") == "page":
            self.current.append(fields.get("href", ""))
        if tag == "p" and "noscript" in self._open:
            self.noscript_paragraphs.append("")
        if tag not in {"link", "meta", "br", "img", "input"}:
            self._open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        """Close the element, and any element left open inside it."""
        if tag in self._open:
            while self._open.pop() != tag:
                pass

    def handle_data(self, data: str) -> None:
        """Add words to the noscript paragraph being read."""
        if "noscript" in self._open and "p" in self._open and self.noscript_paragraphs:
            self.noscript_paragraphs[-1] = " ".join(f"{self.noscript_paragraphs[-1]} {data}".split())

def _read(html: str) -> _Page:
    page = _Page()
    page.feed(html)
    page.close()
    return page
