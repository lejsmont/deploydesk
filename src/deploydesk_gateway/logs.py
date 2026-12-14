"""Write gateway outcomes to stderr using fields that contain no request content."""

import json
import sys
from dataclasses import dataclass
from typing import Literal

from deploydesk_gateway.settings import dollars


def write(severity: Literal["INFO", "WARNING", "ERROR"], event: str, **fields: object) -> None:
    """Write a JSON line with caller-supplied fields drawn from gateway records or fixed words."""

    print(json.dumps({"severity": severity, "event": event, **fields}), file=sys.stderr, flush=True)


@dataclass
class RequestLog:
    """Hold the log fields as a request moves through checks, reservation and settlement."""

    route: str
    prices_date: str
    address_hash: str | None = None
    code_id: str | None = None
    reservation: int | None = None
    cost: int | None = None
    cost_measured: bool | None = None
    error_type: str | None = None

    def finish(self, outcome: str, reason: str) -> None:
        """Write this request's outcome once, using a fixed outcome and reason from the caller."""

        write(
            "INFO", "gateway_request", route=self.route, outcome=outcome, reason=reason,
            address_hash=self.address_hash, code_id=self.code_id, prices_date=self.prices_date,
            reservation_usd=None if self.reservation is None else dollars(self.reservation),
            cost_usd=None if self.cost is None else dollars(self.cost), cost_measured=self.cost_measured,
            error_type=self.error_type,
        )
