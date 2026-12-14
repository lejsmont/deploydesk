"""Prepare the site and Worker upload. Only CONFIRM=1 lets the pinned Wrangler deploy it.

Credentials come from the usual local env loader and reach Wrangler through its environment.
Failed deployments print Wrangler's stdout, then stderr, to explain what went wrong.
Successful deployments print only the result after the upload plan.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from deploydesk.config import load_local_env
from deploydesk.offline.demo_data import compare_demo_data

ROOT = Path(__file__).resolve().parents[3]
HOSTING = ROOT / "dev/demo-design/hosting"
CONFIG = HOSTING / "wrangler.json"
WRANGLER = HOSTING / "node_modules/.bin/wrangler"
# why: Both commands need a hostname that cannot include URL parts or a wildcard.
DOMAIN_NAME = re.compile(
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",
    re.IGNORECASE | re.ASCII,
)


def custom_domain(config: object) -> str:
    """Return the only Custom Domain in the Wrangler config for the plan and hosting check.

    Raises ValueError if the config lacks one route marked as a Custom Domain with a hostname.
    """
    message = (
        "Set exactly one Custom Domain in dev/demo-design/hosting/wrangler.json. "
        "Use only its hostname as the pattern."
    )
    routes = config.get("routes") if isinstance(config, dict) else None
    if not isinstance(routes, list):
        raise ValueError(message)
    patterns = [
        route.get("pattern") for route in routes
        if isinstance(route, dict) and route.get("custom_domain") is True
    ]
    pattern = patterns[0] if len(patterns) == 1 else None
    if not isinstance(pattern, str) or not DOMAIN_NAME.fullmatch(pattern):
        raise ValueError(message)
    return pattern


def _worker_script(config: object) -> Path:
    message = "Set main in dev/demo-design/hosting/wrangler.json to a file in dev/demo-design/hosting/."
    main = config.get("main") if isinstance(config, dict) else None
    if not isinstance(main, str) or not main.strip() or Path(main).is_absolute():
        raise ValueError(message)
    try:
        hosting = HOSTING.resolve()
        script = (hosting / main).resolve(strict=True)
        # why: A relative path or symbolic link can still point outside the hosting folder.
        if script.is_relative_to(hosting) and script.is_file():
            return HOSTING / script.relative_to(hosting)
    except (OSError, RuntimeError, ValueError):
        raise ValueError(message) from None
    raise ValueError(message)


def _upload_files(folder: Path) -> list[Path]:
    if folder.is_symlink():
        raise ValueError("site/ is a symbolic link. Restore the site's folder.")
    if not folder.is_dir():
        raise ValueError("site/ isn't a folder. Restore the site's folder.")
    files = []
    for path in sorted(folder.rglob("*")):
        if path.name.startswith(".env"):
            raise ValueError("site/ holds an .env file. Remove it from the upload folder.")
        # why: A link can hide files outside the checked folder, including credentials.
        if path.is_symlink():
            raise ValueError("site/ holds a symbolic link. Copy the intended files into site/.")
        if path.is_file():
            files.append(path)
    return files


def _git_output(args: list[str], reason: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, check=True, timeout=1,
        )
    except (subprocess.SubprocessError, OSError) as exc:
        raise ValueError(reason) from exc
    return os.fsdecode(result.stdout)


def _clean_commit(files: list[Path]) -> str:
    # why: the same Git status as make demo-record, so staged and untracked changes count. Unlike
    # a recording, an upload skips no file: the recordings and their run log must be committed too.
    if _git_output(
        ["status", "--porcelain", "-z", "--untracked-files=all"],
        "Could not check the checkout for changes.",
    ):
        raise ValueError("Commit the checkout's changes before uploading.")
    # why: Git status skips ignored files, but Wrangler could still upload them.
    tracked = set(_git_output(
        ["ls-files", "-z", "--", "site/"], "Could not read the tracked site files.",
    ).split("\0"))
    if any(file.relative_to(ROOT).as_posix() not in tracked for file in files):
        raise ValueError("site/ holds a file Git doesn't track. Remove it or commit it before uploading.")
    reason = "Could not read a commit for this checkout."
    commit = _git_output(["rev-parse", "HEAD"], reason).strip()
    if not commit:
        raise ValueError(reason)
    return commit


def main() -> int:
    """Print the upload plan and return 0, or deploy with CONFIRM=1 and return Wrangler's code.

    The plan names the Worker's Custom Domain, script and commit. Setup errors return 1.
    Only Git runs without confirmation. A failed deployment prints Wrangler's stdout and stderr,
    then "Deploy: failed.". A successful deployment prints only "Deploy: passed." after the plan.
    """
    try:
        if os.environ.get("DIR"):
            raise ValueError("demo-upload always uses site/. Remove DIR from the command.")
        folder = ROOT / "site"
        files = _upload_files(folder)
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
        domain = custom_domain(config)
        script = _worker_script(config)
        commit = _clean_commit(files)
        if stale := compare_demo_data(folder / "data"):
            names = "\n".join(f"Stale site data: site/data/{name}." for name in stale)
            raise ValueError(f"{names}\nRun make demo-data and commit its output before uploading.")
        confirmed = os.environ.get("CONFIRM") == "1"
        if confirmed:
            load_local_env()
            for name in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"):
                if not os.environ.get(name, "").strip():
                    raise ValueError(f"{name} is missing; set it in .env and run make demo-upload again.")
            if not WRANGLER.is_file():
                raise ValueError(
                    "Wrangler isn't installed; run npm ci --prefix dev/demo-design/hosting."
                )
    except json.JSONDecodeError:
        print("The Wrangler config isn't JSON; restore hosting/wrangler.json.", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except OSError:
        # why: Paths and OS error messages can contain private folder names.
        print("Upload setup can't be read. Check site/ and the hosting files.", file=sys.stderr)
        return 1
    print(f"Worker: {config['name']}.")
    print(f"Domain: {domain}.")
    print(f"Commit: {commit}.")
    print(f"Files: {len(files)}.")
    print(f"Script: {script.relative_to(ROOT).as_posix()}.")
    if not confirmed:
        print("To deploy, run make demo-upload CONFIRM=1.")
        return 0
    environment = dict(os.environ, WRANGLER_SEND_METRICS="false")
    try:
        result = subprocess.run(
            [str(WRANGLER), "deploy", "--config", str(CONFIG), "--assets", str(folder)],
            env=environment, cwd=HOSTING, stdin=subprocess.DEVNULL,
            capture_output=True, text=True, check=False,
        )
    except OSError:
        print("Wrangler couldn't start; run npm ci --prefix dev/demo-design/hosting.", file=sys.stderr)
        return 1
    if result.returncode:
        for output in (result.stdout, result.stderr):
            if output:
                print(output, end="" if output.endswith("\n") else "\n")
        print("Deploy: failed.")
    else:
        print("Deploy: passed.")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
