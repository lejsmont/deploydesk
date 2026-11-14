"""Prepare a static folder upload; only CONFIRM=1 lets the pinned Wrangler deploy it.

Credentials come from the usual local env loader and reach Wrangler through its environment.
Failed deployments print Wrangler's stdout, then stderr, to explain what went wrong.
Successful deployments print only the result after the upload plan.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from deploydesk.config import load_local_env

ROOT = Path(__file__).resolve().parents[3]
HOSTING = ROOT / "dev/demo-design/hosting"
CONFIG = HOSTING / "wrangler.json"
WRANGLER = HOSTING / "node_modules/.bin/wrangler"


def upload_files(raw: str) -> tuple[Path, list[Path]]:
    """Return the folder and its files; refuse unsafe folders with a repair instruction.

    Raises ValueError for a missing folder, the repository root, a folder outside it,
    an env file, or a symbolic link. Files are returned in path order.
    """
    if not raw.strip():
        raise ValueError("DIR is missing; run make demo-upload DIR=<folder>.")
    folder = Path(raw).resolve()
    if not folder.is_dir():
        raise ValueError("DIR isn't a folder; set DIR to an existing folder.")
    if folder == ROOT:
        raise ValueError("DIR is the repository's top folder; choose only the files to upload.")
    if not folder.is_relative_to(ROOT):
        raise ValueError("DIR is outside the repository; choose a folder inside the repository.")
    files = []
    for path in sorted(folder.rglob("*")):
        if path.name.startswith(".env"):
            raise ValueError("DIR holds an .env file; remove it from the upload folder.")
        # why: A link can hide files outside the checked folder, including credentials.
        if path.is_symlink():
            raise ValueError("DIR holds a symbolic link; copy the intended files into DIR instead.")
        if path.is_file():
            files.append(path)
    return folder, files


def main() -> int:
    """Print the upload plan and return 0, or deploy with CONFIRM=1 and return Wrangler's code.

    Expected setup errors print one repair instruction and return 1. No process runs
    without confirmation. A failed deployment prints Wrangler's stdout, then stderr, then
    "Deploy: failed.". A successful deployment prints only "Deploy: passed." after the plan.
    """
    try:
        load_local_env()
        folder, files = upload_files(os.environ.get("DIR", ""))
        confirmed = os.environ.get("CONFIRM") == "1"
        if confirmed:
            for name in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"):
                if not os.environ.get(name, "").strip():
                    raise ValueError(f"{name} is missing; set it in .env and run make demo-upload again.")
            if not WRANGLER.is_file():
                raise ValueError(
                    "Wrangler isn't installed; run npm ci --prefix dev/demo-design/hosting."
                )
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        print("The Wrangler config isn't JSON; restore hosting/wrangler.json.", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except OSError:
        # why: Paths and OS error messages can contain private folder names.
        print("Upload setup can't be read; check DIR and the hosting files.", file=sys.stderr)
        return 1
    print(f"Worker: {config['name']}.")
    print(f"Files: {len(files)}.")
    if not confirmed:
        print("CONFIRM=1 deploys; run make demo-upload DIR=<folder> CONFIRM=1.")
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
