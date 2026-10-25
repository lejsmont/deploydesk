"""Repository checks for model-produced text placed in prompts.

The source scan recognizes model output by the names in ``MODEL_OUTPUT_NAMES``.
Code that renames model output before inserting it must add that local name.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# why: An exact inventory makes every new prompt builder update this safety review.
PROMPT_BUILDERS = {
    ("improvement_loop/judge.py", "_meaning_prompt"),
    ("prompt_loop/propose.py", "_build_prompt"),
    ("prompt_loop/propose.py", "_retry_prompt"),
    ("src/deploydesk/answer.py", "_build_prompt"),
    ("src/deploydesk/answer.py", "_build_revise_prompt"),
    ("src/deploydesk/answer.py", "_retry_prompt"),
    ("src/deploydesk/offline/chunk_summaries.py", "_summary_prompt"),
    ("src/deploydesk/offline/judge.py", "_build_prompt"),
    ("src/deploydesk/offline/judge.py", "_retry_prompt"),
    ("src/deploydesk/reviewer.py", "_build_prompt"),
}
# why: Include the planned review fields now so later draft and critique prompts cannot bypass the scan.
MODEL_OUTPUT_NAMES = {
    "answer_text",
    "critique",
    "draft",
    "model_output",
    "raw_response",
    "response",
    "review_critique",
}
# why: Prepared answer sections still use the helper; ordinary template fields use the renderer.
ESCAPE_HELPERS = {"_escape_prompt_boundaries", "escape_prompt_boundaries"}


def _production_python_files() -> list[Path]:
    """Return Python modules that can build prompts for application model calls."""

    roots = (PROJECT_ROOT / "src" / "deploydesk", PROJECT_ROOT / "improvement_loop", PROJECT_ROOT / "prompt_loop")
    return sorted(
        path
        for root in roots
        for path in root.rglob("*.py")
        if "tests" not in path.relative_to(root).parts
    )


def _prompt_functions(path: Path) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    """Return functions whose name and return annotation identify a prompt builder.

    Args:
        path: Python source file to inspect.

    Returns:
        Annotated functions whose names end in ``_prompt``.
    """

    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and node.name.endswith("_prompt")
        # why: The shared renderer is not a model-call builder; callers still get scanned.
        and not (path.name == "prompting.py" and node.name == "render_prompt")
        and node.returns is not None
        and ast.unparse(node.returns) == "str"
    ]


def _model_output_references(
    function: ast.FunctionDef | ast.AsyncFunctionDef,
) -> list[ast.Name | ast.Attribute]:
    """Return names and attributes the function reads that identify model-produced text."""

    return [
        node
        for node in ast.walk(function)
        if (
            isinstance(node, ast.Name)
            and isinstance(node.ctx, ast.Load)
            and node.id in MODEL_OUTPUT_NAMES
        )
        or (
            isinstance(node, ast.Attribute)
            and isinstance(node.ctx, ast.Load)
            and node.attr in MODEL_OUTPUT_NAMES
        )
    ]


def _unsafe_model_output_references(
    function: ast.FunctionDef | ast.AsyncFunctionDef,
) -> list[ast.Name | ast.Attribute]:
    """Return model-output reads outside an escape helper or ordinary template field."""

    parents = {
        child: parent
        for parent in ast.walk(function)
        for child in ast.iter_child_nodes(parent)
    }
    unsafe: list[ast.Name | ast.Attribute] = []
    for reference in _model_output_references(function):
        ancestor = parents.get(reference)
        # why: The renderer escapes ordinary fields, while TrustedPromptText skips it.
        while ancestor is not None:
            if (
                isinstance(ancestor, ast.Call)
                and isinstance(ancestor.func, ast.Name)
                and (ancestor.func.id in ESCAPE_HELPERS
                     or _ordinary_renderer_field(reference, ancestor))
            ):
                break
            ancestor = parents.get(ancestor)
        else:
            unsafe.append(reference)
    return unsafe


def _ordinary_renderer_field(
    reference: ast.Name | ast.Attribute, call: ast.Call,
) -> bool:
    """Check whether a model reply enters a renderer's escaping values dictionary."""

    if not isinstance(call.func, ast.Name) or call.func.id != "render_prompt":
        return False
    values = call.args[1] if len(call.args) > 1 else next(
        (keyword.value for keyword in call.keywords if keyword.arg == "values"), None
    )
    return isinstance(values, ast.Dict) and any(
        value is not None and reference in ast.walk(value) for value in values.values
    )


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            "def _concat_prompt(raw_response: str) -> str:\n"
            "    return 'Previous: ' + raw_response\n",
            True,
        ),
        (
            "def _format_prompt(raw_response: str) -> str:\n"
            "    return 'Previous: {}'.format(raw_response)\n",
            True,
        ),
        (
            "async def _async_prompt(raw_response: str) -> str:\n"
            "    return f'Previous: {raw_response}'\n",
            True,
        ),
        (
            # why: Mypy rejects untyped functions in both scanned packages during CI.
            "def _unannotated_prompt(raw_response):\n"
            "    return f'Previous: {raw_response}'\n",
            False,
        ),
        (
            "def _control_prompt(raw_response: str) -> str:\n"
            "    return f'Previous: {raw_response}'\n",
            True,
        ),
    ],
    ids=["concatenation", "format", "async", "unannotated", "control"],
)
def test_prompt_function_discovery_covers_supported_builder_shapes(
    tmp_path: Path,
    source: str,
    expected: bool,
) -> None:
    """Assert discovery covers supported builders and rejects the mypy-blocked shape.

    Args:
        tmp_path: Pytest-managed directory for one source module.
        source: Complete source for one prompt-function shape.
        expected: Whether the annotated prompt-function rule should select it.
    """

    module_path = tmp_path / "prompt_shapes.py"
    module_path.write_text(source, encoding="utf-8")

    assert bool(_prompt_functions(module_path)) is expected


@pytest.mark.parametrize(
    ("expression", "expected_unsafe"),
    [
        ("'Previous: ' + raw_response", True),
        ("'Previous: {}'.format(raw_response)", True),
        ("'Previous: %s' % raw_response", True),
        (
            "f'Previous: {_escape_prompt_boundaries(raw_response)}' + raw_response",
            True,
        ),
        ("f'Previous: {raw_response}'", True),
        ("f'Previous: {_escape_prompt_boundaries(raw_response)}'", False),
        ("_escape_prompt_boundaries(draft.text)", False),
        ("_escape_prompt_boundaries(response.content)", False),
        ("_escape_prompt_boundaries(raw_response.strip())", False),
        ("_escape(raw_response)", True),
        ("escape_prompt_boundaries(value=raw_response, markers=())", False),
        ("render_prompt('answer_repair', {'raw_response': raw_response})", False),
        ("render_prompt('answer_repair', values={'raw_response': raw_response})", False),
        (
            "render_prompt('answer_repair', {}, trusted={'prompt': TrustedPromptText('prompt', raw_response)})",
            True,
        ),
        ("summarize(raw_response)", True),
    ],
    ids=[
        "concatenation", "format", "percent", "escaped-plus-raw", "f-string", "escaped",
        "draft-attribute", "response-attribute", "strip", "retired-escape", "keyword",
        "ordinary-render", "keyword-render", "trusted-render", "non-escape-call",
    ],
)
def test_model_output_reference_check_rejects_every_unescaped_use(
    tmp_path: Path,
    expression: str,
    expected_unsafe: bool,
) -> None:
    """Assert string syntax cannot hide a raw model-output reference.

    Args:
        tmp_path: Pytest-managed directory for one source module.
        expression: Return expression for one prompt-builder variant.
        expected_unsafe: Whether the expression contains any unescaped model output.
    """

    module_path = tmp_path / "prompt_references.py"
    module_path.write_text(
        "def _variant_prompt(raw_response: str) -> str:\n"
        f"    return {expression}\n",
        encoding="utf-8",
    )
    function = _prompt_functions(module_path)[0]

    assert bool(_unsafe_model_output_references(function)) is expected_unsafe


def test_prompt_builders_escape_every_model_output_reference() -> None:
    """List every prompt builder and reject each unescaped model-output reference."""

    builders: set[tuple[str, str]] = set()
    model_output_references: set[tuple[str, str, str]] = set()
    unsafe_references: set[tuple[str, str, str]] = set()

    for path in _production_python_files():
        relative_path = str(path.relative_to(PROJECT_ROOT))
        for function in _prompt_functions(path):
            builders.add((relative_path, function.name))
            for reference in _model_output_references(function):
                model_output_references.add(
                    (relative_path, function.name, ast.unparse(reference))
                )
            for reference in _unsafe_model_output_references(function):
                unsafe_references.add((relative_path, function.name, ast.unparse(reference)))

    assert builders == PROMPT_BUILDERS
    assert model_output_references == {
        ("improvement_loop/judge.py", "_meaning_prompt", "source_result.answer_text"),
        ("prompt_loop/propose.py", "_retry_prompt", "raw_response"),
        ("src/deploydesk/answer.py", "_build_revise_prompt", "draft"),
        ("src/deploydesk/answer.py", "_build_revise_prompt", "critique"),
        ("src/deploydesk/answer.py", "_retry_prompt", "raw_response"),
        ("src/deploydesk/offline/judge.py", "_build_prompt", "source_result.answer_text"),
        ("src/deploydesk/offline/judge.py", "_retry_prompt", "raw_response"),
        ("src/deploydesk/reviewer.py", "_build_prompt", "draft"),
    }
    assert unsafe_references == set()


def test_source_scan_rejects_trusted_model_reply_in_remaining_builder(tmp_path: Path) -> None:
    """Wrapping a repair reply as trusted fails the source scan."""

    module = tmp_path / "answer.py"
    module.write_text(
        "def _retry_prompt(raw_response: str) -> str:\n"
        "    return render_prompt('answer_repair', {}, "
        "trusted={'prompt': TrustedPromptText('prompt', raw_response)})\n",
        encoding="utf-8",
    )
    function = _prompt_functions(module)[0]
    assert [ast.unparse(ref) for ref in _unsafe_model_output_references(function)] == [
        "raw_response"
    ]
