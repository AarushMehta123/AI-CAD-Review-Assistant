"""Domain-level exceptions and their HTTP translation.

Routes raise these instead of `HTTPException` so that service code stays free
of web-framework concerns and remains reusable from future workers/CLI tools.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base class for expected, user-facing failures."""

    status_code: int = 400
    code: str = "app_error"

    def __init__(self, message: str, *, detail: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"


class AuthenticationError(AppError):
    """No valid session, or the email and password did not match."""

    status_code = 401
    code = "unauthenticated"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class TooManyRequestsError(AppError):
    status_code = 429
    code = "too_many_requests"


class PayloadTooLargeError(AppError):
    status_code = 413
    code = "payload_too_large"


class CadProcessingError(AppError):
    """The file has a supported extension but its geometry could not be read.

    Distinct from a validation failure: the upload was accepted, and the
    problem is in the model itself (corrupt data, no solids, unreadable
    entities). The message says what failed so the user can fix the export.
    """

    status_code = 422
    code = "cad_processing_failed"


class NotImplementedYetError(AppError):
    """Raised where a Goal 2-8 capability is deliberately not built yet.

    This exists so the API never silently fabricates a result.
    """

    status_code = 501
    code = "not_implemented"


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "detail": exc.detail,
                }
            },
        )
