"""Report the local settings needed to improve prompts without making paid calls."""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable

from deploydesk.config import (
    _configured_provider,
    configured_answerer_llm_provider,
    configured_api_key,
    configured_judge_api_key,
    configured_judge_input_cost_per_mtok,
    configured_judge_model,
    configured_judge_output_cost_per_mtok,
    configured_live_eval_input_cost_per_mtok,
    configured_live_eval_output_cost_per_mtok,
    configured_llm_api_key,
    configured_llm_model,
    load_local_env,
)
from prompt_loop.settings import (
    configured_loop_service_url,
    configured_proposer_api_key,
    configured_proposer_input_cost_per_mtok,
    configured_proposer_model,
    configured_proposer_output_cost_per_mtok,
    configured_proposer_provider,
)

# why: Adding a required setting changes which setups can run the loop and needs a reviewed edit.
REQUIRED_SETTINGS = (
    ("LLM_PROVIDER", configured_answerer_llm_provider, "provider for the answer model", "loop-answer, loop-retest"),
    ("DEPLOYDESK_LLM_MODEL", configured_llm_model, "answer model name", "loop-answer, loop-retest"),
    ("LLM_API_KEY", lambda: configured_llm_api_key(provider=configured_answerer_llm_provider()), "key for the answer model", "loop-answer, loop-retest"),
    ("LIVE_EVAL_INPUT_USD_PER_MTOK", configured_live_eval_input_cost_per_mtok, "answer model price per million input tokens", "loop-answer, loop-retest"),
    ("LIVE_EVAL_OUTPUT_USD_PER_MTOK", configured_live_eval_output_cost_per_mtok, "answer model price per million output tokens", "loop-answer, loop-retest"),
    ("JUDGE_PROVIDER", lambda: _configured_provider("JUDGE_PROVIDER"), "provider for the judge", "loop-judge, loop-retest"),
    ("JUDGE_MODEL", configured_judge_model, "judge model name", "loop-judge, loop-retest"),
    ("JUDGE_API_KEY", configured_judge_api_key, "key for the judge", "loop-judge, loop-retest"),
    ("JUDGE_INPUT_USD_PER_MTOK", configured_judge_input_cost_per_mtok, "judge price per million input tokens", "loop-judge, loop-retest"),
    ("JUDGE_OUTPUT_USD_PER_MTOK", configured_judge_output_cost_per_mtok, "judge price per million output tokens", "loop-judge, loop-retest"),
    ("PROPOSER_PROVIDER", configured_proposer_provider, "provider for the model that suggests prompt edits", "loop-propose"),
    ("PROPOSER_MODEL", configured_proposer_model, "name of the model that suggests prompt edits", "loop-propose"),
    ("PROPOSER_API_KEY", configured_proposer_api_key, "key for the model that suggests prompt edits", "loop-propose"),
    ("PROPOSER_INPUT_USD_PER_MTOK", configured_proposer_input_cost_per_mtok, "price per million input tokens for the model that suggests prompt edits", "loop-propose"),
    ("PROPOSER_OUTPUT_USD_PER_MTOK", configured_proposer_output_cost_per_mtok, "price per million output tokens for the model that suggests prompt edits", "loop-propose"),
)


def _setting_status(name: str, reader: Callable[[], object]) -> tuple[str, bool]:
    try:
        value = reader()
    except ValueError:
        value = None
    if value is None:
        status = "missing or not a positive number" if name.endswith("_USD_PER_MTOK") else "missing"
        return status, True
    # why: .env.example marks each value a person must replace with this prefix.
    if isinstance(value, str) and value.startswith("replace-with-"):
        return "still the example value from .env.example", True
    if name.endswith("_PROVIDER"):
        default = " (default)" if not os.environ.get(name, "").strip() else ""
        return f"{value}{default}", False
    return "set", False


def _report(name: str, status: str, purpose: str, steps: str) -> None:
    print(f"{name}: {status} — {purpose}; needed by {steps}.")


def main() -> int:
    """Load .env, print setting status, and return one if required settings are missing.

    Shell values take precedence, including empty values. Keys never appear in output.
    Each reader checks its value without constructing a model client or making a network request.
    """

    load_local_env()
    missing = 0
    for name, reader, purpose, steps in REQUIRED_SETTINGS:
        status, absent = _setting_status(name, reader)
        _report(name, status, purpose, steps)
        missing += absent

    _report("docker", "found" if shutil.which("docker") else "not found", "command to read Docker logs", "loop-read-logs SOURCE=docker")
    _report("gcloud", "found" if shutil.which("gcloud") else "not found", "command for Cloud Run logs and calls", "loop-read-logs SOURCE=cloudrun, loop-send to Cloud Run")
    _report("LOOP_SERVICE_URL", _setting_status("LOOP_SERVICE_URL", configured_loop_service_url)[0], "service address for sending questions", "loop-send")
    _report("API_KEY", _setting_status("API_KEY", configured_api_key)[0], "key the service checks when receiving questions", "loop-send")
    if missing:
        subject = "1 required setting is" if missing == 1 else f"{missing} required settings are"
        print(f"{subject} missing. Add them to .env, then run make loop-check again.")
    else:
        print("All required settings are set.")
    return int(missing > 0)


if __name__ == "__main__":
    raise SystemExit(main())
