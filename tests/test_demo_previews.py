"""Check the title, description and picture that a shared link can show for each page."""

from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image

from tests.demo_design_helpers import SITE

ORIGIN = "https://deploydesk.dev"
IMAGE_ALT = (
    "DeployDesk's loop: read the question, plan the next step, look up the account, "
    "search the policies, write a draft, check the result, then an answer or a handoff."
)


class _Head(HTMLParser):
    """Keep every occurrence so that even two identical tags fail the check."""

    def __init__(self, page: Path) -> None:
        super().__init__()
        self.page = page
        self.tags: dict[str, list[str]] = defaultdict(list)
        self._in_head = False
        self._in_title = False
        self.feed(page.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Read the title and preview tags inside the head."""
        if tag == "head":
            self._in_head = True
        if not self._in_head:
            return
        if tag == "title":
            self._in_title = True
            self.tags["title"].append("")
        if tag == "meta":
            fields = dict(attrs)
            for attribute in ("name", "property"):
                key = (fields.get(attribute) or "").lower()
                if key:
                    self.tags[f"{attribute}={key}"].append(fields.get("content") or "")

    def handle_data(self, data: str) -> None:
        """Keep the title's text, including any spaces between its words."""
        if self._in_title:
            self.tags["title"][-1] += data

    def handle_endtag(self, tag: str) -> None:
        """Stop reading at the end of the title or head."""
        if tag == "title":
            self._in_title = False
        if tag == "head":
            self._in_head = False

    def one(self, key: str) -> str:
        """Return the sole value for a tag or fail with the page and tag name."""
        values = self.tags[key]
        assert len(values) == 1, f"{self.page}: expected one {key}, found {len(values)}"
        assert values[0].strip(), f"{self.page}: empty {key}"
        return values[0]


def test_every_page_has_its_own_link_preview() -> None:
    """Each page names DeployDesk, gives its own address and describes the shared PNG."""
    pages = sorted(SITE.rglob("*.html"))
    assert pages, "No HTML pages under site/"
    image = SITE / "preview.png"
    assert image.is_file(), f"Missing preview image: {image}"
    with Image.open(image, formats=["PNG"]) as preview:
        width, height = preview.size
        preview.verify()
    assert (width, height) == (1200, 630), f"{image}: expected 1200 × 630 pixels"

    descriptions: dict[str, Path] = {}
    for page in pages:
        relative = page.relative_to(SITE)
        head = _Head(page)
        description = head.one("name=description")
        assert len(description) <= 160, f"{relative}: description exceeds 160 characters"
        assert description not in descriptions, (
            f"{relative}: repeated description from {descriptions[description]}"
        )
        descriptions[description] = relative

        # why: the site serves index.html at the address of its folder, including the root.
        path = relative.parent if relative.name == "index.html" else relative.with_suffix("")
        address = f"{ORIGIN}/" if path == Path(".") else f"{ORIGIN}/{path.as_posix()}/"
        expected = {
            "property=og:type": "website",
            "property=og:site_name": "DeployDesk",
            "property=og:title": head.one("title"),
            "property=og:description": description,
            "property=og:url": address,
            "property=og:image": f"{ORIGIN}/{image.name}",
            "property=og:image:width": str(width),
            "property=og:image:height": str(height),
            "property=og:image:alt": IMAGE_ALT,
            "name=twitter:card": "summary_large_image",
        }
        for key, value in expected.items():
            assert head.one(key) == value, f"{relative}: {key} must be {value!r}"
