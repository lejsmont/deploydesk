"""Estimate a reading test's cost, or save its reply after a person confirms the call.

Only passage.md and questions.md are read from the selected folder. The working writing
skill supplies the prompt. The command never reads the person's correct answers.
"""

from __future__ import annotations

import logging
import math
import os
import re
from datetime import UTC, datetime
from pathlib import Path

from deploydesk.config import _configured_optional_text, _configured_positive_float, load_local_env
from deploydesk.llm import AnthropicLLMClient

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = "claude-haiku-5-5"
# why: Allow room for an explanation, difficult sentences, and five short replies.
# Re-measure reply lengths and cut-off replies after the first paid reading tests.
MAX_OUTPUT_TOKENS = 4096
# why: The proposer estimate uses three characters per token. Re-measure on reading-test prompts.
CHARS_PER_TOKEN = 3
MARKERS = ("<passage>", "</passage>", "<questions>", "</questions>")
logger = logging.getLogger(__name__)


def _read_input(folder: Path, name: str) -> str:
    """Read one nonempty UTF-8 input; raise ValueError for a link, blank text, or a marker."""

    path = folder / name
    # why: A link could point at answers.md or another file the test reader must never see.
    if path.is_symlink():
        raise ValueError(f"Input must not be a symbolic link: {path}")
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(f"Input is empty: {path}")
    if any(marker in text for marker in MARKERS):
        raise ValueError(f"Input contains a prompt marker: {path}")
    return text


def _prepare_prompt() -> tuple[Path, str]:
    """Read the selected inputs and skill prompt; raise ValueError when either is unusable."""

    name = os.environ.get("TEST", "")
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", name) or ".." in name:
        raise ValueError("TEST must be a plain folder name with no slash and no '..'.")
    folder = ROOT / "dev" / "reader-tests" / name
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError(f"Test folder is missing or is a symbolic link: {folder}")
    passage = _read_input(folder, "passage.md")
    questions = _read_input(folder, "questions.md")
    skill = (ROOT / "dev" / "skills" / "write-for-readers.md").read_text(encoding="utf-8")
    section = re.search(r"^## 5\..*?(?=^## |\Z)", skill, re.MULTILINE | re.DOTALL)
    block = re.search(
        r"^Test-reader prompt:\s*\n```text\n(.*?)^```[ \t]*$",
        section.group() if section else "", re.MULTILINE | re.DOTALL,
    )
    if block is None or any(item not in block.group(1) for item in ("{passage}", "{questions}")):
        raise ValueError("The skill's Test-reader prompt needs a text block and both placeholders.")
    # why: One replacement pass preserves placeholder-shaped text inside either input.
    prompt = re.sub(r"\{(passage|questions)\}",
                    lambda match: {"passage": passage, "questions": questions}[match[1]], block[1])
    return folder / "reply.md", prompt


def _estimate(prompt: str, model: str, input_price: float, output_price: float) -> None:
    """Print an approximate single-call cost using the full reply allowance."""

    cost = (len(prompt) / CHARS_PER_TOKEN * input_price + MAX_OUTPUT_TOKENS * output_price) / 1_000_000
    print(f"Estimated cost: about ${math.ceil(cost * 10_000) / 10_000:.4f}; anthropic/{model}.")
    print(f"Estimate assumptions: characters per input token: {CHARS_PER_TOKEN}; "
          f"output token limit: {MAX_OUTPUT_TOKENS}.")
    print(f"Prices in USD per million tokens: input: {input_price:g}; output: {output_price:g}.")


def main() -> int:
    """Return 0 after an estimate or saved reply; print one refusal line and return 1 on error.

    TEST selects the folder. Only CONFIRM=1 builds a client or calls the model. Settings
    and input errors are reported before the estimate. Provider errors never print reply text.
    """

    try:
        path, prompt = _prepare_prompt()
        load_local_env()
        model = _configured_optional_text("READER_TEST_MODEL") or DEFAULT_MODEL
        api_key = (_configured_optional_text("READER_TEST_API_KEY")
                   or _configured_optional_text("ANTHROPIC_API_KEY"))
        if api_key is None:
            raise ValueError("READER_TEST_API_KEY or ANTHROPIC_API_KEY is required.")
        input_price = _configured_positive_float("READER_TEST_INPUT_USD_PER_MTOK")
        output_price = _configured_positive_float("READER_TEST_OUTPUT_USD_PER_MTOK")
        _estimate(prompt, model, input_price, output_price)
    except (ValueError, OSError, ArithmeticError) as exc:
        print(str(exc).replace("\n", " "))
        return 1
    if os.environ.get("CONFIRM") != "1":
        print("No call was made. Run with CONFIRM=1 to call the model.")
        return 0
    try:
        client = AnthropicLLMClient(model=model, api_key=api_key,
                                    max_output_tokens=MAX_OUTPUT_TOKENS, require_finished_reply=True)
        reply = client.generate(prompt)
        usage = client.usage
    except Exception as exc:
        logger.warning("reader_test_provider_error", extra={"error_type": type(exc).__name__})
        print(f"Reader test provider error: {type(exc).__name__}.")
        return 1
    try:
        # why: Refuse a link before writing, so replacing a reply cannot overwrite another file.
        if path.is_symlink():
            raise ValueError(f"Reply must not be a symbolic link: {path}")
        replaced = path.exists()
        path.write_text(reply, encoding="utf-8")
    except (ValueError, OSError) as exc:
        print(str(exc).replace("\n", " "))
        return 1
    cost = (usage.input_tokens * input_price + usage.output_tokens * output_price) / 1_000_000
    print(f"Model: {model}")
    print(f"Date: {datetime.now(UTC).isoformat()}")
    print(f"Input tokens: {usage.input_tokens}")
    print(f"Output tokens: {usage.output_tokens}")
    print(f"Cost: ${cost:.6f}")
    print(f"Reply: {path}")
    if replaced:
        print("Replaced the earlier reply.")
    logger.info("reader_test_reply_saved", extra={"reply_path": str(path), "replaced": replaced,
                                                "model": model, "input_tokens": usage.input_tokens,
                                                "output_tokens": usage.output_tokens, "cost_usd": cost})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
