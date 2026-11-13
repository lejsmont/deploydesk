"""Check the demo site's prototypes as files, without a browser.

The prototypes in `dev/demo-design/prototypes/` are three ways of drawing DeployDesk's loop.
`make demo-prototype-measure` checks them in Chrome. These tests check what the files must
hold, so that `make check` fails when a change breaks it:
- the storyboard copy the browser reads matches `storyboard.toml`;
- every prototype loads the shared player;
- every file from another site is pinned to an exact version and carries an integrity hash,
  so the browser refuses it if its bytes ever change;
- no style chooses its layout by the screen's width, and none writes a colour itself instead
  of using a token.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import tomllib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import pytest

from tests.test_demo_design import _width_media_problems

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "dev/demo-design"
PROTOTYPES = DESIGN / "prototypes"
COLOR_NAMES = set("""
aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue
blueviolet brown burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk
crimson cyan darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki
darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen
darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue
dimgray dimgrey dodgerblue firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite
gold goldenrod gray green greenyellow grey honeydew hotpink indianred indigo ivory khaki
lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan
lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon lightseagreen
lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime limegreen linen
magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen
mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream
mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid
palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum
powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown
seagreen seashell sienna silver skyblue slateblue slategray slategrey snow springgreen
steelblue tan teal thistle tomato transparent turquoise violet wheat white whitesmoke yellow yellowgreen
""".split())


class _Markup(HTMLParser):
    """Collect an HTML page's scripts, linked files, inline styles and import maps."""

    def __init__(self) -> None:
        super().__init__()
        self.resources: list[dict[str, str]] = []
        self.styles: list[str] = []
        self.importmaps: list[dict] = []
        self._map_parts: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Record a script or link that loads a file, an inline style, or an import map's start."""
        fields = {name: value or "" for name, value in attrs}
        if tag == "script" and fields.get("src"):
            self.resources.append(fields | {"url": fields["src"]})
        if tag == "link" and fields.get("rel") in {"stylesheet", "modulepreload"}:
            self.resources.append(fields | {"url": fields.get("href", "")})
        if tag == "script" and fields.get("type") == "importmap":
            self._map_parts = []
        if fields.get("style"):
            self.styles.append(fields["style"])

    def handle_data(self, data: str) -> None:
        """Collect an import map's JSON, because its URLs appear in no attribute."""
        if self._map_parts is not None:
            self._map_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Parse an import map once its closing tag arrives."""
        if tag == "script" and self._map_parts is not None:
            self.importmaps.append(json.loads("".join(self._map_parts)))
            self._map_parts = None


def _valid_integrity(integrity: str) -> bool:
    """Return whether `integrity` is a SHA-256, SHA-384 or SHA-512 hash of the right length."""
    match = re.fullmatch(r"sha(256|384|512)-([A-Za-z0-9+/]+={0,2})", integrity)
    if not match:
        return False
    try:
        return len(base64.b64decode(match[2], validate=True)) == int(match[1]) // 8
    except ValueError:
        return False


def _folders() -> list[Path]:
    return sorted(folder for folder in PROTOTYPES.iterdir() if folder.is_dir())


def _external_problems(file: Path) -> list[str]:
    """Return one message for each rule `file` breaks about files from another site.

    In an HTML page, it checks every script, stylesheet, preload and import-map URL. In a CSS
    or JS file, any import straight from another site is refused, since it can't carry a hash.
    """
    text = file.read_text()
    problems = []
    if file.suffix == ".html":
        markup = _Markup()
        markup.feed(text)
        for fields in markup.resources:
            url = fields["url"]
            if not url.startswith(("http:", "https:", "//")) and fields.get("rel") != "modulepreload":
                continue
            if urlsplit(url).netloc != "cdn.jsdelivr.net" or not url.startswith("https:"):
                problems.append(f"{file}: external resource must use https://cdn.jsdelivr.net: {url}")
            if not re.fullmatch(r"/npm/(?:@[\w.-]+/)?[\w.-]+@\d+\.\d+\.\d+(?:-[\w.]+)?/.+", urlsplit(url).path):
                problems.append(f"{file}: external resource needs an exact version: {url}")
            if not _valid_integrity(fields.get("integrity", "")):
                problems.append(f"{file}: external resource needs an integrity hash: {url}")
            if fields.get("crossorigin") != "anonymous":
                problems.append(f"{file}: external resource needs crossorigin=anonymous: {url}")
        for mapping in markup.importmaps:
            urls = list(mapping.get("imports", {}).values())
            for scoped in mapping.get("scopes", {}).values():
                urls.extend(scoped.values())
            urls.extend(mapping.get("integrity", {}))
            hashes = {urljoin(file.as_uri(), url): digest for url, digest in mapping.get("integrity", {}).items()}
            for url in set(urls):
                if not _valid_integrity(hashes.get(urljoin(file.as_uri(), url), "")):
                    problems.append(f"{file}: import-map URL needs an integrity hash: {url}")
                if url.startswith(("http:", "https:", "//")):
                    if urlsplit(url).netloc != "cdn.jsdelivr.net" or not url.startswith("https:"):
                        problems.append(f"{file}: import-map URL must use https://cdn.jsdelivr.net: {url}")
                    if not re.fullmatch(r"/npm/(?:@[\w.-]+/)?[\w.-]+@\d+\.\d+\.\d+(?:-[\w.]+)?/.+", urlsplit(url).path):
                        problems.append(f"{file}: import-map URL needs an exact version: {url}")
    elif re.search(r'''(?:@import|\bfrom|\bimport\s*\()\s*(?:url\()?\s*["'](?:https?:)?//''', text):
        problems.append(f"{file}: external imports need an HTML resource with integrity and crossorigin")
    return problems


def _color_problems(file: Path) -> list[str]:
    """Return one message for each colour written out, such as #fff, rgb() or white, in `file`."""
    text = re.sub(r"/\*.*?\*/", "", file.read_text(), flags=re.DOTALL)
    if file.suffix == ".html":
        markup = _Markup()
        markup.feed(text)
        text = "\n".join(markup.styles + re.findall(r"<style[^>]*>(.*?)</style>", text, re.DOTALL))
    values = re.findall(r"[\w-]+\s*:\s*([^;{}]+)", text)
    problems = []
    for value in values:
        # why: A token name can contain a colour word; only its literal fallback would be a colour.
        value = re.sub(r"var\(\s*--[\w-]+\s*\)", "", value)
        literals = re.findall(r"#[\da-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\s*\(", value)
        literals += [word for word in re.findall(r"\b[a-z]+\b", value.lower()) if word in COLOR_NAMES]
        problems += [f"{file}: CSS colour literal {literal!r}; use a token" for literal in literals]
    return problems


def test_storyboard_json_matches_toml() -> None:
    """The browser's storyboard copy matches the step and arrow fields it takes from storyboard.toml."""
    board = tomllib.loads((DESIGN / "storyboard.toml").read_text())
    fields = {"step": ("id", "name", "kind", "does"), "arrow": ("id", "from", "to", "label")}
    expected = {kind: [{name: item[name] for name in names} for item in board[kind]]
                for kind, names in fields.items()}
    assert json.loads((PROTOTYPES / "storyboard.json").read_text()) == expected, (
        "Storyboard differs: update prototypes/storyboard.json from storyboard.toml."
    )


def test_every_prototype_loads_shared_player() -> None:
    """Each of the 3 prototypes has an index.html that loads the shared player, so all play one run."""
    folders = _folders()
    assert {folder.name for folder in folders} == {"flat", "isometric", "webgl"}
    for folder in folders:
        page = folder / "index.html"
        assert page.is_file(), f"{folder}: add index.html"
        markup = _Markup()
        markup.feed(page.read_text())
        assert any(resource.get("src") == "../player.js" and resource.get("type") == "module"
                   for resource in markup.resources), f"{page}: load ../player.js as an ES module"


def test_external_resources_have_version_integrity_and_crossorigin() -> None:
    """Every file from another site comes from jsDelivr at an exact version, with a hash."""
    files = [file for file in PROTOTYPES.rglob("*") if file.suffix in {".html", ".css", ".js", ".mjs"}]
    problems = [problem for file in files for problem in _external_problems(file)]
    assert not problems, "External resources:\n" + "\n".join(problems)


def test_prototypes_have_no_width_media_query() -> None:
    """No prototype style, token or shared layout pattern chooses its layout by the screen's width."""
    files = [file for file in PROTOTYPES.rglob("*") if file.suffix in {".html", ".css"}]
    files += [DESIGN / "tokens.css", DESIGN / "wireframes/wireframes.css"]
    problems = [problem for file in files for problem in _width_media_problems(str(file), file.read_text())]
    assert not problems, "Width media queries:\n" + "\n".join(problems)


def test_prototype_css_uses_colour_tokens() -> None:
    """Every prototype style, inline ones too, takes its colours from the tokens."""
    files = [file for file in PROTOTYPES.rglob("*") if file.suffix in {".html", ".css"}]
    problems = [problem for file in files for problem in _color_problems(file)]
    assert not problems, "Prototype colours:\n" + "\n".join(problems)


@pytest.mark.parametrize("attributes,reason", [
    ('src="https://other.example/lib@1.2.3/main.js"', "must use https://cdn.jsdelivr.net"),
    ('src="https://cdn.jsdelivr.net/npm/lib@latest/main.js"', "needs an exact version"),
    ('src="https://cdn.jsdelivr.net/npm/lib@1.2.3/main.js"', "needs an integrity hash"),
    ('src="https://cdn.jsdelivr.net/npm/lib@1.2.3/main.js" integrity="sha256-' + "A" * 43 + '="',
     "needs crossorigin=anonymous"),
])
def test_external_resource_check_names_missing_requirement(tmp_path, attributes, reason) -> None:
    """When a file from another site breaks a rule, the message names that rule."""
    page = tmp_path / "index.html"
    page.write_text(f"<script {attributes}></script>")
    assert any(reason in problem for problem in _external_problems(page)), (
        f"External check missed requirement: {reason}"
    )


def test_external_resource_check_accepts_pinned_resource(tmp_path) -> None:
    """A file at an exact jsDelivr version, with a hash and crossorigin=anonymous, passes."""
    digest = base64.b64encode(hashlib.sha256(b"synthetic library bytes").digest()).decode()
    page = tmp_path / "index.html"
    page.write_text('<script src="https://cdn.jsdelivr.net/npm/lib@1.2.3/main.js" '
                    f'integrity="sha256-{digest}" crossorigin="anonymous"></script>')
    assert not _external_problems(page), "A complete external resource was refused"


@pytest.mark.parametrize("color", ["#abcdef", "rgb(1, 2, 3)", "white"])
def test_colour_check_finds_literals(tmp_path, color) -> None:
    """A colour written as hex, as a function or as a name is reported."""
    style = tmp_path / "drawing.css"
    style.write_text(f".paper {{ background: {color}; }}")
    assert _color_problems(style), f"Colour literal was missed: {color}"


@pytest.mark.parametrize("scope", [False, True])
def test_import_map_checks_every_mapped_url(tmp_path, scope) -> None:
    """Every URL in an import map needs its own hash, including URLs that apply to one path only."""
    first = "https://cdn.jsdelivr.net/npm/lib@1.2.3/first.js"
    second = "https://cdn.jsdelivr.net/npm/lib@1.2.3/second.js"
    digest = "sha256-" + base64.b64encode(hashlib.sha256(b"synthetic bytes").digest()).decode()
    mapping = {"imports": {"first": first}, "integrity": {first: digest}}
    if scope:
        mapping["scopes"] = {"./": {"second": second}}
    else:
        mapping["imports"]["second"] = second
    page = tmp_path / "index.html"
    page.write_text(f'<script type="importmap">{json.dumps(mapping)}</script>')
    assert any(f"import-map URL needs an integrity hash: {second}" in problem
               for problem in _external_problems(page)), "The second import-map URL needs its own hash"
    mapping["integrity"][second] = digest
    page.write_text(f'<script type="importmap">{json.dumps(mapping)}</script>')
    assert not _external_problems(page), "Both hashed import-map URLs should pass"


@pytest.mark.parametrize("missing,reason", [
    ("version", "needs an exact version"),
    ("integrity", "needs an integrity hash"),
    ("crossorigin", "needs crossorigin=anonymous"),
])
def test_modulepreload_requires_complete_resource(tmp_path, missing, reason) -> None:
    """A preloaded module needs the same exact version, hash and crossorigin as a script."""
    version = "latest" if missing == "version" else "1.2.3"
    fields = {"rel": "modulepreload", "href": f"https://cdn.jsdelivr.net/npm/lib@{version}/main.js",
              "integrity": "sha256-" + base64.b64encode(hashlib.sha256(b"synthetic bytes").digest()).decode(),
              "crossorigin": "anonymous"}
    if missing != "version":
        fields.pop(missing)
    page = tmp_path / "index.html"
    page.write_text("<link " + " ".join(f'{name}="{value}"' for name, value in fields.items()) + ">")
    assert any(reason in problem for problem in _external_problems(page)), (
        f"Module preload check missed requirement: {reason}"
    )


@pytest.mark.parametrize("integrity", ["sha256-?", "sha256-A", "sha256-AAAA"])
def test_external_resource_rejects_unreadable_or_short_hash(tmp_path, integrity) -> None:
    """A hash that isn't valid base64, or is shorter than its algorithm's, is refused."""
    page = tmp_path / "index.html"
    page.write_text('<link rel="modulepreload" href="https://cdn.jsdelivr.net/npm/lib@1.2.3/main.js" '
                    f'integrity="{integrity}" crossorigin="anonymous">')
    assert any("needs an integrity hash" in problem for problem in _external_problems(page)), (
        "An unreadable or short integrity hash must be refused"
    )


def test_modulepreload_checks_relative_url(tmp_path) -> None:
    """A preload by a relative path meets the same rules as one from another site."""
    page = tmp_path / "index.html"
    page.write_text('<link rel="modulepreload" href="./library.js">')
    problems = _external_problems(page)
    for reason in ["needs an exact version", "needs an integrity hash", "needs crossorigin=anonymous"]:
        assert any(reason in problem for problem in problems), f"Relative preload missed requirement: {reason}"
