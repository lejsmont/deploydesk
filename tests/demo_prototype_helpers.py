"""Check that a prototype pins and hashes every outside file, and takes each colour from a token."""

from __future__ import annotations

import base64
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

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
