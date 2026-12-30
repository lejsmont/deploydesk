"""Check the demo site's footer links and verify repository files against local Git objects."""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

from tests.demo_deep_dive_helpers import VOID_TAGS, _site_pages
from tests.demo_design_helpers import PROJECT_ROOT, SITE

REPOSITORY = "https://github.com/lejsmont/deploydesk"
BLOB_PREFIX = f"{REPOSITORY}/blob/"
# why: A commit cannot name its own hash. The links name the commit uploaded before they were added.
UPLOADED_COMMIT = "6133b34ab57235de8dd27391f879e921041d487b"
FOOTER_LINKS = [
    (REPOSITORY, "DeployDesk's code on GitHub"),
    ("https://ludwik.ejsmont.dev/", "Made by Ludwik Ejsmont"),
]
BUILT_LINK_TEXT = "DeployDesk's repository"


@dataclass
class _Element:
    """Keep an open element's attributes, words and links, with its line in the page."""

    tag: str
    attributes: dict[str, str | None]
    line: int
    words: list[str] = field(default_factory=list)
    links: list[_Element] = field(default_factory=list)

    @property
    def text(self) -> str:
        """Return the element's text with spaces and line breaks tidied."""
        return " ".join("".join(self.words).split())

    @property
    def classes(self) -> list[str]:
        """Return the names of the element's CSS classes."""
        return (self.attributes.get("class") or "").split()


class _PageLinks(HTMLParser):
    """Collect all links, footers, picture tags and paragraphs in the hero."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[_Element] = []
        self.footers: list[_Element] = []
        self.tags: list[_Element] = []
        self.hero_paragraphs: list[_Element] = []
        self._open: list[_Element] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Keep each open element so its links and words can be read together."""
        if tag not in VOID_TAGS:
            self._open.append(_Element(tag, dict(attrs), self.getpos()[0]))

    def handle_data(self, data: str) -> None:
        """Add the words to each element that holds them."""
        for element in self._open:
            element.words.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Keep the elements these tests read, including the links they hold."""
        if not any(element.tag == tag for element in self._open):
            return
        while self._open:
            element = self._open.pop()
            if element.tag == "a" and "href" in element.attributes:
                self.links.append(element)
                for parent in self._open:
                    parent.links.append(element)
            if element.tag == "footer":
                self.footers.append(element)
            if "tag" in element.classes:
                self.tags.append(element)
            if element.tag == "p" and any("hero" in parent.classes for parent in self._open):
                self.hero_paragraphs.append(element)
            if element.tag == tag:
                break


def _read_links(html: str) -> _PageLinks:
    reader = _PageLinks()
    reader.feed(html)
    reader.close()
    return reader


def _link_pairs(element: _Element) -> list[tuple[str | None, str]]:
    return [(link.attributes["href"], link.text) for link in element.links]


def _cat_file(root: Path, option: str, name: str) -> subprocess.CompletedProcess[str]:
    # why: A partial clone may try to fetch an object it lacks. The site checks must stay offline.
    return subprocess.run(
        ["git", "cat-file", option, name], cwd=root,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, capture_output=True, text=True, check=False,
    )


def _blob_link_problems(html: str, root: Path) -> list[str]:
    """Name each link whose commit or file Git cannot read, or whose hash is too short."""
    problems = []
    for link in _read_links(html).links:
        href = link.attributes["href"] or ""
        if not href.startswith(BLOB_PREFIX):
            continue
        commit, _, path = urlsplit(href).path.split("/blob/", 1)[1].partition("/")
        path = unquote(path)
        place = f"line {link.line}: {href}"
        if not re.fullmatch(r"[0-9a-fA-F]{40}", commit):
            problems.append(f"{place}: {commit!r} is not a full 40-character commit hash")
            continue
        kind = _cat_file(root, "-t", commit)
        if kind.returncode or kind.stdout.strip() != "commit":
            problems.append(f"{place}: Git cannot read commit {commit}")
            continue
        if not path or _cat_file(root, "-e", f"{commit}:{path}").returncode:
            problems.append(f"{place}: Git cannot read {path!r} at commit {commit}")
    return problems


def test_each_repository_blob_link_names_a_file_at_its_commit() -> None:
    """Every page's links to files on GitHub must name a full commit and a file at it."""
    problems = [f"{page.relative_to(SITE)}: {problem}"
                for page in _site_pages()
                for problem in _blob_link_problems(page.read_text(encoding="utf-8"), PROJECT_ROOT)]
    assert not problems, "\n".join(problems)


def test_each_picture_tag_links_to_the_report_it_names() -> None:
    """The five picture tags link to their named reports at the uploaded commit."""
    reader = _read_links((SITE / "testing/index.html").read_text(encoding="utf-8"))
    tags = [tag for tag in reader.tags if " · report " in tag.text]
    assert len(tags) == 5, f"Picture tags that name reports: {len(tags)}"
    for tag in tags:
        name = tag.text.rsplit(" · report ", 1)[1]
        assert _link_pairs(tag) == [
            (f"{BLOB_PREFIX}{UPLOADED_COMMIT}/evals/reports/{name}.md", name),
        ], f"Picture tag on line {tag.line}: {name}"


def test_every_page_has_the_repository_link_in_its_footer() -> None:
    """Each footer links to DeployDesk's code first and its author's page second."""
    for page in _site_pages():
        reader = _read_links(page.read_text(encoding="utf-8"))
        assert len(reader.footers) == 1, f"{page}: footers: {len(reader.footers)}"
        assert _link_pairs(reader.footers[0]) == FOOTER_LINKS, page


def test_built_pages_hero_links_to_the_repository() -> None:
    """The hero on How DeployDesk is built holds the agreed sentence and link."""
    reader = _read_links((SITE / "built/index.html").read_text(encoding="utf-8"))
    sentence = f"The code of every part on this page is on GitHub, in {BUILT_LINK_TEXT}."
    paragraphs = [paragraph for paragraph in reader.hero_paragraphs if paragraph.text == sentence]
    assert len(paragraphs) == 1, f"The hero needs this paragraph: {sentence}"
    assert _link_pairs(paragraphs[0]) == [(REPOSITORY, BUILT_LINK_TEXT)]


@pytest.mark.parametrize("commit,path,problem", [
    (UPLOADED_COMMIT, "evals/reports/planted-missing.md",
     f"Git cannot read 'evals/reports/planted-missing.md' at commit {UPLOADED_COMMIT}"),
    (UPLOADED_COMMIT[:7], "evals/reports/2026-11-05-reference-run.md",
     f"{UPLOADED_COMMIT[:7]!r} is not a full 40-character commit hash"),
    ("f" * 40, "evals/reports/2026-11-05-reference-run.md", f"Git cannot read commit {'f' * 40}"),
], ids=["missing-file", "short-hash", "unknown-commit"])
def test_blob_link_check_names_a_planted_link_that_leads_nowhere(commit: str, path: str, problem: str) -> None:
    """Report each of three bad links, with its address and the reason it failed."""
    href = f"{BLOB_PREFIX}{commit}/{path}"
    html = f'<figure>\n<p>Report <a href="{href}">The report</a>.</p>\n</figure>'
    assert _blob_link_problems(html, PROJECT_ROOT) == [f"line 2: {href}: {problem}"]
