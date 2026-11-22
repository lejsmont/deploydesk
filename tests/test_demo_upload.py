"""Check upload refusals and the process arguments without running Wrangler or reading .env."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("demo_upload", ROOT / "dev/demo-design/tools/upload.py")
assert SPEC is not None and SPEC.loader is not None
upload = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(upload)


@pytest.fixture
def setup_upload(tmp_path, monkeypatch):
    """Return a sample folder and a process stand-in; replace the local env loader."""
    root = tmp_path / "repo"
    folder = root / "page"
    folder.mkdir(parents=True)
    (folder / "index.html").write_text("A page.")
    binary = root / "wrangler"
    binary.touch()
    monkeypatch.setattr(upload, "ROOT", root)
    monkeypatch.setattr(upload, "WRANGLER", binary)
    monkeypatch.setattr(upload, "load_local_env", Mock())
    process = Mock(return_value=subprocess.CompletedProcess([], 0, "private-token private-account", ""))
    monkeypatch.setattr(upload.subprocess, "run", process)
    monkeypatch.setenv("DIR", str(folder))
    monkeypatch.delenv("CONFIRM", raising=False)
    return folder, process


@pytest.mark.parametrize("problem, expected", [
    ("unset", "DIR is missing"), ("missing", "isn't a folder"),
    ("file", "isn't a folder"), ("root", "top folder"), ("outside", "outside the repository"),
    ("env", "holds an .env file"), ("nested_env", "holds an .env file"),
    ("link", "symbolic link"), ("directory_link", "symbolic link"),
])
def test_upload_refuses_bad_folder(setup_upload, monkeypatch, capsys, tmp_path, problem, expected):
    """Each unsafe folder fails before any process runs and gives one repair instruction."""
    folder, process = setup_upload
    if problem == "unset":
        monkeypatch.delenv("DIR")
    elif problem == "missing":
        monkeypatch.setenv("DIR", str(folder / "missing"))
    elif problem == "file":
        monkeypatch.setenv("DIR", str(folder / "index.html"))
    elif problem == "root":
        monkeypatch.setenv("DIR", str(folder.parent))
    elif problem == "outside":
        monkeypatch.setenv("DIR", str(tmp_path))
    elif problem in {"env", "nested_env"}:
        target = folder if problem == "env" else folder / "nested"
        target.mkdir(exist_ok=True)
        (target / ".env.production").write_text("SECRET=private-token")
    elif problem == "link":
        (folder / "link").symlink_to(folder / "index.html")
    else:
        (folder / "linked-folder").symlink_to(tmp_path, target_is_directory=True)
    assert upload.main() == 1
    output = capsys.readouterr()
    assert len(output.err.splitlines()) == 1
    assert expected in output.err
    assert ";" in output.err
    process.assert_not_called()


@pytest.mark.parametrize("missing", ["CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "wrangler"])
def test_upload_confirmed_requires_credentials_and_install(setup_upload, monkeypatch, capsys, missing):
    """Only a confirmed upload requires the credentials and the pinned binary."""
    _, process = setup_upload
    monkeypatch.setenv("CONFIRM", "1")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "private-token")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "private-account")
    if missing == "wrangler":
        upload.WRANGLER.unlink()
    else:
        monkeypatch.setenv(missing, " ")
    assert upload.main() == 1
    output = capsys.readouterr().err
    assert len(output.splitlines()) == 1
    assert ("npm ci --prefix dev/demo-design/hosting" if missing == "wrangler" else missing) in output
    assert "private-token" not in output and "private-account" not in output
    process.assert_not_called()


@pytest.mark.parametrize("confirmation", [None, "1"], ids=["plan", "confirmed"])
@pytest.mark.parametrize("routing", [
    pytest.param({}, id="missing-routes"),
    pytest.param({"routes": []}, id="empty-routes"),
    pytest.param({"routes": ["deploydesk.dev/*", {"pattern": "other.example/*", "custom_domain": False}]},
                 id="no-custom-domain"),
    pytest.param({"routes": [{"pattern": "deploydesk.dev", "custom_domain": 1}]}, id="non-boolean-marker"),
    pytest.param({"routes": [{"custom_domain": True}]}, id="missing-pattern"),
    *(
        pytest.param({"routes": [{"pattern": pattern, "custom_domain": True}]}, id=part)
        for part, pattern in [
            ("scheme", "https://deploydesk.dev"), ("path", "deploydesk.dev/page"),
            ("port", "deploydesk.dev:443"), ("wildcard", "*.deploydesk.dev"),
        ]
    ),
    pytest.param({"routes": [
        {"pattern": "deploydesk.dev", "custom_domain": True},
        {"pattern": "other.example", "custom_domain": True},
    ]}, id="two-custom-domains"),
])
def test_upload_invalid_custom_domain_refuses_before_wrangler(
    setup_upload, monkeypatch, capsys, tmp_path, confirmation, routing,
):
    """An invalid config produces one repair line even when a deployment could run."""
    _, process = setup_upload
    config = tmp_path / "wrangler.json"
    config.write_text(json.dumps({"name": "deploydesk-demo", **routing}))
    monkeypatch.setattr(upload, "CONFIG", config)
    if confirmation is not None:
        monkeypatch.setenv("CONFIRM", confirmation)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "private-token")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "private-account")
    assert upload.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == (
        "Set exactly one Custom Domain in dev/demo-design/hosting/wrangler.json. "
        "Use only its hostname as the pattern.\n"
    )
    process.assert_not_called()


@pytest.mark.parametrize("confirmation", ["", "0", "true", "yes"])
def test_upload_without_confirmation_only_prints_plan(setup_upload, monkeypatch, capsys, tmp_path, confirmation):
    """The plan names the Custom Domain from the config and starts no process."""
    _, process = setup_upload
    upload.WRANGLER.unlink()
    monkeypatch.setenv("CONFIRM", confirmation)
    config = tmp_path / "wrangler.json"
    config.write_text(json.dumps({"name": "deploydesk-demo", "routes": [
        {"pattern": "site.example", "custom_domain": True}, "other.example/*",
    ]}))
    monkeypatch.setattr(upload, "CONFIG", config)
    assert upload.main() == 0
    assert capsys.readouterr().out == (
        "Worker: deploydesk-demo.\nDomain: site.example.\nFiles: 1.\n"
        "CONFIRM=1 deploys; run make demo-upload DIR=<folder> CONFIRM=1.\n"
    )
    process.assert_not_called()


@pytest.mark.parametrize("exit_code", [0, 7])
def test_upload_confirmed_passes_credentials_only_in_environment(setup_upload, monkeypatch, capsys, exit_code):
    """The selected folder and config reach the pinned process; credentials stay in its environment."""
    folder, process = setup_upload
    monkeypatch.setenv("CONFIRM", "1")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "private-token")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "private-account")
    process.return_value = subprocess.CompletedProcess([], exit_code, "Deploy details.\n", "Permission denied.\n")
    assert upload.main() == exit_code
    args = process.call_args.args[0]
    assert args == [str(upload.WRANGLER), "deploy", "--config", str(upload.CONFIG), "--assets", str(folder)]
    options = process.call_args.kwargs
    assert options["env"]["CLOUDFLARE_API_TOKEN"] == "private-token"
    assert options["env"]["CLOUDFLARE_ACCOUNT_ID"] == "private-account"
    assert options["env"]["WRANGLER_SEND_METRICS"] == "false"
    assert options["stdin"] == subprocess.DEVNULL
    output = str(capsys.readouterr())
    for private in ("private-token", "private-account"):
        assert private not in str(args) and private not in output


@pytest.mark.parametrize("stdout, stderr, expected", [
    ("Upload details.\n", "Missing permission.\n", "Upload details.\nMissing permission.\n"),
    ("Upload details.", "Missing permission.", "Upload details.\nMissing permission.\n"),
    ("", "Missing permission.\n", "Missing permission.\n"),
    ("", "", ""),
])
def test_upload_failure_prints_stdout_then_stderr(setup_upload, monkeypatch, capsys, stdout, stderr, expected):
    """A failed deployment shows both process streams in order before its final result."""
    _, process = setup_upload
    monkeypatch.setenv("CONFIRM", "1")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "private-token")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "private-account")
    process.return_value = subprocess.CompletedProcess([], 7, stdout, stderr)
    assert upload.main() == 7
    output = capsys.readouterr()
    assert output.out == "Worker: deploydesk-demo.\nDomain: deploydesk.dev.\nFiles: 1.\n" + expected + "Deploy: failed.\n"
    assert output.err == ""


def test_upload_success_prints_only_result_after_plan(setup_upload, monkeypatch, capsys):
    """A successful deployment suppresses Wrangler's stdout and stderr after printing the plan."""
    _, process = setup_upload
    monkeypatch.setenv("CONFIRM", "1")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "private-token")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "private-account")
    process.return_value = subprocess.CompletedProcess([], 0, "Upload details.\n", "Warning.\n")
    assert upload.main() == 0
    output = capsys.readouterr()
    assert output.out == "Worker: deploydesk-demo.\nDomain: deploydesk.dev.\nFiles: 1.\nDeploy: passed.\n"
    assert output.err == ""


def test_upload_start_error_is_safe(setup_upload, monkeypatch, capsys):
    """A missing executable reports its repair without exposing the process error."""
    _, process = setup_upload
    monkeypatch.setenv("CONFIRM", "1")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "private-token")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "private-account")
    process.side_effect = OSError("private-account")
    assert upload.main() == 1
    assert "npm ci --prefix dev/demo-design/hosting" in capsys.readouterr().err


def test_wrangler_config_and_lock_use_one_exact_version():
    """The static-only config exposes no version preview URLs or account details."""
    hosting = ROOT / "dev/demo-design/hosting"
    config = json.loads((hosting / "wrangler.json").read_text())
    assert config == {
        "name": "deploydesk-demo", "compatibility_date": "2026-10-23",
        "workers_dev": True, "preview_urls": False, "send_metrics": False,
        "routes": [{"pattern": "deploydesk.dev", "custom_domain": True}],
        "assets": {"directory": "../hosting-check"},
    }
    package = json.loads((hosting / "package.json").read_text())
    lock = json.loads((hosting / "package-lock.json").read_text())
    version = package["devDependencies"]["wrangler"]
    assert version == "4.153.0"
    assert version == lock["packages"][""]["devDependencies"]["wrangler"]
    assert version == lock["packages"]["node_modules/wrangler"]["version"]
    assert all(character.isdigit() or character == "." for character in version)


def test_make_demo_upload_prints_plan_without_reading_local_env(tmp_path):
    """Exercise the Make recipe with its real sample folder and an empty replacement env file."""
    bootstrap = tmp_path / "without_local_env.py"
    # why: A command test must never load the person's credentials from the repository's .env.
    bootstrap.write_text(
        "import runpy, sys\n"
        "from pathlib import Path\n"
        f"sys.path.insert(0, {str(ROOT / 'src')!r})\n"
        "from deploydesk.config import load_local_env\n"
        f"load_local_env.__defaults__ = (Path({str(tmp_path / 'no-env')!r}),)\n"
        "runpy.run_path(sys.argv[1], run_name='__main__')\n"
    )
    environment = dict(os.environ)
    environment.pop("CONFIRM", None)
    result = subprocess.run(
        ["make", "--no-print-directory", "demo-upload", "DIR=dev/demo-design/hosting-check",
         f"PYTHON={sys.executable} {bootstrap}", "CONFIRM="],
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == (
        "Worker: deploydesk-demo.\nDomain: deploydesk.dev.\nFiles: 9.\n"
        "CONFIRM=1 deploys; run make demo-upload DIR=<folder> CONFIRM=1.\n"
    )
    assert result.stderr == ""
