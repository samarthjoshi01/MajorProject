"""Structured errors: every failure response is ``{"error": {code, message, hint}}``."""

from __future__ import annotations

from typing import Any


class StudioError(Exception):
    """An expected failure with an HTTP status and an actionable message."""

    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, *, hint: str | None = None, detail: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint
        self.detail = detail

    def payload(self) -> dict[str, Any]:
        body: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.hint:
            body["hint"] = self.hint
        if self.detail is not None:
            body["detail"] = self.detail
        return {"error": body}


class NotFoundError(StudioError):
    status_code = 404
    code = "not_found"


class ForbiddenScopeError(StudioError):
    """A request reached for something the Studio never exposes (held-out data, quarantine)."""

    status_code = 403
    code = "forbidden_scope"


class ConflictError(StudioError):
    status_code = 409
    code = "conflict"


class UnavailableError(StudioError):
    """A required artifact, resource or optional dependency is missing."""

    status_code = 503
    code = "unavailable"


class BusyError(StudioError):
    status_code = 429
    code = "busy"


class InvalidInputError(StudioError):
    status_code = 422
    code = "invalid_input"
