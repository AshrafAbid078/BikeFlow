"""Public error codes and messages for the replay API."""

from typing import Literal

from pydantic import BaseModel

ErrorCode = Literal[
    "INVALID_TIMESTAMP",
    "INVALID_REQUEST",
    "OUT_OF_RANGE",
    "TARGET_UNAVAILABLE",
    "INSUFFICIENT_HISTORY",
    "NOT_FOUND",
    "RATE_LIMITED",
    "MODEL_UNAVAILABLE",
    "DATABASE_UNAVAILABLE",
    "INTERNAL_ERROR",
]

ERRORS: dict[ErrorCode, tuple[int, str]] = {
    "INVALID_TIMESTAMP": (
        422,
        "Choose a dataset-local hour without a timezone offset.",
    ),
    "INVALID_REQUEST": (422, "Check the request fields, filters and dates."),
    "OUT_OF_RANGE": (422, "Choose a date or hour inside the advertised period."),
    "TARGET_UNAVAILABLE": (422, "There is no recorded count for that hour."),
    "INSUFFICIENT_HISTORY": (
        422,
        "Required earlier observations are missing for that hour.",
    ),
    "NOT_FOUND": (404, "The requested record or diagnostics are unavailable."),
    "RATE_LIMITED": (
        429,
        "Too many forecast requests. Try again after the indicated delay.",
    ),
    "MODEL_UNAVAILABLE": (503, "The replay model or its data is unavailable."),
    "DATABASE_UNAVAILABLE": (503, "Forecast storage is unavailable."),
    "INTERNAL_ERROR": (500, "The request could not be completed."),
}


class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class ApiError(Exception):
    def __init__(self, code: ErrorCode, *, retry_after: int | None = None):
        self.code = code
        self.status, message = ERRORS[code]
        self.body = ErrorEnvelope(error=ErrorDetail(code=code, message=message))
        self.headers = (
            {"Retry-After": str(retry_after)} if retry_after is not None else {}
        )
        super().__init__(message)
