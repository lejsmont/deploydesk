"""Keep the visitor's refusal words separate from internal exception messages."""

from fastapi.responses import JSONResponse


class Refusal(Exception):
    """Carry a fixed HTTP status and reason, with an optional more specific log reason."""

    def __init__(self, status: int, reason: str, *, log_reason: str | None = None) -> None:
        """Keep only fixed words for the response and for the request log."""

        super().__init__(reason)
        self.status = status
        self.reason = reason
        self.log_reason = log_reason or reason

    def response(self) -> JSONResponse:
        """Return the refusal without adding any request fields."""

        return JSONResponse({"reason": self.reason}, status_code=self.status)


class StoreUnavailable(Exception):
    """Report a failed store read without including the store's error message."""
