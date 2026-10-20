"""Read settings shared by the prompt check and the model that suggests prompt edits."""

from deploydesk.config import (
    DEFAULT_LLM_PROVIDER,
    _configured_model,
    _configured_optional_text,
    _configured_positive_float,
    _configured_provider,
    configured_llm_api_key,
)


def configured_proposer_provider() -> str:
    """Return the lowercase prompt edit provider name, defaulting to Anthropic when blank."""

    # why: Shared runtime helpers keep this check and future paid steps on the same parsing rules.
    return _configured_provider("PROPOSER_PROVIDER")


def configured_proposer_model() -> str:
    """Return the prompt edit model name; raise ValueError when it is blank."""

    return _configured_model("PROPOSER_MODEL")


def configured_proposer_api_key() -> str:
    """Return the selected prompt edit model key, or raise ValueError when none is available."""

    api_key = _configured_optional_text("PROPOSER_API_KEY")
    if api_key:
        return api_key
    provider = configured_proposer_provider()
    if provider != DEFAULT_LLM_PROVIDER:
        raise ValueError("PROPOSER_API_KEY is required when PROPOSER_PROVIDER is not anthropic")
    try:
        return configured_llm_api_key(provider=provider)
    except ValueError as exc:
        raise ValueError(
            "PROPOSER_API_KEY or LLM_API_KEY or ANTHROPIC_API_KEY is required for prompt edits"
        ) from exc


def configured_proposer_input_cost_per_mtok() -> float:
    """Return the input price in USD per million tokens; raise ValueError unless finite and positive."""

    return _configured_positive_float("PROPOSER_INPUT_USD_PER_MTOK")


def configured_proposer_output_cost_per_mtok() -> float:
    """Return the output price in USD per million tokens; raise ValueError unless finite and positive."""

    return _configured_positive_float("PROPOSER_OUTPUT_USD_PER_MTOK")


def configured_loop_service_url() -> str | None:
    """Return the question sender's service address, or None when it is blank."""

    return _configured_optional_text("LOOP_SERVICE_URL")
