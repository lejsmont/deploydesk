"""Run Make command checks with blank model keys and confirmation disabled."""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]


def _make(target: str, *assignments: str, module_args: tuple[str, ...] = (),
          setup_code: str = "") -> subprocess.CompletedProcess[str]:
    """Run Make without model keys or confirmation; arguments select copies and setup_code installs test stubs."""

    environment = dict(os.environ, PYTHONPATH=f"{ROOT / 'src'}{os.pathsep}{ROOT}",
                       DEPLOYDESK_LLM_MODEL="test-answer-model", LLM_PROVIDER="anthropic",
                       LIVE_EVAL_INPUT_USD_PER_MTOK="3", LIVE_EVAL_OUTPUT_USD_PER_MTOK="15",
                       REVIEWER_MODEL="", LLM_API_KEY="", ANTHROPIC_API_KEY="")
    with TemporaryDirectory() as directory:
        launcher = Path(directory) / "command.py"
        # why: Subprocesses cannot inherit conftest's patched defaults; keep the real .env unread here too.
        launcher.write_text(
            "import runpy, sys\n"
            "from pathlib import Path\n"
            "from deploydesk.config import load_local_env\n"
            "load_local_env.__defaults__ = (Path(__file__).parent / '.env',)\n"
            f"sys.argv = sys.argv[2:] + {list(module_args)!r}\n" + setup_code +
            "runpy.run_module(sys.argv[0], run_name='__main__')\n"
        )
        return subprocess.run(
            ["make", "--no-print-directory", "-f", str(ROOT / "Makefile"), target,
             f"PYTHON={shlex.quote(sys.executable)} {shlex.quote(str(launcher))}", "CONFIRM=", "REJECT=", *assignments],
            cwd=ROOT, env=environment, capture_output=True, text=True, check=False, timeout=30,
        )
