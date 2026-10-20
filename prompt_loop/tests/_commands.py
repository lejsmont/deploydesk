"""Run Make command checks with blank model keys and confirmation disabled."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _make(target: str, *assignments: str) -> subprocess.CompletedProcess[str]:
    """Run a refusal through Make with blank keys and confirmation disabled."""

    environment = dict(os.environ, PYTHONPATH=f"{ROOT / 'src'}{os.pathsep}{ROOT}",
                       DEPLOYDESK_LLM_MODEL="test-answer-model", LLM_PROVIDER="anthropic",
                       LIVE_EVAL_INPUT_USD_PER_MTOK="3", LIVE_EVAL_OUTPUT_USD_PER_MTOK="15",
                       REVIEWER_MODEL="", LLM_API_KEY="", ANTHROPIC_API_KEY="")
    return subprocess.run(
        ["make", "--no-print-directory", "-f", str(ROOT / "Makefile"), target,
         f"PYTHON={sys.executable}", "CONFIRM=", *assignments],
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False, timeout=30,
    )
