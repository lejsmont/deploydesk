"""Check recorded HTTP replies and isolated planted failures; never run curl or read .env."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "dev/demo-design/hosting-check"
SPEC = importlib.util.spec_from_file_location("demo_hosting_check", ROOT / "dev/demo-design/tools/hosting_check.py")
assert SPEC is not None and SPEC.loader is not None
hosting = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hosting)

URL = "https://deploydesk-demo.private-subdomain.workers.dev"
LOGIN = "https://private-team.cloudflareaccess.com/cdn-cgi/access/login/private?token=private-cookie"
HEADERS = """/*
  X-Robots-Tag: noindex
  Cache-Control: public, max-age=0, must-revalidate

/*.woff2
  ! Cache-Control
  Cache-Control: public, max-age=31536000
"""
GOOD = (
    "HTTP/2 200\r\n"
    "cache-control: public, max-age=0, must-revalidate\r\n"
    "x-robots-tag: noindex\r\n"
    "content-type: text/html; charset=utf-8\r\n"
    "content-encoding: zstd\r\n"
    "set-cookie: private-cookie\r\n\r\n"
)


@pytest.fixture
def setup_check(tmp_path, monkeypatch):
    """Return a one-page folder and a process stand-in with good recorded replies."""
    folder = tmp_path / "check"
    folder.mkdir()
    (folder / "index.html").write_text("A page.")
    (folder / "_headers").write_text(HEADERS)
    monkeypatch.setattr(hosting, "load_local_env", Mock())
    monkeypatch.setenv("DIR", str(folder))
    monkeypatch.setenv("DEMO_PREVIEW_URL", URL)
    monkeypatch.setenv("CF_ACCESS_CLIENT_ID", "private-client-id")
    monkeypatch.setenv("CF_ACCESS_CLIENT_SECRET", "private-secret")
    replies = [
        f"HTTP/2 301\r\nlocation: {URL}/\r\n\r\n",
        f"HTTP/2 302\r\nlocation: {LOGIN}\r\n\r\n",
        GOOD,
    ]
    process = Mock(side_effect=lambda *args, **kwargs: subprocess.CompletedProcess([], 0, replies.pop(0), ""))
    monkeypatch.setattr(hosting.subprocess, "run", process)
    return folder, process, replies


@pytest.mark.parametrize("plant, old, new", [
    ("cache", "public, max-age=0, must-revalidate", "public, max-age=99"),
    ("robots", "x-robots-tag: noindex\r\n", ""),
    ("type", "text/html", "application/octet-stream"),
    ("status", "HTTP/2 200", "HTTP/2 404"),
    ("http", "HTTP/2 301", "HTTP/2 200"),
    ("login", "HTTP/2 302", "HTTP/2 200"),
])
def test_hosting_each_plant_fails_then_restoration_passes(setup_check, capsys, plant, old, new):
    """Each wrong reply alone fails the whole command; restoring it passes the same command."""
    _, process, replies = setup_check
    original = list(replies)
    index = 0 if plant == "http" else 1 if plant == "login" else 2
    replies[index] = replies[index].replace(old, new)
    assert hosting.main() == 1, f"Plant {plant} wasn't detected"
    assert process.call_count == 3
    planted = capsys.readouterr().out
    assert "FAILED" in planted and "Checks failed: 1." in planted
    replies[:] = original
    process.reset_mock()
    assert hosting.main() == 0, f"Restored {plant} didn't pass"
    restored = capsys.readouterr().out
    assert "FAILED" not in restored and "Checks failed: 0." in restored


def test_hosting_good_replies_keep_credentials_off_arguments_and_output(setup_check, capsys):
    """Only the authenticated request gets the service token, delivered as stdin headers."""
    _, process, _ = setup_check
    assert hosting.main() == 0
    output = str(capsys.readouterr())
    assert "<preview>/" in output and "<access login>" in output
    assert "Content-Encoding: zstd." in output
    for number, call in enumerate(process.call_args_list):
        args = call.args[0]
        assert args[:2] == ["curl", "-q"]
        assert "-I" in args and "--location" not in args
        if number == 2:
            assert args[args.index("@-") - 1] == "-H"
            assert call.kwargs["input"] == (
                "CF-Access-Client-Id: private-client-id\nCF-Access-Client-Secret: private-secret\n"
            )
        else:
            assert call.kwargs["input"] == "" and "@-" not in args
        assert "private-secret" not in str(args) and "private-client-id" not in str(args)
    for value in (URL, "private-subdomain", "private-secret", "private-client-id", "private-cookie", "private-team"):
        assert value not in output


@pytest.mark.parametrize("missing", ["DIR", "DEMO_PREVIEW_URL", "CF_ACCESS_CLIENT_ID", "CF_ACCESS_CLIENT_SECRET"])
def test_hosting_missing_setting_refuses_before_requests(setup_check, monkeypatch, capsys, missing):
    """A missing setting gives one repair line and runs no process."""
    _, process, _ = setup_check
    monkeypatch.delenv(missing)
    assert hosting.main() == 1
    output = capsys.readouterr().err
    assert missing in output and len(output.splitlines()) == 1
    process.assert_not_called()


@pytest.mark.parametrize("bad", [
    "http://deploydesk-demo.private-subdomain.workers.dev", URL + "/path", URL + "?x=y",
    "https://other.example", "https://user:password@deploydesk-demo.private-subdomain.workers.dev",
    "https://private-subdomain\uff1aprivate-secret.workers.dev", "https://[private-subdomain",
])
def test_hosting_bad_url_refuses_without_echoing_it(setup_check, monkeypatch, capsys, bad):
    """A preview address must be an HTTPS origin with no credentials, query or path."""
    _, process, _ = setup_check
    monkeypatch.setenv("DEMO_PREVIEW_URL", bad)
    assert hosting.main() == 1
    output = str(capsys.readouterr())
    assert bad not in output
    assert "private-subdomain" not in output and "private-secret" not in output
    process.assert_not_called()


@pytest.mark.parametrize("bad", ["secret\nInjected: value", "secret\rInjected: value"])
def test_hosting_token_line_break_refuses(setup_check, monkeypatch, capsys, bad):
    """A token cannot insert another request header."""
    _, process, _ = setup_check
    monkeypatch.setenv("CF_ACCESS_CLIENT_SECRET", bad)
    assert hosting.main() == 1
    assert "line break" in capsys.readouterr().err
    process.assert_not_called()


def test_hosting_head_without_encoding_uses_get_headers(setup_check, capsys):
    """GET supplies compression metadata without printing or saving the response body."""
    _, process, replies = setup_check
    replies[2] = GOOD.replace("content-encoding: zstd\r\n", "")
    replies.append(GOOD.replace("zstd", "br"))
    assert hosting.main() == 0
    args = process.call_args_list[-1].args[0]
    assert "-I" not in args and args[args.index("--output") + 1] == hosting.os.devnull
    assert "Content-Encoding: br." in capsys.readouterr().out


@pytest.mark.parametrize("failure", [OSError("private-secret"), subprocess.TimeoutExpired("curl private-secret", 35)])
def test_hosting_process_failure_runs_remaining_checks(setup_check, capsys, failure):
    """A request failure stays private and does not skip later files or redirects."""
    _, process, _ = setup_check
    process.side_effect = [failure, subprocess.CompletedProcess([], 0, f"HTTP/2 302\nlocation: {LOGIN}\n", ""), subprocess.CompletedProcess([], 0, GOOD, "")]
    assert hosting.main() == 1
    assert process.call_count == 3
    output = str(capsys.readouterr())
    assert "private-secret" not in output and "Checks failed: 1." in output


@pytest.mark.parametrize("invalid", ["not HTTP", "HTTP/2 invalid", ""])
def test_hosting_malformed_response_fails(setup_check, invalid):
    """Missing or malformed headers count as failed requests."""
    _, _, replies = setup_check
    replies[2] = invalid
    assert hosting.main() == 1


@pytest.mark.parametrize("rule", [
    "https://example.com/*\n  X-Robots-Tag: noindex", "/:name\n  X-Robots-Tag: noindex",
    "/**\n  X-Robots-Tag: noindex", "  X-Robots-Tag: noindex", "/*\n  X-Other: value",
    "/*\n  ! X-Other", "/*\n  Cache-Control", "/*\n  X-Robots-Tag: :splat", "/*\n",
])
def test_hosting_unknown_rule_refuses_without_requests(setup_check, rule):
    """Unsupported Cloudflare syntax is refused rather than interpreted as another rule."""
    folder, process, _ = setup_check
    (folder / "_headers").write_text(rule)
    assert hosting.main() == 1
    process.assert_not_called()


def test_hosting_rules_join_in_order_and_detach_only_previous_values(tmp_path):
    """A later matching rule adds to earlier values unless it removes them first."""
    file = tmp_path / "_headers"
    file.write_text("/*\n  ! Cache-Control\n  Cache-Control: first\n/x\n  Cache-Control: second\n")
    rules = hosting.read_rules(file)
    assert hosting.expected_headers(rules, "/x")["cache-control"] == "first, second"
    file.write_text(file.read_text() + "/x\n  ! Cache-Control\n  Cache-Control: third\n")
    assert hosting.expected_headers(hosting.read_rules(file), "/x")["cache-control"] == "third"


def test_hosting_real_headers_give_every_file_one_agreed_cache_value():
    """The real rules include /, nested fonts and the licence without duplicate cache values."""
    rules = hosting.read_rules(SAMPLE / "_headers")
    for file in [SAMPLE, *(path for path in SAMPLE.rglob("*") if path.is_file())]:
        relative = "/" if file == SAMPLE else "/" + file.relative_to(SAMPLE).as_posix()
        headers = hosting.expected_headers(rules, relative)
        expected = "public, max-age=31536000" if file.suffix == ".woff2" else "public, max-age=0, must-revalidate"
        assert headers["cache-control"] == expected, relative
        assert headers["x-robots-tag"] == "noindex", relative
        if relative == "/fonts/LICENSE":
            assert headers["content-type"] == "text/plain"


def test_hosting_sample_links_assets_and_preserves_font_and_licence():
    """Every text asset exceeds Cloudflare's 50-byte Brotli/Zstandard minimum."""
    page = (SAMPLE / "index.html").read_text()
    for name in ("check.css", "check.js", "check.mjs"):
        assert name in page
    assert "fonts/overpass-latin-400-normal.woff2" in (SAMPLE / "check.css").read_text()
    for name in ("index.html", "check.css", "check.js", "check.mjs", "check.json", "check.svg"):
        assert (SAMPLE / name).stat().st_size >= 50
    for name in ("LICENSE", "overpass-latin-400-normal.woff2"):
        assert (SAMPLE / "fonts" / name).read_bytes() == (ROOT / "dev/demo-design/fonts/overpass" / name).read_bytes()


def test_hosting_checks_every_file_in_real_folder(setup_check, monkeypatch, capsys):
    """Replies for each sample asset pass, including the licence with its explicit text type."""
    _, process, replies = setup_check
    monkeypatch.setenv("DIR", str(SAMPLE))
    replies.pop()
    types = {
        "index.html": "text/html", "check.css": "text/css", "check.js": "text/javascript",
        "check.mjs": "text/javascript", "check.json": "application/json", "check.svg": "image/svg+xml",
        "fonts/LICENSE": "text/plain", "fonts/overpass-latin-400-normal.woff2": "font/woff2",
    }
    for name in sorted(types):
        reply = GOOD.replace("text/html", types[name])
        if name.endswith(".woff2"):
            reply = reply.replace("public, max-age=0, must-revalidate", "public, max-age=31536000")
        replies.append(reply)
    assert hosting.main() == 0
    args = [call.args[0] for call in process.call_args_list[2:]]
    assert len(args) == len(types)
    assert {call[-1] for call in args} == {URL + ("/" if name == "index.html" else "/" + name) for name in types}
    assert "Checks failed: 0." in capsys.readouterr().out


@pytest.mark.parametrize("failure", ["not_folder", "empty", "no_headers", "uncovered", "unknown_type"])
def test_hosting_folder_setup_errors_refuse_before_requests(setup_check, monkeypatch, capsys, failure):
    """Each folder error gives a repair instruction and makes no request."""
    folder, process, _ = setup_check
    if failure == "not_folder":
        monkeypatch.setenv("DIR", str(folder / "index.html"))
    elif failure == "empty":
        (folder / "index.html").unlink()
    elif failure == "no_headers":
        (folder / "_headers").unlink()
    elif failure == "uncovered":
        (folder / "_headers").write_text("/other\n  X-Robots-Tag: noindex\n")
    else:
        (folder / "other.unknown").write_text("Unknown type.")
    assert hosting.main() == 1
    output = capsys.readouterr().err
    assert len(output.splitlines()) == 1 and ";" in output
    process.assert_not_called()


@pytest.mark.parametrize("reply", [
    GOOD.replace("x-robots-tag: noindex", "x-robots-tag: noindex\r\nx-robots-tag: noindex"),
    GOOD.replace("cache-control: public, max-age=0, must-revalidate", "cache-control: public, max-age=0, must-revalidate\r\ncache-control: public, max-age=0, must-revalidate"),
])
def test_hosting_duplicate_headers_fail(setup_check, reply):
    """Duplicate headers cannot hide behind the last value a parser happens to keep."""
    _, _, replies = setup_check
    replies[2] = reply
    assert hosting.main() == 1


def test_hosting_http_redirect_to_other_address_fails(setup_check):
    """A redirect must keep the preview's host and root path."""
    _, _, replies = setup_check
    replies[0] = "HTTP/2 301\nlocation: https://wrong.example/\n\n"
    assert hosting.main() == 1


def test_hosting_wrong_login_host_fails(setup_check):
    """An arbitrary redirect is insufficient evidence that Access protects the preview."""
    _, _, replies = setup_check
    replies[1] = "HTTP/2 302\nlocation: https://cloudflareaccess.com.attacker.example/cdn-cgi/access/login/a\n\n"
    assert hosting.main() == 1


def test_hosting_curl_nonzero_fails_without_output(setup_check, capsys):
    """curl's stderr and stdout never reach the pasteable results."""
    _, process, _ = setup_check
    process.side_effect = None
    process.return_value = subprocess.CompletedProcess([], 7, URL, "private-secret")
    assert hosting.main() == 1
    assert process.call_count == 3
    output = str(capsys.readouterr())
    assert URL not in output and "private-secret" not in output


def test_hosting_absent_or_unknown_encoding_stays_safe(setup_check, capsys):
    """Compression is reported without failing an otherwise valid file or echoing unknown text."""
    _, _, replies = setup_check
    replies[2] = GOOD.replace("content-encoding: zstd\r\n", "")
    replies.append(GOOD.replace("content-encoding: zstd\r\n", ""))
    assert hosting.main() == 0
    assert "Content-Encoding: absent." in capsys.readouterr().out
    replies[:] = [f"HTTP/2 301\nlocation: {URL}/\n", f"HTTP/2 302\nlocation: {LOGIN}\n", GOOD.replace("zstd", "private-secret")]
    assert hosting.main() == 0
    output = capsys.readouterr().out
    assert "Content-Encoding: other." in output and "private-secret" not in output


def test_hosting_proxy_and_informational_headers_use_final_response():
    """Proxy setup and HTTP 103 cannot supply headers missing from the actual response."""
    raw = "HTTP/1.1 200 Connection established\r\n\r\nHTTP/2 103\r\nlink: private\r\n\r\n" + GOOD
    status, headers = hosting.parse_response(raw)
    assert status == 200 and headers["content-type"] == "text/html; charset=utf-8"
    assert "link" not in headers
