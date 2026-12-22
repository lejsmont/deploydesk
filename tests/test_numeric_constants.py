"""Check each numeric constant's rationale names something to recheck.

This test cannot judge the meaning of the rationale. It checks for a why: comment and words
that name a check or measurement to repeat before the constant changes.
"""

import ast
import re
from io import StringIO
from pathlib import Path
from tokenize import COMMENT, generate_tokens

RECHECK = re.compile(r"\b(re-?measure|measur|re-?check\b|check\b|re-?count|re-?calculat|re-?assess|revisit|re-?run|review|again\b)", re.IGNORECASE)


def _numeric_assignments(source: str) -> list[ast.Assign | ast.AnnAssign]:
    assignments = []
    for node in ast.parse(source).body:
        if not isinstance(node, ast.Assign | ast.AnnAssign):
            continue
        value = node.value
        if isinstance(value, ast.UnaryOp) and isinstance(value.op, ast.USub | ast.UAdd):
            value = value.operand
        if isinstance(value, ast.Constant) and type(value.value) in (int, float):
            assignments.append(node)
    return assignments


def _missing_rationales(source: str) -> list[int]:
    lines = source.splitlines()
    comments = {token.start[0]: token.string for token in generate_tokens(StringIO(source).readline)
                if token.type == COMMENT}
    failures = []
    previous_end = 0
    above = ""
    for constant in _numeric_assignments(source):
        if constant.lineno != previous_end + 1 or previous_end == 0:
            preceding = constant.lineno - 1
            shared = []
            while preceding and lines[preceding - 1].lstrip().startswith("#"):
                shared.insert(0, comments[preceding])
                preceding -= 1
            above = "\n".join(shared)
        text = above + "\n" + comments.get(constant.end_lineno, "")
        start = text.find("why:")
        if start < 0 or RECHECK.search(text[start:]) is None:
            failures.append(constant.lineno)
        previous_end = constant.end_lineno
    return failures


def test_numeric_constants_name_what_to_recheck():
    """Report each constant with a missing or incomplete rationale by path and line."""
    root = Path(__file__).resolve().parents[1]
    failures = [f"{path.relative_to(root)}:{line}" for path in sorted((root / "src").rglob("*.py"))
                for line in _missing_rationales(path.read_text())]
    assert not failures, "\n".join(failures)


def test_numeric_constant_check_handles_runs_and_inline_comments():
    """Recognize signed literals and consecutive assignments, excluding booleans and local variables."""
    source = "# why: Recheck counts.\nA = 1\nB: float = -2.0\n# another comment\nC = +3\nD = 4 # why: Measure delays.\nE = True\nF = 5\n# why: Keeps requests short.\nG = 6\ndef f():\n    H = 7\n"
    assert _missing_rationales(source) == [5, 8, 10]
