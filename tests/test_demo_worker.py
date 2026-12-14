"""Run the tests of the site's Worker script in Node, with no Wrangler and no Cloudflare account."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKER_TEST = ROOT / "dev/demo-design/hosting/worker.test.mjs"


def _run_node_tests(test_file: Path) -> None:
    try:
        result = subprocess.run(
            ["node", "--test", "--test-reporter=tap", str(test_file)],
            cwd=ROOT, capture_output=True, text=True, check=False, timeout=30,
        )
    except FileNotFoundError:
        pytest.fail("Install Node 22.12 or newer to run the demo Worker tests.", pytrace=False)
    except subprocess.TimeoutExpired as exc:
        pytest.fail(f"The demo Worker tests timed out.\nStdout: {exc.stdout!r}\nStderr: {exc.stderr!r}", pytrace=False)
    output = f"{result.stdout}\n{result.stderr}"
    assert result.returncode == 0, output
    # why: Node reports an empty file as one passing test named after the file itself.
    cases = re.findall(r"^ *ok [0-9]+ - (.+)$", result.stdout, re.MULTILINE)
    ran = re.search(r"^# pass [1-9][0-9]*$", result.stdout, re.MULTILINE)
    assert ran and any(case != str(test_file) for case in cases), f"No demo Worker test passed.\n{output}"


def test_demo_worker_with_node() -> None:
    """Run the Worker script's tests, and show all of Node's output if one fails."""

    _run_node_tests(WORKER_TEST)


def test_demo_worker_runner_refuses_an_empty_script(tmp_path: Path) -> None:
    """A file with no tests fails, although Node counts the file itself as one passing test."""

    empty = tmp_path / "empty.test.mjs"
    empty.touch()
    with pytest.raises(AssertionError, match="No demo Worker test passed"):
        _run_node_tests(empty)
