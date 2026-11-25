"""Check the site's redirects and static-file headers without printing private details.

The command loads the site's origin and Access service token from .env. It matches the origin
to the Custom Domain in the Wrangler config before making requests. Curl reports redirects
without following them, so the service token goes only to the site's files.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit

from upload import CONFIG, DOMAIN_NAME, ROOT, custom_domain

from deploydesk.config import load_local_env

# why: the check knows the type each of these extensions must come back with. A file of any
# other type stops the check until its type is added here.
CONTENT_TYPES = {
    ".html": "text/html", ".css": "text/css", ".js": "text/javascript",
    ".mjs": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml",
    ".woff2": "font/woff2", "": "text/plain",
}
REQUIRED_HEADERS = (
    "Cache-Control", "X-Robots-Tag", "Content-Security-Policy", "X-Content-Type-Options",
)
_KNOWN_HEADERS = {name.lower() for name in (*REQUIRED_HEADERS, "Content-Type")}
Rule = tuple[str, list[tuple[str, str | None]]]


def read_rules(file: Path) -> list[Rule]:
    """Read exact paths, single-star path patterns, header pairs and header removals.

    Rules keep file order. Raises ValueError for any other syntax, or OSError on read failure.
    It supports the forms used by the site's _headers file.
    """
    rules: list[Rule] = []
    for line in file.read_text(encoding="utf-8").splitlines():
        value = line.strip()
        if not value or value.startswith("#"):
            continue
        if not line[0].isspace():
            if not re.fullmatch(r"/[A-Za-z0-9_./*\-]*", value) or value.count("*") > 1:
                raise ValueError("Unsupported _headers path; use an exact path or one * per path.")
            rules.append((value, []))
            continue
        if not rules:
            raise ValueError("_headers has a header without a path; add its path first.")
        if value.startswith("! "):
            name, content = value[2:], None
        else:
            name, separator, content = value.partition(": ")
            if not separator or not content or ":" in content:
                raise ValueError("Unsupported _headers value; use a plain header value.")
        if name.lower() not in _KNOWN_HEADERS:
            raise ValueError("Unsupported _headers header. Use one of: " + ", ".join(sorted(_KNOWN_HEADERS)))
        rules[-1][1].append((name.lower(), content))
    if not rules or any(not operations for _, operations in rules):
        raise ValueError("_headers has an empty rule; add its headers.")
    return rules


def expected_headers(rules: list[Rule], path: str) -> dict[str, str]:
    """Return headers for a path using Cloudflare's ordered joining and removal rules.

    A star matches any characters, including slashes and an empty string. Repeated header
    values join with comma-space. A removal deletes only the values set before it.
    """
    headers: dict[str, str] = {}
    for pattern, operations in rules:
        expression = re.escape(pattern).replace(r"\*", ".*")
        if re.fullmatch(expression, path) is None:
            continue
        for name, value in operations:
            if value is None:
                headers.pop(name, None)
            else:
                headers[name] = f"{headers[name]}, {value}" if name in headers else value
    return headers


def parse_response(raw: str) -> tuple[int, dict[str, str]]:
    """Return the final HTTP header block, ignoring proxy and informational header blocks.

    Raises ValueError if curl returned no complete HTTP status line. Repeated header values
    are joined so duplicate Cache-Control or X-Robots-Tag headers cannot silently pass.
    """
    status = 0
    headers: dict[str, str] = {}
    for line in raw.splitlines():
        if line.startswith("HTTP/"):
            match = re.fullmatch(r"HTTP/\S+ (\d{3})(?: .*)?", line)
            if match is None:
                raise ValueError("Invalid HTTP status.")
            status, headers = int(match[1]), {}
        elif ":" in line and status:
            name, value = line.split(":", 1)
            name, value = name.lower(), value.strip()
            headers[name] = f"{headers[name]}, {value}" if name in headers else value
    if not status:
        raise ValueError("Missing HTTP status.")
    return status, headers


def request(url: str, token: str = "", *, get: bool = False) -> tuple[int, dict[str, str]]:
    """Read HEAD headers, or GET headers with the body discarded, without following redirects.

    `token` holds header lines passed only on stdin. Raises ValueError on curl failure,
    timeout, missing curl, or malformed headers. Process errors never reach printed output.
    """
    # why: -q ignores local curl settings that could add cookies, logs or redirect following.
    args = [
        "curl", "-q", "--silent", "--show-error", "--max-time", "30",
        "--connect-timeout", "10", "--proto", "=http,https",
        "-H", "Accept-Encoding: zstd, br, gzip",
    ]
    args += ["--dump-header", "-", "--output", os.devnull] if get else ["-I"]
    if token:
        args += ["-H", "@-"]
    args += ["--url", url]
    try:
        result = subprocess.run(
            args, input=token, capture_output=True, text=True, check=False, timeout=35,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("Request failed. Check curl and the site's Access settings.") from exc
    if result.returncode:
        raise ValueError("Request failed. Check the connection and the site's Access settings.")
    return parse_response(result.stdout)


def site_settings() -> tuple[str, str]:
    """Return the site's hostname and service-token headers from the environment.

    Raises ValueError if settings are missing, the HTTPS origin differs from the Wrangler config,
    or a token value contains a line break.
    """
    names = ("DEMO_SITE_URL", "CF_ACCESS_CLIENT_ID", "CF_ACCESS_CLIENT_SECRET")
    for name in names:
        if not os.environ.get(name, "").strip():
            raise ValueError(f"{name} is missing; set it in .env and run make demo-hosting-check again.")
    origin = os.environ["DEMO_SITE_URL"].strip()
    site_host = origin.removeprefix("https://")
    if not origin.startswith("https://") or not DOMAIN_NAME.fullmatch(site_host):
        raise ValueError("Set DEMO_SITE_URL in .env to https:// followed by the site hostname.")
    try:
        domain = custom_domain(json.loads(CONFIG.read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        raise ValueError("Check the Custom Domain in dev/demo-design/hosting/wrangler.json.") from exc
    site_host = site_host.lower()
    # why: A mistyped site address must never receive the Access service token.
    if site_host != domain.lower():
        raise ValueError("Set DEMO_SITE_URL in .env to the HTTPS origin for the Custom Domain in wrangler.json.")
    values = [os.environ[name].strip() for name in names[1:]]
    if any("\n" in value or "\r" in value for value in values):
        raise ValueError("The Access service token contains a line break; copy it again into .env.")
    return site_host, f"CF-Access-Client-Id: {values[0]}\nCF-Access-Client-Secret: {values[1]}\n"


def _login_redirect(status: int, headers: dict[str, str]) -> bool:
    location = urlsplit(headers.get("location", ""))
    hostname = location.hostname
    return (
        status in {301, 302, 303, 307, 308} and location.scheme == "https"
        and hostname is not None and hostname.endswith(".cloudflareaccess.com")
        and location.path.startswith("/cdn-cgi/access/login/")
        and location.username is None and location.password is None
    )


def asset_path(relative: Path) -> str:
    """Return the request path Cloudflare serves for a file relative to the site folder."""
    # why: Workers' default HTML handling redirects /index.html to /; check the served page there.
    path = relative.as_posix()
    if relative.name == "index.html":
        path = path.removesuffix("index.html")
    elif relative.suffix == ".html":
        path = path.removesuffix(".html")
    return "/" + path


def _print_result(label: str, passed: bool) -> None:
    print(f"{label}: {'passed' if passed else 'FAILED'}.")


def main() -> int:
    """Check the site's redirects, then its files. Return 1 if any check fails.

    Setup errors print one repair instruction and return 1 before requesting anything.
    The output uses placeholders for hostnames. Each file except _headers must have
    a known type and all required headers.
    """
    try:
        load_local_env()
        folder = ROOT / "site"
        files = sorted(path for path in folder.rglob("*") if path.is_file() and path != folder / "_headers")
        if not files:
            raise ValueError("site/ holds no files to check. Restore the site's files.")
        site_host, token = site_settings()
        rules = read_rules(folder / "_headers")
        for file in files:
            path = asset_path(file.relative_to(folder))
            expected = expected_headers(rules, path)
            for label in REQUIRED_HEADERS:
                if label.lower() not in expected:
                    raise ValueError(f"site/_headers leaves {path} without {label}. Add a matching rule.")
            if file.suffix not in CONTENT_TYPES:
                raise ValueError(f"File type for {path} is missing from the hosting check. Add its type.")
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except OSError:
        print("The site's files can't be read. Check site/ and its _headers file.", file=sys.stderr)
        return 1
    failed = 0
    site_origin = f"https://{site_host}"
    print("Check: http://<site>/.")
    try:
        status, headers = request(f"http://{site_host}/")
        passed = status in {301, 302, 303, 307, 308} and headers.get("location") == site_origin + "/"
        _print_result("Redirect to https://<site>/", passed)
    except ValueError:
        passed = False
        _print_result("HTTP request", False)
    failed += not passed
    print("\nCheck: https://<site>/ without service token.")
    try:
        status, headers = request(site_origin + "/")
        passed = _login_redirect(status, headers)
        _print_result("Redirect to <access login>", passed)
    except ValueError:
        passed = False
        _print_result("Login request", False)
    failed += not passed
    # why: The www redirect keeps the path it was asked for, so use the file's own path, not the
    # shorter path the Worker serves it at.
    file_path = quote(files[0].relative_to(folder).as_posix(), safe="/")
    for path in ("/", f"/{file_path}"):
        print(f"\nCheck: https://www.<site>{path}.")
        try:
            status, headers = request(f"https://www.{site_host}{path}")
            passed = status in {301, 308} and headers.get("location") == site_origin + path
            _print_result(f"Redirect to https://<site>{path}", passed)
        except ValueError:
            passed = False
            _print_result("www redirect request", False)
        failed += not passed
    for file in files:
        path = asset_path(file.relative_to(folder))
        print(f"\nCheck: <site>{quote(path, safe='/')}.")
        file_url = site_origin + quote(path, safe="/")
        try:
            status, headers = request(file_url, token)
            if status == 200 and not headers.get("content-encoding"):
                # why: HEAD can omit compression metadata; GET shows how the file body is sent.
                status, headers = request(file_url, token, get=True)
            expected = expected_headers(rules, path)
            checks = {
                "Status 200": status == 200,
                **{label: headers.get(label.lower()) == expected[label.lower()] for label in REQUIRED_HEADERS},
                "Content-Type": headers.get("content-type", "").split(";", 1)[0].strip()
                == expected.get("content-type", CONTENT_TYPES[file.suffix]),
            }
            for label, passed in checks.items():
                _print_result(label, passed)
            encoding = headers.get("content-encoding", "absent")
            # why: Unexpected header values can contain private details; never echo them.
            shown = encoding if encoding in {"zstd", "br", "gzip", "identity", "absent"} else "other"
            print(f"Content-Encoding: {shown}.")
            failed += not all(checks.values())
        except ValueError:
            _print_result("File request", False)
            failed += 1
    print(f"\nChecks failed: {failed}.")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
