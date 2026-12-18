"""Check recorded HTTP replies and isolated planted failures; never run curl or read .env."""

from __future__ import annotations

import importlib.util
import json
import socket
import subprocess
from functools import partial
from io import BytesIO
from itertools import cycle
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "dev/demo-design/hosting-check"
SITE = ROOT / "site"
TOOLS = ROOT / "dev/demo-design/tools"
SPEC = importlib.util.spec_from_file_location("demo_hosting_check", TOOLS / "hosting_check.py")
assert SPEC is not None and SPEC.loader is not None
hosting = importlib.util.module_from_spec(SPEC)
with pytest.MonkeyPatch.context() as imports:
    imports.syspath_prepend(str(TOOLS))
    SPEC.loader.exec_module(hosting)
    serve = importlib.import_module("serve")
    live_hosting = importlib.import_module("live_hosting_check")

DOMAIN = "private-site.example"
URL = f"https://{DOMAIN}"
WORKERS = "https://sample-worker.private-account.workers.dev"
GATEWAY = "https://deploydesk-gateway-example.run.app"
WRONG_CODE = "test_wrong_token"
ADDRESS_CODE = "test_address_token"
QUESTION = {"question": "Hosting check.", "answer_review": False}
LIVE_REQUESTS = [
    (URL + "/live/status", "", None),
    (URL + "/live/status", "https://example.com", None),
    (URL + "/live/run", URL, QUESTION),
    (URL + "/live/run", URL, QUESTION | {"code": WRONG_CODE}),
    (URL + "/live/run?code=" + ADDRESS_CODE, URL, {}),
    (GATEWAY + "/live/status", "", None),
]
OFF = "HTTP/2 404\r\n\r\n"
WWW = f"https://www.{DOMAIN}"
LOGIN = "https://private-team.cloudflareaccess.com/cdn-cgi/access/login/private?token=private-cookie"
CSP = "default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; object-src 'none'"
HEADERS = f"""/*
  Cache-Control: public, max-age=0, must-revalidate
  Content-Security-Policy: {CSP}
  X-Content-Type-Options: nosniff

/*.woff2
  ! Cache-Control
  Cache-Control: public, max-age=31536000
"""
GOOD = (
    "HTTP/2 200\r\n"
    "cache-control: public, max-age=0, must-revalidate\r\n"
    f"content-security-policy: {CSP}\r\n"
    "x-content-type-options: nosniff\r\n"
    "content-type: text/html; charset=utf-8\r\n"
    "content-encoding: zstd\r\n"
    "set-cookie: private-cookie\r\n\r\n"
)


def _live_reply(status, body):
    return subprocess.CompletedProcess([], 0, json.dumps(body).encode() + f"\n{status:03d} 1.234567".encode(), b"")


def _live_replies(on):
    runs = [(403, "code_not_accepted"), (403, "code_not_accepted"), (400, "code_in_address")]
    return [
        _live_reply(200, {"live": on}),
        _live_reply(403, {"reason": "origin_not_allowed"}),
        *(_live_reply(status, {"reason": reason}) for status, reason in (runs if on else [(503, "switched_off")] * 3)),
        _live_reply(403, {"reason": "forbidden"}),
    ]


def _live_lines(on):
    run_label = "Status 403, code_not_accepted: passed." if on else "Status 503, switched_off: passed."
    return [
        "Check: https://<site>/live/status.",
        "Status 200: passed.",
        f"Live mode: {'on' if on else 'off'}.",
        "Seconds to reply: 1.2.",
        "",
        "Check: https://<site>/live/status from another origin.",
        "Status 403, origin_not_allowed: passed.",
        "",
        "Check: https://<site>/live/run without a code.",
        run_label,
        "",
        "Check: https://<site>/live/run with a wrong code.",
        run_label,
        "",
        "Check: https://<site>/live/run with a code in the address.",
        "Status 400, code_in_address: passed." if on else run_label,
        "",
        "Check: <gateway>/live/status without the Worker's secret.",
        "Status 403, forbidden: passed.",
        "",
        f"Failed attempts this check added for your address: {2 if on else 0}.",
        "",
    ]


@pytest.fixture
def setup_check(tmp_path, monkeypatch):
    """Return a one-page folder and a process stand-in with good recorded replies."""
    folder = tmp_path / "site"
    folder.mkdir()
    (folder / "index.html").write_text("A page.")
    (folder / "_headers").write_text(HEADERS)
    config = tmp_path / "wrangler.json"
    config.write_text(json.dumps({"name": "sample-worker", "routes": [{"custom_domain": True, "pattern": DOMAIN}]}))
    monkeypatch.setattr(hosting, "CONFIG", config)
    monkeypatch.setattr(hosting, "load_local_env", Mock())
    monkeypatch.setattr(hosting, "ROOT", tmp_path)
    monkeypatch.delenv("OPEN", raising=False)
    monkeypatch.delenv("DEMO_WORKERS_DEV_URL", raising=False)
    monkeypatch.delenv("DEMO_GATEWAY_URL", raising=False)
    monkeypatch.setattr(live_hosting.secrets, "token_urlsafe", Mock(side_effect=cycle([WRONG_CODE, ADDRESS_CODE])))
    monkeypatch.setenv("DEMO_SITE_URL", URL)
    monkeypatch.setenv("CF_ACCESS_CLIENT_ID", "private-client-id")
    monkeypatch.setenv("CF_ACCESS_CLIENT_SECRET", "private-secret")
    replies = [
        f"HTTP/2 301\r\nlocation: {URL}/\r\n\r\n",
        f"HTTP/2 302\r\nlocation: {LOGIN}\r\n\r\n",
        f"HTTP/2 301\r\nlocation: {URL}/\r\n\r\n",
        f"HTTP/2 308\r\nlocation: {URL}/index.html\r\n\r\n",
        GOOD,
    ]
    def run(args, **kwargs):
        if "--write-out" not in args:
            return subprocess.CompletedProcess([], 0, replies.pop(0), "")
        origin = next((arg.removeprefix("Origin: ") for arg in args if arg.startswith("Origin: ")), "")
        body = json.loads(kwargs["input"]) if kwargs["input"] else None
        index = LIVE_REQUESTS.index((args[-1], origin, body))
        reply = process.live_replies[index]
        if isinstance(reply, Exception):
            raise reply
        raw, _, metadata = reply.stdout.rpartition(b"\n")
        Path(args[args.index("--output") + 1]).write_bytes(raw)
        return subprocess.CompletedProcess(args, reply.returncode, metadata, reply.stderr)

    process = Mock(side_effect=run)
    process.live_replies = _live_replies(True)
    monkeypatch.setattr(hosting.subprocess, "run", process)
    return folder, process, replies


def _open_site(monkeypatch, replies):
    monkeypatch.setenv("OPEN", "1")
    monkeypatch.setenv("DEMO_WORKERS_DEV_URL", WORKERS)
    monkeypatch.setenv("DEMO_GATEWAY_URL", GATEWAY)
    replies[1] = OFF


@pytest.mark.parametrize("opened", [False, True])
@pytest.mark.parametrize("plant, old, new", [
    ("cache", "public, max-age=0, must-revalidate", "public, max-age=99"),
    ("robots", "HTTP/2 200\r\n", "HTTP/2 200\r\nx-robots-tag: noindex\r\n"),
    ("policy", CSP, "default-src 'self'"),
    ("nosniff", "x-content-type-options: nosniff\r\n", ""),
    ("type", "text/html", "application/octet-stream"),
    ("status", "HTTP/2 200", "HTTP/2 404"),
    ("http", "HTTP/2 301", "HTTP/2 200"),
    ("www", "HTTP/2 301", "HTTP/2 302"),
    ("path", "/index.html", "/"),
    ("access", "HTTP/2 302", "HTTP/2 200"),
])
def test_hosting_each_plant_fails_then_restoration_passes(setup_check, monkeypatch, capsys, opened, plant, old, new):
    """Each wrong reply alone fails the whole command; restoring it passes the same command."""
    _, process, replies = setup_check
    if opened:
        _open_site(monkeypatch, replies)
    original = list(replies)
    index = {"http": 0, "access": 1, "www": 2, "path": 3}.get(plant, 4)
    if opened and plant == "access":
        old = "HTTP/2 404"
    replies[index] = replies[index].replace(old, new)
    assert hosting.main() == 1, f"Plant {plant} wasn't detected"
    assert process.call_count == (11 if opened else 5)
    planted = capsys.readouterr().out
    assert "FAILED" in planted and "Checks failed: 1." in planted
    if plant == "robots":
        assert "X-Robots-Tag: FAILED." in planted
    replies[:] = original
    process.reset_mock()
    assert hosting.main() == 0, f"Restored {plant} didn't pass"
    restored = capsys.readouterr().out
    assert "FAILED" not in restored and "Checks failed: 0." in restored


@pytest.mark.parametrize("opened", [False, True])
@pytest.mark.parametrize("origin", [URL, f"https://{DOMAIN.upper()}"])
@pytest.mark.parametrize("on", [True, False])
def test_hosting_good_replies_keep_credentials_off_arguments_and_output(
    setup_check, monkeypatch, capsys, origin, opened, on,
):
    """Only the authenticated request gets the service token, delivered as stdin headers."""
    _, process, replies = setup_check
    if opened:
        _open_site(monkeypatch, replies)
        process.live_replies = _live_replies(on)
    monkeypatch.setenv("DEMO_SITE_URL", origin)
    assert hosting.main() == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert output.out.splitlines() == [
        "Check: http://<site>/.",
        "Redirect to https://<site>/: passed.",
        "",
        "Check: <workers.dev>/." if opened else "Check: https://<site>/ without service token.",
        "Status 404: passed." if opened else "Redirect to <access login>: passed.",
        "",
        "Check: https://www.<site>/.",
        "Redirect to https://<site>/: passed.",
        "",
        "Check: https://www.<site>/index.html.",
        "Redirect to https://<site>/index.html: passed.",
        "",
        "Check: <site>/.",
        "Status 200: passed.",
        "Cache-Control: passed.",
        "X-Robots-Tag: passed.",
        "Content-Security-Policy: passed.",
        "X-Content-Type-Options: passed.",
        "Content-Type: passed.",
        "Content-Encoding: zstd.",
        "",
        *(_live_lines(on) if opened else []),
        "Requests sent again: 0.",
        "Checks failed: 0.",
    ]
    assert [call.args[0][-1] for call in process.call_args_list[:5]] == [
        f"http://{DOMAIN}/", (WORKERS if opened else URL) + "/", WWW + "/", WWW + "/index.html", URL + "/",
    ]
    for number, call in enumerate(process.call_args_list[:5]):
        args = call.args[0]
        assert args[:2] == ["curl", "-q"]
        assert ("-I" in args) == (not opened or number != 1)
        assert "--location" not in args
        if number == 4 and not opened:
            assert args[args.index("@-") - 1] == "-H"
            assert call.kwargs["input"] == (
                "CF-Access-Client-Id: private-client-id\nCF-Access-Client-Secret: private-secret\n"
            )
        else:
            assert call.kwargs["input"] == "" and "@-" not in args
        assert "private-secret" not in str(args) and "private-client-id" not in str(args)
    for value in (DOMAIN, "cloudflareaccess.com", "private-secret", "private-client-id", "private-cookie"):
        assert value not in output.out
    assert len(process.call_args_list) == (11 if opened else 5)
    if opened:
        hosting.load_local_env.assert_called_once_with(only={"DEMO_SITE_URL", "DEMO_WORKERS_DEV_URL", "DEMO_GATEWAY_URL"})
        assert [call.args[0][-1] for call in process.call_args_list[5:]] == [item[0] for item in LIVE_REQUESTS]
        for call, (_, origin_header, body) in zip(process.call_args_list[5:], LIVE_REQUESTS, strict=True):
            args = call.args[0]
            assert args[:2] == ["curl", "-q"] and "--location" not in args and "-I" not in args
            assert args[args.index("--max-time") + 1] == "30"
            assert args[args.index("--connect-timeout") + 1] == "10"
            assert args[args.index("--max-filesize") + 1] == "4096"
            assert args[args.index("--write-out") + 1] == "%{http_code} %{time_total}"
            assert (f"Origin: {origin_header}" in args) if origin_header else not any(
                arg.startswith("Origin:") for arg in args
            )
            assert not any("X-Gateway-Secret" in arg for arg in args)
            if body is None:
                assert call.kwargs["input"] == b"" and "--data-binary" not in args
            else:
                assert json.loads(call.kwargs["input"]) == body
                assert args[args.index("--data-binary") + 1] == "@-"
                assert "Content-Type: application/json" in args
                assert WRONG_CODE not in str(args) and "Hosting check." not in str(args)
        assert live_hosting.secrets.token_urlsafe.call_args_list == [((16,), {}), ((16,), {})]
        for private in (GATEWAY, WRONG_CODE, ADDRESS_CODE, '{"live":', '{"reason":'):
            assert private not in str(output)


@pytest.mark.parametrize("missing, option", [
    ("DEMO_SITE_URL", ""), ("DEMO_SITE_URL", " OPEN=1"),
    ("CF_ACCESS_CLIENT_ID", ""), ("CF_ACCESS_CLIENT_SECRET", ""),
])
def test_hosting_missing_setting_refuses_before_requests(setup_check, monkeypatch, capsys, missing, option):
    """A missing setting gives one repair line and runs no process."""
    _, process, replies = setup_check
    if option:
        _open_site(monkeypatch, replies)
    monkeypatch.delenv(missing)
    monkeypatch.setenv("DEMO_PREVIEW_URL", URL)
    assert hosting.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == f"{missing} is missing; set it in .env and run make demo-hosting-check{option} again.\n"
    assert DOMAIN not in output.err
    process.assert_not_called()


@pytest.mark.parametrize("bad", [
    DOMAIN, f"http://{DOMAIN}", URL + "/path", URL + "/", URL + "?x=y", URL + "?",
    URL + "#fragment", URL + "#", URL + ":443", f"https://user:password@{DOMAIN}",
    "https://private-site\uff1aprivate-secret.example", "https://[private-site",
])
def test_hosting_bad_url_refuses_without_echoing_it(setup_check, monkeypatch, capsys, bad):
    """The site address must be an HTTPS origin made up of only the scheme and hostname."""
    _, process, _ = setup_check
    monkeypatch.setenv("DEMO_SITE_URL", bad)
    assert hosting.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Set DEMO_SITE_URL in .env to https:// followed by the site hostname.\n"
    assert bad not in output.err and DOMAIN not in output.err
    process.assert_not_called()


def test_hosting_wrong_site_host_refuses_before_requests(setup_check, monkeypatch, capsys):
    """A valid HTTPS origin still fails if the Worker names a different domain."""
    _, process, _ = setup_check
    monkeypatch.setenv("DEMO_SITE_URL", "https://other.example")
    assert hosting.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Set DEMO_SITE_URL in .env to the HTTPS origin for the Custom Domain in wrangler.json.\n"
    assert DOMAIN not in output.err and "other.example" not in output.err
    process.assert_not_called()


@pytest.mark.parametrize("config_text", [None, "{", "{}"], ids=["unreadable", "not-json", "no-domain"])
def test_hosting_bad_wrangler_config_refuses_before_requests(setup_check, capsys, config_text):
    """The hosting check needs the Wrangler config to know where it can send the service token."""
    _, process, _ = setup_check
    if config_text is None:
        hosting.CONFIG.unlink()
    else:
        hosting.CONFIG.write_text(config_text)
    assert hosting.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Check the Custom Domain in dev/demo-design/hosting/wrangler.json.\n"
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
    replies[4] = GOOD.replace("content-encoding: zstd\r\n", "")
    replies.append(GOOD.replace("zstd", "br"))
    assert hosting.main() == 0
    args = process.call_args_list[-1].args[0]
    assert "-I" not in args and args[args.index("--output") + 1] == hosting.os.devnull
    assert "Content-Encoding: br." in capsys.readouterr().out


def _file_attempts(setup_check, *attempts):
    _, process, replies = setup_check
    process.side_effect = [
        *(subprocess.CompletedProcess([], 0, reply, "") for reply in replies[:-1]),
        *attempts,
    ]
    return process


@pytest.mark.parametrize("lost", [
    subprocess.CompletedProcess([], 7, "", "private-error"),
    subprocess.TimeoutExpired("curl", 35),
])
def test_hosting_lost_connection_then_good_reply_passes(setup_check, capsys, lost):
    """A brief outage should not hide a good file."""
    process = _file_attempts(setup_check, lost, subprocess.CompletedProcess([], 0, GOOD, ""))
    assert hosting.main() == 0
    assert process.call_args_list[-2] == process.call_args_list[-1]
    output = capsys.readouterr().out
    assert output.splitlines()[-2:] == ["Requests sent again: 1.", "Checks failed: 0."]
    assert DOMAIN not in output


def test_hosting_three_lost_connections_fail(setup_check, capsys):
    """Stop after the third attempt and keep the original failure line."""
    lost = subprocess.CompletedProcess([], 28, "", "private-error")
    process = _file_attempts(setup_check, lost, lost, lost)
    assert hosting.main() == 1
    assert process.call_count == 7
    output = capsys.readouterr().out
    assert "File request: FAILED." in output.splitlines()
    assert output.splitlines()[-2:] == ["Requests sent again: 2.", "Checks failed: 1."]


@pytest.mark.parametrize("reply", ["HTTP/2 503\n\n", "not HTTP", subprocess.TimeoutExpired("curl", 35, output=b"HTTP/2 503")])
def test_hosting_wrong_reply_fails_without_retry(setup_check, capsys, reply):
    """Even a timeout after headers arrived must not give the site a second chance."""
    result = subprocess.CompletedProcess([], 0, reply, "") if isinstance(reply, str) else reply
    process = _file_attempts(setup_check, result)
    assert hosting.main() == 1
    assert process.call_count == 5
    assert "Requests sent again: 0." in capsys.readouterr().out


def test_hosting_repeated_request_keeps_token_on_stdin(setup_check, capsys):
    """Both attempts must keep the service token out of arguments, environment and output."""
    process = _file_attempts(
        setup_check, subprocess.CompletedProcess([], 7, "", ""), subprocess.CompletedProcess([], 0, GOOD, ""),
    )
    assert hosting.main() == 0
    assert process.call_count == 6
    output = str(capsys.readouterr())
    for call in process.call_args_list[-2:]:
        assert call.kwargs["input"] == "CF-Access-Client-Id: private-client-id\nCF-Access-Client-Secret: private-secret\n"
        for value in ("private-client-id", "private-secret"):
            assert value not in str(call.args) + str(call.kwargs["env"]) + output


@pytest.mark.parametrize("failure", [OSError("private-secret"), subprocess.TimeoutExpired("curl private-secret", 35)])
def test_hosting_process_failure_runs_remaining_checks(setup_check, capsys, failure):
    """A request failure stays private and does not skip later files or redirects."""
    _, process, replies = setup_check
    process.side_effect = [failure] * 3 + [subprocess.CompletedProcess([], 0, reply, "") for reply in replies[1:]]
    assert hosting.main() == 1
    assert process.call_count == 7
    output = str(capsys.readouterr())
    assert "private-secret" not in output and "Checks failed: 1." in output


@pytest.mark.parametrize("invalid", ["not HTTP", "HTTP/2 invalid", ""])
def test_hosting_malformed_response_fails(setup_check, invalid):
    """Missing or malformed headers count as failed requests."""
    _, _, replies = setup_check
    replies[4] = invalid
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
    """The site rules cover every asset, with exceptions for the fonts and licences."""
    rules = hosting.read_rules(SITE / "_headers")
    for file in SITE.rglob("*"):
        if not file.is_file() or file == SITE / "_headers":
            continue
        relative = hosting.asset_path(file.relative_to(SITE))
        headers = hosting.expected_headers(rules, relative)
        expected = "public, max-age=31536000" if file.suffix == ".woff2" else "public, max-age=0, must-revalidate"
        assert headers["cache-control"] == expected, relative
        assert "x-robots-tag" not in headers, relative
        assert headers["content-security-policy"] == CSP, relative
        assert headers["x-content-type-options"] == "nosniff", relative
        if relative in {"/fonts/overpass/LICENSE", "/fonts/overpass-dot/LICENSE"}:
            assert headers["content-type"] == "text/plain"


@pytest.mark.parametrize("path,file", [
    ("/", "index.html"),
    ("/css/base.css", "css/base.css"),
    ("/fonts/overpass/LICENSE", "fonts/overpass/LICENSE"),
    ("/fonts/overpass-dot/LICENSE", "fonts/overpass-dot/LICENSE"),
    ("/fonts/overpass/overpass-latin-400-normal.woff2", "fonts/overpass/overpass-latin-400-normal.woff2"),
])
def test_local_preview_sends_the_hosted_headers(path, file):
    """The preview maps the served path to its file and sends the site's header rules."""
    handler = object.__new__(serve.SiteHandler)
    handler.folder = SITE
    handler.rules = hosting.read_rules(SITE / "_headers")
    handler.plants, handler.path = None, path
    handler.send_response, handler.send_header, handler.end_headers = Mock(), Mock(), Mock()
    handler.wfile = BytesIO()
    handler.do_GET()
    handler.send_response.assert_called_once_with(200)
    sent = dict(call.args for call in handler.send_header.call_args_list)
    assert sent.items() >= hosting.expected_headers(handler.rules, path).items()
    assert sent["content-type"] == hosting.CONTENT_TYPES[Path(file).suffix]
    assert handler.wfile.getvalue() == (SITE / file).read_bytes()


@pytest.mark.parametrize("path", ["/_headers", "/__plants__/keyboard.html", "/%2e%2e/AGENTS.md"])
def test_local_preview_serves_only_public_files(path):
    """The preview withholds the header rules, browser plants and files outside the site."""
    handler = object.__new__(serve.SiteHandler)
    handler.folder, handler.path, handler.plants = SITE, path, None
    handler.send_error = Mock()
    handler.do_GET()
    handler.send_error.assert_called_once_with(404)


def test_local_preview_keeps_a_burst_of_connections_waiting():
    """Chrome opens many connections at once, and the server must lose none while it is busy."""
    # why: 64 is 4 times the 16 files the home page asks for at once. A server that listens
    # but hasn't begun to serve stands in for a busy one. With Python's default queue of 5 it
    # kept 19 connections on macOS and refused the next, so this test failed.
    with serve.SiteServer(("127.0.0.1", 0), serve.SiteHandler) as server:
        clients = []
        try:
            for _ in range(64):
                clients.append(socket.create_connection(server.server_address[:2], timeout=2))
        finally:
            for client in clients:
                client.close()
    assert len(clients) == 64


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


@pytest.mark.parametrize("opened", [False, True])
def test_hosting_checks_every_file_in_real_folder(setup_check, monkeypatch, capsys, opened):
    """Replies for every site asset pass, including both licences with their explicit type."""
    _, process, replies = setup_check
    monkeypatch.setattr(hosting, "ROOT", ROOT)
    files = sorted(file for file in SITE.rglob("*") if file.is_file() and file != SITE / "_headers")
    if opened:
        _open_site(monkeypatch, replies)
    replies.pop()
    first_file = files[0].relative_to(SITE).as_posix()
    replies[3] = f"HTTP/2 308\r\nlocation: {URL}/{first_file}\r\n\r\n"
    for file in files:
        reply = GOOD.replace("text/html", hosting.CONTENT_TYPES[file.suffix])
        if file.suffix == ".woff2":
            reply = reply.replace("public, max-age=0, must-revalidate", "public, max-age=31536000")
        replies.append(reply)
    assert hosting.main() == 0
    args = [call.args[0] for call in process.call_args_list[4:4 + len(files)]]
    assert len(args) == len(files)
    assert process.call_count == 4 + len(files) + (6 if opened else 0)
    assert {call[-1] for call in args} == {URL + hosting.asset_path(file.relative_to(SITE)) for file in files}
    assert "Checks failed: 0." in capsys.readouterr().out


@pytest.mark.parametrize("failure", ["not_folder", "empty", "no_headers", "uncovered", "unknown_type",
                                     "no_policy", "no_nosniff"])
def test_hosting_folder_setup_errors_refuse_before_requests(setup_check, monkeypatch, capsys, failure):
    """Each folder error gives a repair instruction and makes no request."""
    folder, process, _ = setup_check
    if failure == "not_folder":
        monkeypatch.setattr(hosting, "ROOT", folder)
    elif failure == "empty":
        (folder / "index.html").unlink()
    elif failure == "no_headers":
        (folder / "_headers").unlink()
    elif failure == "uncovered":
        (folder / "_headers").write_text("/other\n  X-Robots-Tag: noindex\n")
    elif failure in {"no_policy", "no_nosniff"}:
        header = "Content-Security-Policy" if failure == "no_policy" else "X-Content-Type-Options"
        (folder / "_headers").write_text(HEADERS + f"/\n  ! {header}\n")
    else:
        (folder / "other.unknown").write_text("Unknown type.")
    assert hosting.main() == 1
    output = capsys.readouterr().err
    assert len(output.splitlines()) == 1
    if failure in {"no_policy", "no_nosniff"}:
        assert f"without {header}" in output
    process.assert_not_called()


def test_hosting_duplicate_headers_fail(setup_check):
    """Duplicate headers cannot hide behind the last value a parser happens to keep."""
    _, _, replies = setup_check
    cache = "cache-control: public, max-age=0, must-revalidate\r\n"
    replies[4] = GOOD.replace(cache, cache * 2)
    assert hosting.main() == 1


def test_hosting_http_redirect_to_other_address_fails(setup_check):
    """The HTTP redirect must keep the site's host and root path."""
    _, _, replies = setup_check
    replies[0] = "HTTP/2 301\nlocation: https://wrong.example/\n\n"
    assert hosting.main() == 1


def test_hosting_wrong_login_host_fails(setup_check):
    """The redirect must go to the Access login to show that Access protects the site."""
    _, _, replies = setup_check
    replies[1] = "HTTP/2 302\nlocation: https://cloudflareaccess.com.attacker.example/cdn-cgi/access/login/a\n\n"
    assert hosting.main() == 1


@pytest.mark.parametrize("index, status, destination, exit_code", [
    pytest.param(2, 200, URL + "/", 0, id="serves-page"),
    pytest.param(2, 302, URL + "/", 0, id="temporary-redirect"),
    pytest.param(3, 308, "https://wrong.example/index.html", 0, id="other-host"),
    pytest.param(3, 308, URL + "/", 0, id="dropped-path"),
    pytest.param(2, 301, URL + "/", 7, id="curl-failure"),
])
def test_hosting_www_failure_keeps_checking_files(setup_check, capsys, index, status, destination, exit_code):
    """One failed redirect adds one failure and leaves later requests in place."""
    _, process, replies = setup_check
    replies[index] = f"HTTP/2 {status}\r\nlocation: {destination}\r\n\r\n"
    process.side_effect = [
        subprocess.CompletedProcess([], exit_code if number == index else 0, reply, "curl: private-secret")
        for number, reply in enumerate(replies)
    ]
    assert hosting.main() == 1
    assert [call.args[0][-1] for call in process.call_args_list] == [
        f"http://{DOMAIN}/", URL + "/", WWW + "/", WWW + "/index.html", URL + "/",
    ]
    output = capsys.readouterr()
    path = "/" if index == 2 else "/index.html"
    failure_line = "www redirect request" if exit_code else f"Redirect to https://<site>{path}"
    assert f"{failure_line}: FAILED." in output.out.splitlines()
    assert "Status 200: passed." in output.out.splitlines()
    assert output.out.endswith("Checks failed: 1.\n") and output.err == ""
    for value in (DOMAIN, "wrong.example", "private-secret"):
        assert value not in output.out


def test_hosting_curl_nonzero_fails_without_output(setup_check, capsys):
    """curl's stderr and stdout never reach the pasteable results."""
    _, process, _ = setup_check
    process.side_effect = None
    process.return_value = subprocess.CompletedProcess([], 7, URL, "private-secret")
    assert hosting.main() == 1
    assert process.call_count == 5
    output = str(capsys.readouterr())
    assert URL not in output and "private-secret" not in output


def test_hosting_absent_or_unknown_encoding_stays_safe(setup_check, capsys):
    """Compression is reported without failing an otherwise valid file or echoing unknown text."""
    _, _, replies = setup_check
    original = list(replies)
    replies[4] = GOOD.replace("content-encoding: zstd\r\n", "")
    replies.append(GOOD.replace("content-encoding: zstd\r\n", ""))
    assert hosting.main() == 0
    assert "Content-Encoding: absent." in capsys.readouterr().out
    replies[:] = original
    replies[4] = GOOD.replace("zstd", "private-secret")
    assert hosting.main() == 0
    output = capsys.readouterr().out
    assert "Content-Encoding: other." in output and "private-secret" not in output


def test_hosting_proxy_and_informational_headers_use_final_response():
    """Proxy setup and HTTP 103 cannot supply headers missing from the actual response."""
    raw = "HTTP/1.1 200 Connection established\r\n\r\nHTTP/2 103\r\nlink: private\r\n\r\n" + GOOD
    status, headers = hosting.parse_response(raw)
    assert status == 200 and headers["content-type"] == "text/html; charset=utf-8"
    assert "link" not in headers


@pytest.mark.parametrize("bad", ["0", "true", "2", " ", "1 ", "private-choice\n"])
def test_hosting_invalid_open_stops_before_requests(setup_check, monkeypatch, capsys, bad):
    """Only 1 selects the open site."""
    _, process, _ = setup_check
    monkeypatch.setenv("OPEN", bad)
    assert hosting.main() == 1
    assert capsys.readouterr() == ("", "Use OPEN=1 for the open site or omit OPEN for the login check.\n")
    process.assert_not_called()


@pytest.mark.parametrize("bad", [
    None, "", WORKERS.replace("https:", "http:"), WORKERS.replace("sample-worker", "other"),
    "https://sample-worker.private-account.example.com",
    *(WORKERS.replace("private-account", label) for label in (
        "", "a.b", "-a", "a-", "a_b", "a" * 64, "a@b", "é",
    )),
    *(WORKERS + suffix for suffix in ("/", "/path", ":443", "?", "#", ".example", "\n")),
    WORKERS.replace("workers.dev", "workersXdev"), WORKERS.replace("sample-worker.", ""),
])
def test_open_bad_workers_address_stops_before_requests(setup_check, monkeypatch, capsys, bad):
    """Reject any address outside the Worker's own name and one account label."""
    _, process, _ = setup_check
    monkeypatch.setenv("OPEN", "1")
    if bad is not None:
        monkeypatch.setenv("DEMO_WORKERS_DEV_URL", bad)
    assert hosting.main() == 1
    assert capsys.readouterr() == (
        "", "Set DEMO_WORKERS_DEV_URL in .env to https://<worker>.<account>.workers.dev as shown in test option 14.\n",
    )
    process.assert_not_called()


@pytest.mark.parametrize("with_token", [True, False])
def test_open_never_uses_access_credentials(setup_check, monkeypatch, capsys, with_token):
    """Even a GET after a HEAD without compression details goes out without credentials."""
    _, process, replies = setup_check
    _open_site(monkeypatch, replies)
    if not with_token:
        monkeypatch.delenv("CF_ACCESS_CLIENT_ID")
        monkeypatch.delenv("CF_ACCESS_CLIENT_SECRET")
    replies[4] = GOOD.replace("content-encoding: zstd\r\n", "")
    replies.append(GOOD.replace("zstd", "private-encoding"))
    assert hosting.main() == 0
    assert [call.args[0][-1] for call in process.call_args_list[:6]] == [
        f"http://{DOMAIN}/", WORKERS + "/", WWW + "/", WWW + "/index.html", URL + "/", URL + "/",
    ]
    for call in process.call_args_list[:6]:
        assert call.kwargs["input"] == "" and "@-" not in call.args[0]
    for call in process.call_args_list:
        assert "@-" not in call.args[0] or "--data-binary" in call.args[0]
        assert "--location" not in call.args[0]
        assert "CF_ACCESS_CLIENT_ID" not in call.kwargs["env"]
        assert "CF_ACCESS_CLIENT_SECRET" not in call.kwargs["env"]
        assert "private-secret" not in str(call.args) and "private-client-id" not in str(call.args)
    output = capsys.readouterr()
    assert "Check: <workers.dev>/.\nStatus 404: passed." in output.out
    assert "Checks failed: 0." in output.out and output.err == ""
    for value in (DOMAIN, "private-account", "private-secret", "private-client-id", "private-encoding"):
        assert value not in output.out


def test_open_loads_only_addresses_from_file(setup_check, monkeypatch, tmp_path):
    """The check leaves token settings in the file even when the shell supplies neither."""
    from deploydesk.config import load_local_env

    _, _, replies = setup_check
    replies[1] = OFF
    settings = tmp_path / "settings"
    settings.write_text(f"DEMO_SITE_URL={URL}\nexport DEMO_WORKERS_DEV_URL='{WORKERS}'\n"
                        f"DEMO_GATEWAY_URL={GATEWAY}\n"
                        "CF_ACCESS_CLIENT_SECRET=private-secret\nCF_ACCESS_CLIENT_ID=private-id\n")
    monkeypatch.setattr(hosting, "load_local_env", partial(load_local_env, settings))
    monkeypatch.setenv("OPEN", "1")
    monkeypatch.delenv("DEMO_SITE_URL")
    monkeypatch.delenv("CF_ACCESS_CLIENT_ID")
    monkeypatch.delenv("CF_ACCESS_CLIENT_SECRET")
    # why: the loader adds this address to the process. Setting and deleting it here makes
    # monkeypatch remove it after the test.
    monkeypatch.setenv("DEMO_WORKERS_DEV_URL", "")
    monkeypatch.delenv("DEMO_WORKERS_DEV_URL")
    monkeypatch.setenv("DEMO_GATEWAY_URL", "")
    monkeypatch.delenv("DEMO_GATEWAY_URL")
    assert hosting.main() == 0
    assert "CF_ACCESS_CLIENT_SECRET" not in hosting.os.environ
    assert "CF_ACCESS_CLIENT_ID" not in hosting.os.environ


@pytest.mark.parametrize("index,reply,code", [
    (4, f"HTTP/2 302\nlocation: {LOGIN}\n\n", 0),
    (1, f"HTTP/2 302\nlocation: {LOGIN}\n\n", 0),
    (1, f"HTTP/2 301\nlocation: {URL}/\n\n", 0),
    (1, "HTTP/2 503\n\n", 0),
    (1, OFF, 7),
])
def test_open_bad_reply_fails_then_restoration_passes(setup_check, monkeypatch, capsys, index, reply, code):
    """A login, another redirect, a server error or a lost connection proves nothing."""
    _, process, replies = setup_check
    _open_site(monkeypatch, replies)
    original = process.side_effect
    static_replies = iter([
        subprocess.CompletedProcess([], code, reply, "private-error") if i == index
        else subprocess.CompletedProcess([], 0, good, "") for i, good in enumerate(replies)
    ])
    process.side_effect = lambda args, **kwargs: (
        original(args, **kwargs) if "--write-out" in args else next(static_replies)
    )
    assert hosting.main() == 1
    output = capsys.readouterr()
    label = "workers.dev request" if code else "Status 404" if index == 1 else "Status 200"
    assert f"{label}: FAILED." in output.out and "Checks failed: 1." in output.out
    assert "private" not in str(output)
    process.side_effect = original
    assert hosting.main() == 0
    assert "Checks failed: 0." in capsys.readouterr().out


@pytest.mark.parametrize("bad", [
    None, "", GATEWAY.replace("deploydesk-gateway", "deploydesk-live"), GATEWAY.replace("https:", "http:"),
    GATEWAY.replace(".run.app", ".example.com"), GATEWAY.replace("example", "-example_"),
    *(GATEWAY + suffix for suffix in ("/", "/path", ":443", "?", "?x=y", "#", "#fragment", "\n")),
    GATEWAY.replace("https://", "https://user:password@"),
])
def test_open_bad_gateway_address_stops_before_requests(setup_check, monkeypatch, capsys, bad):
    """Only the gateway's HTTPS origin may receive the direct check."""
    _, process, replies = setup_check
    _open_site(monkeypatch, replies)
    if bad is None:
        monkeypatch.delenv("DEMO_GATEWAY_URL")
    else:
        monkeypatch.setenv("DEMO_GATEWAY_URL", bad)
    assert hosting.main() == 1
    assert capsys.readouterr() == (
        "", "Set DEMO_GATEWAY_URL in .env to https://deploydesk-gateway-<...>.run.app.\n",
    )
    process.assert_not_called()


@pytest.mark.parametrize("on", [True, False])
@pytest.mark.parametrize("index", range(6))
def test_open_each_live_check_fails_then_restoration_passes(setup_check, monkeypatch, capsys, on, index):
    """Each wrong live reply adds one failure. Only an unreadable switch skips the run checks."""
    _, process, replies = setup_check
    _open_site(monkeypatch, replies)
    original = list(replies)
    process.live_replies = _live_replies(on)
    good = process.live_replies[index]
    process.live_replies[index] = _live_reply(502, {"reason": "gateway_unavailable"})
    assert hosting.main() == 1
    output = capsys.readouterr().out
    assert output.count("FAILED.") == 1 and "Checks failed: 1." in output
    assert "Reply: status 502, reason gateway_unavailable." in output
    assert process.call_count == (8 if index == 0 else 11)
    assert ("Run checks: skipped, because the status route failed." in output) == (index == 0)
    replies[:] = original
    process.live_replies[index] = good
    process.reset_mock()
    assert hosting.main() == 0
    assert "Checks failed: 0." in capsys.readouterr().out
    assert process.call_count == 11


@pytest.mark.parametrize("body", [{"live": 1}, {"live": "false"}, {"live": True, "extra": 1}, [], {}])
def test_open_invalid_switch_reply_skips_run_checks(setup_check, monkeypatch, capsys, body):
    """Status 200 alone does not establish whether the switch is on or off."""
    _, process, replies = setup_check
    _open_site(monkeypatch, replies)
    process.live_replies[0] = _live_reply(200, body)
    assert hosting.main() == 1
    assert [call.args[0][-1] for call in process.call_args_list[5:]] == [LIVE_REQUESTS[i][0] for i in (0, 1, 5)]
    output = capsys.readouterr().out
    assert "Status 200: FAILED.\nReply: status 200, reason none." in output
    assert "Live mode:" not in output and "Seconds to reply:" not in output
    assert "Checks failed: 1." in output


def test_open_repeated_live_field_skips_run_checks(setup_check, monkeypatch, capsys):
    """Two different switch values in one reply cannot establish which run checks to use."""
    _, process, replies = setup_check
    _open_site(monkeypatch, replies)
    process.live_replies[0] = subprocess.CompletedProcess([], 0, b'{"live":false,"live":true}\n200 1.2', b"")
    assert hosting.main() == 1
    assert process.call_count == 8
    output = capsys.readouterr().out
    assert "Run checks: skipped, because the status route failed." in output
    assert "Checks failed: 1." in output


@pytest.mark.parametrize("index", range(1, 6))
@pytest.mark.parametrize("on", [True, False])
def test_open_live_refusal_needs_the_reason_as_well_as_status(setup_check, monkeypatch, capsys, index, on):
    """An unrelated refusal with the same status must fail its check."""
    _, process, replies = setup_check
    _open_site(monkeypatch, replies)
    process.live_replies = _live_replies(on)
    status = int(process.live_replies[index].stdout.rsplit(b"\n", 1)[1].split()[0])
    process.live_replies[index] = _live_reply(status, {"reason": WRONG_CODE, "extra": ADDRESS_CODE})
    assert hosting.main() == 1
    output = capsys.readouterr().out
    assert f"Reply: status {status}, reason other." in output and "Checks failed: 1." in output
    assert WRONG_CODE not in output and ADDRESS_CODE not in output and GATEWAY not in output


@pytest.mark.parametrize("failure", [
    subprocess.CompletedProcess([], 7, b"", b"private-error"),
    subprocess.TimeoutExpired("curl", 35), OSError("private-error"),
])
@pytest.mark.parametrize("index", range(6))
def test_open_live_lost_connection_never_retries(setup_check, monkeypatch, capsys, failure, index):
    """A failed live request goes out once and the other applicable checks still run."""
    _, process, replies = setup_check
    _open_site(monkeypatch, replies)
    process.live_replies[index] = failure
    assert hosting.main() == 1
    assert process.call_count == (8 if index == 0 else 11)
    output = capsys.readouterr().out
    assert "Reply: status 0, reason none." in output
    assert "private-error" not in output and "Requests sent again: 0." in output and "Checks failed: 1." in output


def test_open_block_warning_prints_once_and_counts_only_refused_codes(setup_check, monkeypatch, capsys):
    """Two blocked guesses produce one warning, and only the earlier wrong code adds an attempt."""
    _, process, replies = setup_check
    _open_site(monkeypatch, replies)
    process.live_replies[3:5] = [_live_reply(429, {"reason": "too_many_attempts"})] * 2
    assert hosting.main() == 1
    output = capsys.readouterr().out
    assert output.count("The gateway has blocked your address. make live-blocks lists the block, and make live-unblock lifts it.") == 1
    assert "Failed attempts this check added for your address: 1." in output
    assert "Checks failed: 2." in output


@pytest.mark.parametrize("body,reason", [
    (b"not json", "none"), (b"\xff", "none"), (b'{"reason":null}', "other"),
    (b'{"reason":"private-token!"}', "other"), (b'{"reason":"' + b"a" * 41 + b'"}', "other"),
    (b'{"reason":"forbidden","extra":"' + b"a" * 4096 + b'"}', "none"),
    (b'{"reason":"forbidden","extra":NaN}', "none"),
])
def test_open_live_failure_only_prints_safe_reason(setup_check, monkeypatch, capsys, body, reason):
    """An unreadable, oversized or private reply cannot pass or print its body."""
    _, process, replies = setup_check
    _open_site(monkeypatch, replies)
    process.live_replies[5] = subprocess.CompletedProcess([], 0, body + b"\n403 1.2", b"")
    assert hosting.main() == 1
    output = capsys.readouterr().out
    assert f"Reply: status 403, reason {reason}." in output and "Checks failed: 1." in output
    assert "private-token" not in output and body.decode(errors="replace") not in output
