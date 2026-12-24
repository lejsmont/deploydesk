"""Check the site's redirects and static-file headers without printing private details.

By default it checks a site behind Cloudflare Access: a request without a login must be redirected to
the login page, and the Access service token goes only to the site's files. OPEN=1 checks a site without the
login: every file must load without a token, and the Worker's workers.dev address must return 404.
With OPEN=1, it then checks live mode's routes: through the site, and straight at the gateway's
Cloud Run address.

Either way, the site's address must match the Custom Domain in the Wrangler config before any
request, and curl reports redirects without following them.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit

from live_hosting_check import check_live, gateway_origin
from upload import CONFIG, DOMAIN_NAME, ROOT, custom_domain

from deploydesk.config import load_local_env

# why: the check knows the type each of these extensions must come back with. A file of any
# other type stops the check until its type is added here.
CONTENT_TYPES = {
    ".html": "text/html", ".css": "text/css", ".js": "text/javascript",
    ".mjs": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml",
    ".png": "image/png", ".woff2": "font/woff2", "": "text/plain",
}
# why: Re-measure how often lost connections recover and how long a full check takes before changing this.
MAX_TRIES = 3
TOKEN_NAMES = ("CF_ACCESS_CLIENT_ID", "CF_ACCESS_CLIENT_SECRET")
# why: -q ignores local curl settings that could add cookies, logs or redirect following.
CURL_ARGS = [
    "curl", "-q", "--silent", "--show-error", "--max-time", "30",
    "--connect-timeout", "10", "--proto", "=http,https",
]
CHECKED_HEADERS = (
    "Cache-Control", "X-Robots-Tag", "Content-Security-Policy", "X-Content-Type-Options",
)
REQUIRED_HEADERS = tuple(name for name in CHECKED_HEADERS if name != "X-Robots-Tag")
_KNOWN_HEADERS = {name.lower() for name in (*CHECKED_HEADERS, "Content-Type")}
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


def _curl_environment() -> dict[str, str]:
    # why: curl would inherit the token from this process. Only its stdin may carry the token.
    return {key: os.environ[key] for key in os.environ if key not in TOKEN_NAMES}


class _Requests:
    """Count extra curl calls across all checks in one run."""

    def __init__(self) -> None:
        self.sent_again = 0

    def request(self, url: str, token: str = "", *, get: bool = False) -> tuple[int, dict[str, str]]:
        """Read HEAD headers, or GET headers with the body discarded, without following redirects.

        `token` holds header lines passed only on stdin. Raises ValueError on curl failure,
        timeout, missing curl, or malformed headers. Process errors never reach printed output.
        """
        args = [*CURL_ARGS, "-H", "Accept-Encoding: zstd, br, gzip"]
        args += ["--dump-header", "-", "--output", os.devnull] if get else ["-I"]
        if token:
            args += ["-H", "@-"]
        args += ["--url", url]
        environment = _curl_environment()
        for attempt in range(MAX_TRIES):
            if attempt:
                self.sent_again += 1
            try:
                result = subprocess.run(
                    args, input=token, env=environment, capture_output=True, text=True, check=False, timeout=35,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                # why: A timeout can follow a reply. Even partial headers rule out another try.
                if isinstance(exc, subprocess.TimeoutExpired) and exc.stdout:
                    break
                continue
            if not result.returncode:
                return parse_response(result.stdout)
            if result.stdout:
                break
        raise ValueError("Request failed. Check the connection and the site's Access settings.")


def _workers_origin(worker: object) -> str:
    origin = os.environ.get("DEMO_WORKERS_DEV_URL", "")
    host = origin.removeprefix("https://")
    parts = host.split(".")
    # why: another Worker's address could return 404 too, and the check would pass.
    if (
        not origin.startswith("https://") or not DOMAIN_NAME.fullmatch(host)
        or parts[0] != worker or parts[2:] != ["workers", "dev"]
    ):
        raise ValueError(
            "Set DEMO_WORKERS_DEV_URL in .env to https://<worker>.<account>.workers.dev as shown in test option 14."
        )
    return origin


def site_settings(open_site: bool) -> tuple[str, str, str]:
    """Return the site's hostname, the service-token headers and the workers.dev address.

    With `open_site`, the token is empty. Without it, the workers.dev address is empty.
    Raises ValueError if a setting is missing, the HTTPS origin differs from the Wrangler config,
    the workers.dev address has the wrong form, or a token value contains a line break.
    """
    names = ("DEMO_SITE_URL",) if open_site else ("DEMO_SITE_URL", *TOKEN_NAMES)
    for name in names:
        if not os.environ.get(name, "").strip():
            option = " OPEN=1" if open_site else ""
            raise ValueError(f"{name} is missing; set it in .env and run make demo-hosting-check{option} again.")
    origin = os.environ["DEMO_SITE_URL"].strip()
    site_host = origin.removeprefix("https://")
    if not origin.startswith("https://") or not DOMAIN_NAME.fullmatch(site_host):
        raise ValueError("Set DEMO_SITE_URL in .env to https:// followed by the site hostname.")
    try:
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
        domain = custom_domain(config)
    except (OSError, ValueError) as exc:
        raise ValueError("Check the Custom Domain in dev/demo-design/hosting/wrangler.json.") from exc
    site_host = site_host.lower()
    # why: A mistyped site address must never receive the Access service token.
    if site_host != domain.lower():
        raise ValueError("Set DEMO_SITE_URL in .env to the HTTPS origin for the Custom Domain in wrangler.json.")
    if open_site:
        return site_host, "", _workers_origin(config.get("name"))
    values = [os.environ[name].strip() for name in TOKEN_NAMES]
    if any("\n" in value or "\r" in value for value in values):
        raise ValueError("The Access service token contains a line break; copy it again into .env.")
    return site_host, f"CF-Access-Client-Id: {values[0]}\nCF-Access-Client-Secret: {values[1]}\n", ""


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
    """Check the site's redirects, files and, with OPEN=1, live routes. Return 1 on failure.

    OPEN=1 checks a site without the login; unset or empty, a site behind it.
    Setup errors print one repair instruction and return 1 before requesting anything.
    The output uses placeholders for hostnames. Each file except _headers must have
    a known type. Its headers must match _headers, including the absence of X-Robots-Tag
    when no rule sets it.
    """
    try:
        mode = os.environ.get("OPEN", "")
        if mode not in {"", "1"}:
            raise ValueError("Use OPEN=1 for the open site or omit OPEN for the login check.")
        open_site = mode == "1"
        if open_site:
            load_local_env(only={"DEMO_SITE_URL", "DEMO_WORKERS_DEV_URL", "DEMO_GATEWAY_URL"})
        else:
            load_local_env()
        folder = ROOT / "site"
        files = sorted(path for path in folder.rglob("*") if path.is_file() and path != folder / "_headers")
        if not files:
            raise ValueError("site/ holds no files to check. Restore the site's files.")
        site_host, token, workers = site_settings(open_site)
        gateway = gateway_origin() if open_site else ""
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
    requests = _Requests()
    request = requests.request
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
    if open_site:
        print("\nCheck: <workers.dev>/.")
        try:
            status, _ = request(workers + "/", get=True)
            passed = status == 404
            _print_result("Status 404", passed)
        except ValueError:
            passed = False
            _print_result("workers.dev request", False)
    else:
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
                # why: Without this comparison, nobody would notice noindex left over from an older upload.
                **{label: headers.get(label.lower()) == expected.get(label.lower()) for label in CHECKED_HEADERS},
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
    if open_site:
        failed += check_live(site_origin, gateway, curl_args=CURL_ARGS, environment=_curl_environment())
    print(f"\nRequests sent again: {requests.sent_again}.")
    print(f"Checks failed: {failed}.")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
