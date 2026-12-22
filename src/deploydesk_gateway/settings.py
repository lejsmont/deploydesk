"""Read the gateway's required settings before it accepts a request."""

import json
import math
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from ipaddress import IPv6Address
from typing import Literal
from unicodedata import category
from urllib.parse import SplitResult, urlsplit

# why: Reassess how the two secrets are generated before allowing shorter keys.
_MIN_SECRET_CHARS = 32
# why: Firestore stores whole millionths as signed 64-bit integers. Review stored amounts if that changes.
_MAX_STORED_MILLIONTHS = (1 << 63) - 1
# why: Changing the money unit means migrating both spending totals and allowances. Recheck
# every stored total and allowance in Firestore before changing it.
MILLIONTHS_PER_DOLLAR = 1_000_000


@dataclass(frozen=True)
class Prices:
    """Store dollars per million input and output tokens as exact fractions."""

    input: Fraction
    output: Fraction


@dataclass(frozen=True, repr=False)
class Settings:
    """Hold the settings for one process, with timings in seconds and money in millionths."""

    monthly_ceiling: int
    runs_per_code: int
    run_window_seconds: float
    failed_attempts_per_address: int
    failed_attempt_window_seconds: float
    block_seconds: float
    warning_failed_attempts: int
    warning_window_seconds: float
    reserved_input_tokens_per_call: int
    question_max_chars: int
    refresh_seconds: float
    timeout_seconds: float
    answer_prices: Prices
    review_prices: Prices
    prices_date: date
    allowed_origin: str
    store: Literal["firestore", "memory"]
    identity_token: bool
    worker_secret: bytes
    address_hash_secret: bytes
    service_url: str
    service_api_key: str

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "Settings":
        """Read all settings from env, raising ValueError with the first invalid setting's name."""

        def read[T](name: str, parse: Callable[[str], T]) -> T:
            value = env.get(name, "")
            try:
                if not value.strip():
                    raise ValueError
                return parse(value)
            except (ValueError, OverflowError, InvalidOperation):
                raise ValueError(f"Missing or invalid gateway setting {name}") from None

        settings = cls(
            monthly_ceiling=read("GATEWAY_MONTHLY_CEILING_USD", lambda value: money(Decimal(value))),
            runs_per_code=read("GATEWAY_RUNS_PER_CODE", _positive_int),
            run_window_seconds=read("GATEWAY_RUN_WINDOW_SECONDS", _seconds),
            failed_attempts_per_address=read("GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS", _positive_int),
            failed_attempt_window_seconds=read("GATEWAY_FAILED_ATTEMPT_WINDOW_SECONDS", _seconds),
            block_seconds=read("GATEWAY_BLOCK_SECONDS", _block_seconds),
            warning_failed_attempts=read("GATEWAY_WARNING_FAILED_ATTEMPTS", _positive_int),
            warning_window_seconds=read("GATEWAY_WARNING_WINDOW_SECONDS", _seconds),
            reserved_input_tokens_per_call=read("GATEWAY_RESERVED_INPUT_TOKENS_PER_CALL", _positive_int),
            question_max_chars=read("QUESTION_MAX_CHARS", _positive_int),
            refresh_seconds=read("GATEWAY_REFRESH_SECONDS", _seconds),
            timeout_seconds=read("GATEWAY_TIMEOUT_SECONDS", _seconds),
            answer_prices=Prices(
                read("GATEWAY_ANSWER_MODEL_INPUT_PRICE_USD", _price),
                read("GATEWAY_ANSWER_MODEL_OUTPUT_PRICE_USD", _price),
            ),
            review_prices=Prices(
                read("GATEWAY_ANSWER_REVIEW_MODEL_INPUT_PRICE_USD", _price),
                read("GATEWAY_ANSWER_REVIEW_MODEL_OUTPUT_PRICE_USD", _price),
            ),
            prices_date=read("GATEWAY_PRICES_DATE", _date),
            allowed_origin=read("GATEWAY_ALLOWED_ORIGIN", _origin),
            store=read("GATEWAY_STORE", _store),
            identity_token=read("GATEWAY_IDENTITY_TOKEN", _identity_token),
            worker_secret=read("GATEWAY_WORKER_SECRET", lambda value: _secret(_header_value(value))),
            address_hash_secret=read("GATEWAY_ADDRESS_HASH_SECRET", _secret),
            service_url=read("GATEWAY_LIVE_SERVICE_URL", _service_url),
            service_api_key=read("GATEWAY_LIVE_SERVICE_API_KEY", _header_value),
        )
        # why: The Worker holds its own secret. If that secret leaks, the visitors' address hashes
        # must still need a key the Worker never had.
        if settings.address_hash_secret == settings.worker_secret:
            raise ValueError("GATEWAY_ADDRESS_HASH_SECRET must differ from GATEWAY_WORKER_SECRET")
        return settings


def money(dollars: Decimal) -> int:
    """Convert a positive dollar amount to Firestore millionths, raising ValueError if it cannot fit."""

    if not dollars.is_finite() or not 0 < dollars <= Decimal(_MAX_STORED_MILLIONTHS) / MILLIONTHS_PER_DOLLAR:
        raise ValueError("Money must be positive and fit in a Firestore integer")
    amount = Fraction(dollars) * MILLIONTHS_PER_DOLLAR
    if amount.denominator != 1:
        raise ValueError("Money must be a whole number of millionths")
    return amount.numerator


def dollars(millionths: int) -> float:
    """Convert stored millionths to a JSON number for a visitor or a tool."""

    return millionths / MILLIONTHS_PER_DOLLAR


def usd(millionths: int) -> str:
    """Format millionths of a dollar exactly, with at least 2 decimal places: 102_000 is "$0.102"."""

    whole, fraction = divmod(abs(millionths), MILLIONTHS_PER_DOLLAR)
    # why: Rounding would hide part of a run's cost. Keep as many of the 6 stored places as the
    # amount needs, and at least 2, for cents.
    digits = f"{fraction:06d}".rstrip("0").ljust(2, "0")
    sign = "-" if millionths < 0 else ""
    return f"{sign}${whole}.{digits}"


def terminal_text(text: str, *, multiline: bool = False) -> str:
    """Return text that is safe to print in a terminal.

    A code's label or a streamed answer could otherwise move the cursor or rewrite what the screen
    shows. Control characters and line separators become JSON's `\\uXXXX` escapes. With
    `multiline`, newlines stay, as an answer needs them.
    """

    characters = []
    for char in text:
        kind = category(char)
        if (multiline and char == "\n") or (not kind.startswith("C") and kind not in {"Zl", "Zp"}):
            characters.append(char)
        # why: JSON's escapes, so a reader can decode them with any JSON tool.
        elif ord(char) <= 0xFFFF:
            characters.append(f"\\u{ord(char):04x}")
        else:
            # why: JSON writes a character above U+FFFF as a pair of four-digit escapes.
            characters.append(json.dumps(char, ensure_ascii=True)[1:-1])
    return "".join(characters)


def _positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise ValueError
    return number


def _seconds(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ValueError
    return number


def _block_seconds(value: str) -> float:
    number = _seconds(value)
    # why: A block's end is a datetime, so its length must fit datetime's smallest and largest
    # steps.
    if not timedelta.resolution.total_seconds() <= number <= timedelta.max.total_seconds():
        raise ValueError
    return number


def _price(value: str) -> Fraction:
    price = Decimal(value)
    if not price.is_finite() or price <= 0:
        raise ValueError
    return Fraction(price)


def _date(value: str) -> date:
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError
    return parsed


def http_url(value: str) -> SplitResult:
    """Return the parts of an http or https address.

    Raise ValueError if the address isn't one, or holds a user name, a query or a fragment.
    """

    if any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value) or "\\" in value:
        raise ValueError
    url = urlsplit(value)
    if (
        url.scheme not in {"http", "https"} or not url.hostname or url.username is not None
        or "?" in value or "#" in value or url.port == 0
    ):
        raise ValueError
    host = url.hostname
    if ":" in host:
        IPv6Address(host)
    elif not re.fullmatch(r"[a-zA-Z0-9.-]+", host) or not any(c.isalnum() for c in host):
        raise ValueError
    if url.netloc.endswith(":"):
        raise ValueError
    return url


def _origin(value: str) -> str:
    url = http_url(value)
    if url.path or (url.scheme == "http" and url.hostname not in {"localhost", "127.0.0.1"}):
        raise ValueError
    return value


def _service_url(value: str) -> str:
    http_url(value)
    return value.rstrip("/")


def _store(value: str) -> Literal["firestore", "memory"]:
    if value == "firestore":
        return "firestore"
    if value == "memory":
        return "memory"
    raise ValueError


def _identity_token(value: str) -> bool:
    if value not in {"on", "off"}:
        raise ValueError
    return value == "on"


def _secret(value: str) -> bytes:
    if len(value) < _MIN_SECRET_CHARS:
        raise ValueError
    return value.encode()


def _header_value(value: str) -> str:
    # why: HTTP credentials must travel as a single header value that httpx can encode.
    if value != value.strip() or any(not 32 <= ord(char) <= 126 for char in value):
        raise ValueError
    return value
