"""Keep test modules independent by checking imports in all test files."""

from pathlib import Path

import pytest

from tests.import_helpers import _imported_module_names


def _test_imports(source: str) -> set[str]:
    return {name for name in _imported_module_names(source)
            if name.startswith(("tests.", "prompt_loop.tests.", "."))
            and any(part.startswith("test_") for part in name.split("."))}


def test_no_test_module_imports():
    """Check every test and helper, including imports inside functions."""
    root = Path(__file__).resolve().parents[1]
    offenders = []
    for folder in (root / "tests", root / "prompt_loop/tests"):
        for path in folder.rglob("*.py"):
            for name in sorted(_test_imports(path.read_text())):
                offenders.append(f"{path.relative_to(root)}: {name}")
    assert not offenders, "\n".join(offenders)


@pytest.mark.parametrize("source", [
    "from tests.test_answer import helper", "from tests import test_answer",
    "import prompt_loop.tests.test_review", "from tests.gateway.test_store import helper", "from .test_result import helper",
    "def test_example():\n    from . import test_result",
])
def test_test_module_import_check_finds_planted_import(source):
    """An import of another test module must appear in the check's findings."""
    assert _test_imports(source)
