"""Check the demo site's prototypes as files, without a browser.

The prototypes in `dev/demo-design/prototypes/` are three ways of drawing DeployDesk's loop.
The person chose `flat/`, and each `flat-<name>/` folder is a variation of it: the same loop
with another look. `make demo-prototype-measure` checks them all in Chrome. These tests check
what the files must hold, so that `make check` fails when a change breaks it:
- the storyboard copy the browser reads matches `storyboard.toml`;
- every prototype and variation loads the shared player;
- every variation has its own token file, and each font it names is a woff2 file in
  `dev/demo-design/fonts/` whose name marks the Latin subset, with a LICENSE file beside it;
- every file from another site is pinned to an exact version and carries an integrity hash,
  so the browser refuses it if its bytes ever change;
- no style chooses its layout by the screen's width, and none writes a colour itself instead
  of using a token. A variation's token file is where its colours are written.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import tomllib
from pathlib import Path

import pytest

from tests.demo_design_helpers import _width_media_problems
from tests.demo_prototype_helpers import _color_problems, _external_problems, _Markup

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "dev/demo-design"
PROTOTYPES = DESIGN / "prototypes"
FONTS = DESIGN / "fonts"
# The three ways of drawing the loop that the person compared.
WAYS = {"flat", "isometric", "webgl"}
# A variation of the chosen way: flat-<name>, such as flat-transit.
VARIATION = re.compile(r"flat-[a-z]+")


def _folders() -> list[Path]:
    return sorted(folder for folder in PROTOTYPES.iterdir() if folder.is_dir())


def _variations() -> list[Path]:
    """Return the folders of flat's variations, which may be none."""
    return [folder for folder in _folders() if VARIATION.fullmatch(folder.name)]


def _font_problems(tokens: Path) -> list[str]:
    """Return one message for each font rule that the token file `tokens` breaks.

    Every `url()` in the file must name an existing woff2 file inside `dev/demo-design/fonts/`,
    with "-latin-" in its name, and a LICENSE file must sit in the same folder. The check reads
    names and files only, not what a font or a licence holds.
    """
    problems = []
    for url in re.findall(r"url\(\s*[\"']?([^\"')]+)", tokens.read_text()):
        font = (tokens.parent / url).resolve()
        if "://" in url or url.startswith("//") or not font.is_relative_to(FONTS):
            problems.append(f"{tokens}: font must be a file under dev/demo-design/fonts/: {url}")
        elif not font.is_file():
            problems.append(f"{tokens}: font file is missing: {url}")
        elif font.suffix != ".woff2" or "-latin-" not in font.name:
            problems.append(f"{tokens}: font must be a woff2 file with the Latin subset: {url}")
        elif not (font.parent / "LICENSE").is_file():
            problems.append(f"{tokens}: font has no LICENSE file beside it: {url}")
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


def test_drawing_paths_match_storyboard_arrows():
    """Every arrow in the storyboard has a path in the prototypes."""
    board = json.loads((PROTOTYPES / "storyboard.json").read_text())
    drawing = (PROTOTYPES / "drawing.js").read_text()
    paths = drawing.split("const paths = {", 1)[1].split("};", 1)[0]
    assert {arrow["id"] for arrow in board["arrow"]} == set(re.findall(r'"([^"\n]+)":', paths))


def test_every_prototype_loads_shared_player() -> None:
    """Each prototype and variation has an index.html that loads the shared player, so all play one run."""
    folders = _folders()
    names = {folder.name for folder in folders}
    assert names >= WAYS, f"Prototype folders missing: {sorted(WAYS - names)}"
    unknown = sorted(name for name in names - WAYS if not VARIATION.fullmatch(name))
    assert not unknown, f"Prototype folders that are neither a way nor flat-<name>: {unknown}"
    for folder in folders:
        page = folder / "index.html"
        assert page.is_file(), f"{folder}: add index.html"
        markup = _Markup()
        markup.feed(page.read_text())
        assert any(resource.get("src") == "../player.js" and resource.get("type") == "module"
                   for resource in markup.resources), f"{page}: load ../player.js as an ES module"


def test_every_variation_has_its_own_tokens_and_fonts() -> None:
    """Each variation's page loads its own token file, whose fonts pass the font check."""
    for folder in _variations():
        tokens = folder / "tokens.css"
        assert tokens.is_file(), f"{folder}: add tokens.css"
        markup = _Markup()
        markup.feed((folder / "index.html").read_text())
        assert any(resource.get("href") == "tokens.css" for resource in markup.resources), (
            f"{folder / 'index.html'}: load tokens.css as a stylesheet"
        )
        problems = _font_problems(tokens)
        assert not problems, "Variation fonts:\n" + "\n".join(problems)


def _planted_look(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, url: str) -> Path:
    """Return a token file in a temporary look folder that names one font, beside a fonts folder
    holding one woff2 file with no licence."""
    monkeypatch.setattr("tests.test_demo_prototypes.FONTS", tmp_path / "fonts")
    font = tmp_path / "fonts/planted/planted-latin-400-normal.woff2"
    font.parent.mkdir(parents=True)
    font.write_bytes(b"synthetic font bytes")
    (font.parent / "notes.txt").write_text("synthetic notes")
    tokens = tmp_path / "look/tokens.css"
    tokens.parent.mkdir()
    tokens.write_text(f'@font-face {{ font-family: "Planted"; src: url("{url}") format("woff2"); }}')
    return tokens


@pytest.mark.parametrize("url,reason", [
    ("https://fonts.example/planted-latin-400-normal.woff2", "must be a file under dev/demo-design/fonts/"),
    ("../planted-latin-400-normal.woff2", "must be a file under dev/demo-design/fonts/"),
    ("../fonts/planted/missing-latin-400-normal.woff2", "font file is missing"),
    ("../fonts/planted/notes.txt", "must be a woff2 file with the Latin subset"),
    ("../fonts/planted/planted-latin-400-normal.woff2", "no LICENSE file beside it"),
])
def test_font_check_names_each_planted_problem(tmp_path, monkeypatch, url, reason) -> None:
    """A font from another site, outside the fonts folder, missing, of the wrong kind or with no
    licence is named."""
    tokens = _planted_look(tmp_path, monkeypatch, url)
    assert any(reason in problem for problem in _font_problems(tokens)), f"Font check missed: {reason}"


def test_font_check_accepts_a_licensed_latin_woff2(tmp_path, monkeypatch) -> None:
    """Once a LICENSE file sits beside the font, the same token file passes."""
    tokens = _planted_look(tmp_path, monkeypatch, "../fonts/planted/planted-latin-400-normal.woff2")
    (tmp_path / "fonts/planted/LICENSE").write_text("synthetic licence")
    assert not _font_problems(tokens), "A licensed Latin woff2 file was refused"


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
    """Every prototype style, inline ones too, takes its colours from the tokens.

    A variation's tokens.css is left out: it is the token file, where that look's colours are
    written. tests/test_demo_design.py checks those colours.
    """
    token_files = {folder / "tokens.css" for folder in _variations()}
    files = [file for file in PROTOTYPES.rglob("*") if file.suffix in {".html", ".css"} and file not in token_files]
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
