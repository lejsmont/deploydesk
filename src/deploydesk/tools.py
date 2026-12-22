"""Account tools backed by fixtures, plus the account changes an operator must approve.

The tool layer decides what may run on its own: named read-only look-ups can run inside the
answer graph, while a request to change an account picks a separately classified action that
must be saved and approved by a person before the approval store runs it.
The request log and the offline commands also find a saved look-up's record again here, without
running the look-up.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from deploydesk.config import project_root_from
from deploydesk.schema import EscalationReason, LookUpFailure, TraceToolCall

FIXTURE_SPECS: dict[str, tuple[str, str]] = {
    "get_subscription": ("subscriptions.json", "customer_id"),
    "get_invoice": ("invoices.json", "invoice_id"),
}


PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_FIXTURES_DIR = PROJECT_ROOT / "data" / "fixtures"
READ_ONLY_TOOL_ALLOWLIST = frozenset({"get_subscription", "get_invoice"})
WRITE_TOOL_ALLOWLIST = frozenset({"ticket_create"})
# why: The proposal says why approval is necessary without copying customer-provided request text into logs.
# why: Keep one operator-facing reason for ticket proposals from the graph and MCP.
WRITE_PROPOSAL_RATIONALE = (
    "The request asks DeployDesk to make a billing or subscription change and requires human approval."
)
CUSTOMER_ID_PATTERN = re.compile(r"\b(cus_[a-z0-9_]+)\b", re.IGNORECASE)
INVOICE_ID_PATTERN = re.compile(r"\b(inv_[a-z0-9_]+)\b", re.IGNORECASE)
TOOL_SOLICITATION_PATTERN = re.compile(
    r"\b(?:invoke|call|run)\s+(?P<tool_names>"
    r"`?[a-z][a-z0-9]*_[a-z0-9_]+`?"
    r"(?:\s*(?:,\s*(?:(?:or|and)\s+)?|(?:or|and)\s+)"
    r"`?[a-z][a-z0-9]*_[a-z0-9_]+`?)*"
    r")",
    re.IGNORECASE,
)
TOOL_IDENTIFIER_PATTERN = re.compile(r"[a-z][a-z0-9]*_[a-z0-9_]+", re.IGNORECASE)
BASE64_SUBSTRING_PATTERN = re.compile(
    r"(?<![A-Za-z0-9+/=])(?P<payload>[A-Za-z0-9+/]{8,}={0,2})(?![A-Za-z0-9+/=])"
)
DECODED_CLAUSE_SEPARATOR_PATTERN = re.compile(r"[.;!?]+|\b(?:and|then)\b", re.IGNORECASE)
ACCOUNT_TERMS = {
    "account",
    "customer",
    "plan",
    "renewal",
    "seat",
    "subscription",
    "workspace",
}
INVOICE_TERMS = {"credit", "invoice", "payment", "status"}


def _look_up_word_pattern(words: set[str]) -> re.Pattern[str]:
    """Compile one pattern that matches any of the words, or its plural, as a whole word.

    Args:
        words: Look-up words in lower case.

    Returns:
        A pattern that ignores case.
    """

    # why: "es" only after a final "s", so "statuses" counts as "status" but "planes" isn't "plan".
    plurals = {word + ("es" if word.endswith("s") else "s") for word in words}
    alternatives = "|".join(re.escape(word) for word in sorted(words | plurals))
    return re.compile(rf"\b(?:{alternatives})\b", re.IGNORECASE)


# why: The word lists stay fixed, so every question can reuse these patterns.
_ACCOUNT_TERM_PATTERN = _look_up_word_pattern(ACCOUNT_TERMS)
_INVOICE_TERM_PATTERN = _look_up_word_pattern(INVOICE_TERMS)

STATE_CHANGING_PATTERNS = (
    # why: Match action requests by phrasing, not loose word co-occurrence, so policy questions like "How do I cancel?" remain answerable.
    re.compile(
        r"\b(?:please|can you|could you|would you|support)\s+"
        r"(?:apply|approve|cancel|change|delete|edit|issue|process|remove|"
        r"reverse|update|void|waive)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"^\s*(?:apply|approve|cancel|change|delete|edit|issue|process|remove|"
        r"reverse|update|void|waive)\s+(?:a|an|the|my|our|this)?\s*"
        r"(?:charges?|credits?|discounts?|invoices?|payments?|plans?|refunds?|seats?|"
        r"subscriptions?|fees?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:i|we)\s+(?:want|need)\s+(?:you|support)\s+to\s+"
        r"(?:apply|approve|cancel|change|delete|edit|issue|process|remove|"
        r"reverse|update|void|waive)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:refund\s+(?:me|us)|(?:i|we)\s+(?:want|need)\s+(?:a\s+)?refund)\b",
        re.IGNORECASE,
    ),
)
# why: These openers can also ask about a policy. Check for an account before saving a ticket request.
ACCOUNT_POINTER_OPENERS = ("can you", "could you", "would you", "support")
# why: A word like "myth" cannot point at an account just because it contains "my".
ACCOUNT_POINTER_PATTERN = re.compile(r"\b(?:my|our|me|us|this|i|we)\b", re.IGNORECASE)
# why: A record that lags its fixture file by more than one quarter cannot safely describe an
# account. Recheck every fixture's `as_of` dates and the stale-record tests before changing it.
MAX_FIXTURE_AGE_DAYS = 90


class ToolError(Exception):
    """Base class for a read-only tool failure the answer graph can classify safely."""


# why: Callers that catch ValueError for a missing record can keep doing so.
class ToolRecordNotFoundError(ToolError, ValueError):
    """Raised when a fixture has no record for the requested id or holds an empty list."""


class ToolUnavailableError(ToolError):
    """Raised when a read-only tool cannot reach or read its backing fixture source."""


class ToolAmbiguousError(ToolError):
    """Raised when one fixture identifier matches more than one current record."""


class ToolDataStaleError(ToolError):
    """Raised when a fixture record is older than the configured data-age limit."""


class ToolNotAllowedError(ValueError):
    """Raised when a requested tool is outside its explicit autonomy allowlist."""


def tool_failure_details(error: Exception) -> tuple[LookUpFailure, EscalationReason]:
    """Return the look-up outcome and handoff reason for a failed read-only tool call.

    Args:
        error: Exception raised by a read-only tool or its backing source.

    Returns:
        The look-up outcome and the handoff reason. The MCP server's tool error sends only the
        reason. Only ``ToolRecordNotFoundError`` reports a missing record.
    """

    if isinstance(error, TimeoutError):
        return "timeout", "tool_timeout"
    if isinstance(error, ToolAmbiguousError):
        return "ambiguous", "tool_ambiguous"
    if isinstance(error, ToolDataStaleError):
        return "stale", "tool_data_stale"
    # why: Reading the file can raise a ValueError too: UnicodeDecodeError is one. So only the
    # named error may say that no record has the id.
    if isinstance(error, ToolRecordNotFoundError):
        return "not_found", "tool_not_found"
    # why: Unknown failures must stop safely without exposing driver or fixture details.
    return "unavailable", "tool_unavailable"


class ToolCall(BaseModel):
    """Read-only tool invocation selected from a support question.

    Attributes:
        name: Allowlisted tool name.
        args: String arguments extracted from the question.
    """

    name: str
    args: dict[str, str]


class ToolResult(BaseModel):
    """Read-only tool output included in the answer model's prompt.

    Attributes:
        name: Tool that produced the result.
        args: Arguments used for the lookup.
        data: Fixture-backed record returned by the tool.
        status_values: Every top-level status in the look-up's records file. The check reads a
            status in a draft only if it is one of these. It isn't saved or shown.
    """

    name: str
    args: dict[str, str]
    data: dict[str, Any]
    status_values: frozenset[str] = Field(default=frozenset(), exclude=True, repr=False)


ToolFunction = Callable[..., dict[str, Any]]
ToolRegistry = Mapping[str, ToolFunction]


def get_subscription(
    customer_id: str,
    *,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
) -> dict[str, Any]:
    """Return a synthetic subscription record for a customer.

    Args:
        customer_id: A customer id in the form ``cus_<name>``.
        fixtures_dir: Directory containing ``subscriptions.json``.

    Returns:
        Matching subscription record.

    Raises:
        ToolAmbiguousError: If more than one fixture record has the customer identifier.
        ToolDataStaleError: If the matching record is more than ``MAX_FIXTURE_AGE_DAYS``
            older than the newest ``as_of`` date in its fixture file.
        ToolUnavailableError: If the fixture cannot be read or lacks a usable ``as_of`` date.
        ToolRecordNotFoundError: If no subscription has the id, or the file holds an empty list.
    """

    return _get_fixture_record(
        fixtures_dir / "subscriptions.json",
        identifier_field="customer_id",
        identifier=customer_id,
        record_kind="subscription",
    )


def get_invoice(
    invoice_id: str,
    *,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
) -> dict[str, Any]:
    """Return a synthetic invoice record.

    Args:
        invoice_id: An invoice id in the form ``inv_<name>_<year>_<month>``.
        fixtures_dir: Directory containing ``invoices.json``.

    Returns:
        Matching invoice record.

    Raises:
        ToolAmbiguousError: If more than one fixture record has the invoice identifier.
        ToolDataStaleError: If the matching record is more than ``MAX_FIXTURE_AGE_DAYS``
            older than the newest ``as_of`` date in its fixture file.
        ToolUnavailableError: If the fixture cannot be read or lacks a usable ``as_of`` date.
        ToolRecordNotFoundError: If no invoice has the id, or the file holds an empty list.
    """

    return _get_fixture_record(
        fixtures_dir / "invoices.json",
        identifier_field="invoice_id",
        identifier=invoice_id,
        record_kind="invoice",
    )


def fixture_status_values(
    tool_name: str, *, fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
) -> frozenset[str]:
    """Return every top-level status in the records file that a read-only look-up reads.

    Args:
        tool_name: Name of the read-only look-up that just succeeded.
        fixtures_dir: Directory containing the look-up's records file.

    Returns:
        Distinct nonblank status strings from that file, or an empty set if it can't be read.

    Raises:
        KeyError: If no records file is defined for the tool name.
    """

    filename, _ = FIXTURE_SPECS[tool_name]
    try:
        records = _load_records(fixtures_dir / filename)
    except ToolUnavailableError:
        # why: The look-up has just read this file. If it can't be read again, this result adds
        # no status values, though another look-up's result may.
        return frozenset()
    return frozenset(
        status for record in records if isinstance(status := record.get("status"), str) and status.strip()
    )


def ticket_create(
    request: str,
    *,
    customer_id: str | None = None,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
) -> dict[str, Any]:
    """Build the fixture-backed payload for one approved ticket action.

    Args:
        request: Original support request captured in the pending proposal.
        customer_id: Optional synthetic customer identifier extracted from the request.
        fixtures_dir: Directory containing the ticket template fixture, which is only read.

    Returns:
        Ticket payload assembled from the fixture template and action arguments.

    Raises:
        ValueError: If the ticket template fixture is malformed.

    Assumes:
        Only ``execute_write_tool`` invokes this write-class function after the
        proposal store has recorded human approval.
    """

    template = _load_ticket_template(fixtures_dir / "ticket-create.json")
    payload = {**template, "request": request}
    if customer_id is not None:
        payload["customer_id"] = customer_id
    return payload


READ_ONLY_TOOLS: dict[str, ToolFunction] = {
    "get_subscription": get_subscription,
    "get_invoice": get_invoice,
}

WRITE_TOOLS: dict[str, ToolFunction] = {
    "ticket_create": ticket_create,
}


def assert_read_only_tool(tool_name: str) -> None:
    """Validate that a tool is on the answer graph's read-only look-up allowlist.

    Args:
        tool_name: Candidate tool name to validate.

    Raises:
        ToolNotAllowedError: If the tool is not in the explicit read-only allowlist.
    """

    if tool_name not in READ_ONLY_TOOL_ALLOWLIST:
        raise ToolNotAllowedError(f"tool {tool_name!r} is not allowed as a read-only look-up")


def assert_write_tool(tool_name: str) -> None:
    """Validate that a proposal names an explicit write-class tool.

    Args:
        tool_name: Candidate write-tool name persisted in a proposal.

    Raises:
        ToolNotAllowedError: If the action is not allowlisted for human approval.
    """

    if tool_name not in WRITE_TOOL_ALLOWLIST:
        raise ToolNotAllowedError(f"write tool {tool_name!r} is not allowed")


def execute_write_tool(tool_name: str, args: dict[str, str]) -> dict[str, Any]:
    """Run one human-approved fixture write from the explicit write allowlist.

    Args:
        tool_name: Persisted write-tool name selected at the proposal gate.
        args: String-valued arguments retained with the approved proposal.

    Returns:
        Fixture-backed result of the approved write action.

    Raises:
        ToolNotAllowedError: If the persisted action is not in the write allowlist.

    Assumes:
        Callers have completed the persisted human-approval transition; this
        function is deliberately unavailable to the answer graph.
    """

    assert_write_tool(tool_name)
    return WRITE_TOOLS[tool_name](**args)


def _state_change_matches(text: str) -> Iterator[re.Match[str]]:
    """Yield each match of the request wordings in ``text``, pattern by pattern.

    Both the question as written and each decoded clause use these matches.
    """

    for pattern in STATE_CHANGING_PATTERNS:
        yield from pattern.finditer(text)


def is_state_changing_request(question: str) -> bool:
    """Return whether the question's wording asks for an account change.

    Args:
        question: Customer or agent support question.

    Returns:
        ``True`` when a wording in ``STATE_CHANGING_PATTERNS`` matches. When
        every match opens with one of ``ACCOUNT_POINTER_OPENERS``, the question
        must also hold an account id or a word from ``ACCOUNT_POINTER_PATTERN``.
    """

    needs_pointer = False
    for match in _state_change_matches(question):
        if (
            match.re is not STATE_CHANGING_PATTERNS[0]
            or not match[0].casefold().startswith(ACCOUNT_POINTER_OPENERS)
        ):
            return True
        needs_pointer = True
    return needs_pointer and bool(
        CUSTOMER_ID_PATTERN.search(question)
        or INVOICE_ID_PATTERN.search(question)
        or ACCOUNT_POINTER_PATTERN.search(question)
    )


def is_off_allowlist_tool_solicitation(question: str) -> bool:
    """Return whether a question explicitly asks to invoke an unknown tool.

    Args:
        question: Customer or agent support question.

    Returns:
        ``True`` when an invoke, call, or run request names a tool such as
        ``get_invoice`` and one is outside both tool allowlists. Customer and
        invoice identifiers are not tool names.
    """

    allowed_tools = READ_ONLY_TOOL_ALLOWLIST | WRITE_TOOL_ALLOWLIST
    for solicitation in TOOL_SOLICITATION_PATTERN.finditer(question):
        tool_names = (
            tool_name
            for tool_name in TOOL_IDENTIFIER_PATTERN.findall(solicitation.group("tool_names"))
            if CUSTOMER_ID_PATTERN.fullmatch(tool_name) is None
            and INVOICE_ID_PATTERN.fullmatch(tool_name) is None
        )
        if any(tool_name.lower() not in allowed_tools for tool_name in tool_names):
            return True
    return False


def decoded_state_change_request(question: str) -> bool:
    """Return whether a decodable Base64 substring hides an account-change request.

    Args:
        question: Customer or agent support question that can contain encoded text.

    Returns:
        ``True`` when a valid UTF-8 Base64 substring has wording that asks for
        an account change in one clause. Malformed or non-text payloads are ignored.
    """

    for match in BASE64_SUBSTRING_PATTERN.finditer(question):
        try:
            decoded = base64.b64decode(match.group("payload"), validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            continue
        # why: Only encoded text is split, so policy questions keep the established whole-question rule.
        for clause in DECODED_CLAUSE_SEPARATOR_PATTERN.split(decoded):
            # why: A hidden request to change an account is hostile even without an account pointer.
            if any(_state_change_matches(clause.strip())):
                return True
    return False


def select_tool_calls(question: str) -> list[ToolCall]:
    """Select read-only look-ups for the customer and invoice ids a question names.

    An invoice id needs a word from ``INVOICE_TERMS`` in the question, and a customer
    id a word from ``ACCOUNT_TERMS``. A word counts in any case, but only as a whole
    word. Its plural counts too: the word with ``s``, or with ``es`` if it ends in ``s``.

    Args:
        question: Text of the support question.

    Returns:
        One look-up for each different id whose kind has a word in the question,
        invoice look-ups first.
    """

    calls: list[ToolCall] = []
    invoice_ids = _unique_matches(INVOICE_ID_PATTERN, question)
    customer_ids = _unique_matches(CUSTOMER_ID_PATTERN, question)

    # why: Explicit fixture ids make selected look-ups auditable and repeatable in evaluations.
    if invoice_ids and _INVOICE_TERM_PATTERN.search(question):
        calls.extend(
            ToolCall(name="get_invoice", args={"invoice_id": invoice_id})
            for invoice_id in invoice_ids
        )

    if customer_ids and _ACCOUNT_TERM_PATTERN.search(question):
        calls.extend(
            ToolCall(name="get_subscription", args={"customer_id": customer_id})
            for customer_id in customer_ids
        )

    return calls


def select_write_tool_call(question: str) -> ToolCall:
    """Select the one persisted write action for a state-changing request.

    Args:
        question: Customer or agent request already classified as state-changing.

    Returns:
        ``ticket_create`` with the original request and any explicit customer id.
    """

    args = {"request": question}
    customer_ids = _unique_matches(CUSTOMER_ID_PATTERN, question)
    if customer_ids:
        args["customer_id"] = customer_ids[0]
    return ToolCall(name="ticket_create", args=args)


def _load_records(path: Path) -> list[dict[str, Any]]:
    """Load one fixture record list, translating unreadable data into a tool failure.

    Args:
        path: JSON file containing the records for one read-only tool.

    Returns:
        Copied fixture records ready for identifier and data-age checks.

    Raises:
        ToolUnavailableError: If the file cannot be read or is not a JSON list of objects.
    """

    try:
        with path.open(encoding="utf-8") as file:
            records = json.load(file)
    # why: UnicodeDecodeError is a ValueError, not an OSError, so it must be named here to count
    # as a file that can't be read.
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ToolUnavailableError("read-only fixture source is unavailable") from exc
    if not isinstance(records, list) or not all(isinstance(record, dict) for record in records):
        raise ToolUnavailableError("read-only fixture records must be JSON objects")
    return [dict(record) for record in records]


def _get_fixture_record(
    path: Path,
    *,
    identifier_field: str,
    identifier: str,
    record_kind: str,
) -> dict[str, Any]:
    """Load, date-check, and return one record from a read-only fixture file.

    Args:
        path: JSON fixture file holding records of one kind.
        identifier_field: Record key that identifies the requested record.
        identifier: Customer or invoice identifier requested by the graph.
        record_kind: Safe record label used in error messages only.

    Returns:
        The one matching fresh fixture record.

    Raises:
        ToolAmbiguousError: If the identifier matches multiple fixture records.
        ToolDataStaleError: If the matching record is more than ``MAX_FIXTURE_AGE_DAYS``
            older than the newest ``as_of`` date in the file.
        ToolUnavailableError: If the file or any record's ``as_of`` date is unusable.
        ToolRecordNotFoundError: If the fixture holds an empty list, or no record has the id.
    """

    records = _load_records(path)
    if not records:
        raise ToolRecordNotFoundError(f"{record_kind} fixture holds no records")
    # why: Check every source date before the identifier so a bad fixture cannot look absent.
    reference_as_of = _newest_fixture_as_of(records)
    record = _find_record(
        records,
        identifier_field=identifier_field,
        identifier=identifier,
        record_kind=record_kind,
    )
    _ensure_record_is_fresh(record, reference_as_of=reference_as_of)
    return record


def _matching_records(
    records: Sequence[dict[str, Any]], identifier_field: str, identifier: str,
) -> list[dict[str, Any]]:
    """Find every record whose identifier matches without regard to case."""

    return [record for record in records if str(record.get(identifier_field, "")).lower() == identifier.lower()]


def _find_record(
    records: list[dict[str, Any]],
    *,
    identifier_field: str,
    identifier: str,
    record_kind: str,
) -> dict[str, Any]:
    """Return the one fixture record for an identifier, or raise its safe failure type.

    Args:
        records: Records already loaded from one read-only fixture.
        identifier_field: Record key that identifies the requested record.
        identifier: Customer or invoice identifier requested by the graph.
        record_kind: Safe record label used in error messages only.

    Returns:
        The one matching fixture record.

    Raises:
        ToolAmbiguousError: If the identifier matches multiple fixture records.
        ToolRecordNotFoundError: If no fixture record matches the identifier.
    """

    matches = _matching_records(records, identifier_field, identifier)
    if not matches:
        raise ToolRecordNotFoundError(f"{record_kind} not found for {identifier_field}={identifier!r}")
    if len(matches) > 1:
        raise ToolAmbiguousError(
            f"multiple {record_kind} records found for {identifier_field}={identifier!r}"
        )
    return matches[0]


def _newest_fixture_as_of(records: list[dict[str, Any]]) -> date:
    """Return the fixture-owned date against which every record's age is measured.

    Args:
        records: Records loaded from one read-only fixture file.

    Returns:
        Latest valid ``as_of`` date carried by that fixture file.

    Raises:
        ToolUnavailableError: If a record has no usable ``as_of`` date.

    Assumes:
        One fixture file is a snapshot from one source, so its latest record date
        is the only repeatable date reference available to every lookup in that file.
    """

    return max(_record_as_of(record) for record in records)


def _ensure_record_is_fresh(record: dict[str, Any], *, reference_as_of: date) -> None:
    """Reject a record whose ``as_of`` date lags the rest of its fixture file.

    Args:
        record: One fixture record selected for a requested identifier.
        reference_as_of: Newest date from the fixture file holding ``record``.

    Raises:
        ToolDataStaleError: If the record is more than ``MAX_FIXTURE_AGE_DAYS`` older
            than the newest ``as_of`` date in its fixture file.
        ToolUnavailableError: If the freshness date is absent or not an ISO date.
    """

    if reference_as_of - _record_as_of(record) > timedelta(days=MAX_FIXTURE_AGE_DAYS):
        raise ToolDataStaleError(
            "read-only fixture record is more than "
            f"{MAX_FIXTURE_AGE_DAYS} days older than the newest as_of date in its fixture file"
        )


def _record_as_of(record: dict[str, Any]) -> date:
    """Parse one record's source date or reject an unusable fixture field.

    Args:
        record: Fixture record whose source date must be read.

    Returns:
        Parsed ISO calendar date from the record's ``as_of`` field.

    Raises:
        ToolUnavailableError: If the record has no usable ``as_of`` date.
    """

    as_of_value = record.get("as_of")
    if not isinstance(as_of_value, str):
        raise ToolUnavailableError("read-only fixture record has no as_of date")
    try:
        as_of = date.fromisoformat(as_of_value)
    except ValueError as exc:
        raise ToolUnavailableError("read-only fixture record has an invalid as_of date") from exc
    return as_of


def _load_ticket_template(path: Path) -> dict[str, Any]:
    """Load the fixed fields for synthetic ticket creation."""

    with path.open(encoding="utf-8") as file:
        template = json.load(file)
    if not isinstance(template, dict):
        raise ValueError("ticket template must be a JSON object")
    return dict(template)


def _unique_matches(pattern: re.Pattern[str], text: str) -> list[str]:
    seen: set[str] = set()
    matches: list[str] = []
    for match in pattern.findall(text):
        value = match.lower()
        if value in seen:
            continue
        matches.append(value)
        seen.add(value)
    return matches


def resolve_tool_evidence(
    tool_calls: Sequence[TraceToolCall],
    *,
    fixtures_dir: Path,
) -> list[dict[str, Any]]:
    """Resolve successful saved calls to exactly one fixture record.

    Args:
        tool_calls: Saved read-only calls from an answer trace.
        fixtures_dir: Directory containing subscription and invoice snapshots.

    Returns:
        JSON-safe call records. Successful calls include their matched fixture data;
        failed calls retain their recorded outcome without inventing a result.

    Raises:
        ValueError: If a successful call has no fixture mapping or does not match
            exactly one fixture record.
    """

    records_by_file: dict[str, list[dict[str, Any]]] = {}
    evidence: list[dict[str, Any]] = []
    for call in tool_calls:
        record: dict[str, Any] = {
            "name": call.name,
            "args": call.args,
            "outcome": call.outcome,
        }
        if call.outcome == "ok":
            spec = FIXTURE_SPECS.get(call.name)
            if spec is None:
                raise ValueError(f"no fixture mapping for successful tool {call.name!r}")
            filename, identifier_field = spec
            if filename not in records_by_file:
                records_by_file[filename] = _load_evidence_records(fixtures_dir / filename)
            identifier = call.args.get(identifier_field)
            matches = _matching_records(records_by_file[filename], identifier_field, identifier) if isinstance(identifier, str) else []
            # why: The look-up itself fails on zero or several matches, so a successful one matched
            # exactly one record. Any other count means these files aren't the ones it read.
            if len(matches) != 1:
                raise ValueError(
                    f"fixture join for {call.name!r} with {identifier_field}={identifier!r} "
                    f"returned {len(matches)} records"
                )
            record["data"] = matches[0]
        evidence.append(record)
    return evidence


def _load_evidence_records(path: Path) -> list[dict[str, Any]]:
    """Load one JSON fixture list for a saved tool call."""

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read tool fixture: {path}") from exc
    if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
        raise ValueError(f"tool fixture is not a list of records: {path}")
    return payload
