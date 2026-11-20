from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.core.logging import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR

    def __init__(self, message: str, extra: dict | None = None) -> None:
        """`extra` lets a specific raise site (e.g. a 402 that needs to carry the
        caller's entitlements payload, not just a string) merge additional fields
        into the JSON body alongside `detail` — every existing raise site that
        doesn't pass it keeps the plain `{"detail": message}` shape unchanged."""
        self.message = message
        self.extra = extra or {}
        super().__init__(message)


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND


class ValidationAppError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY


class ExternalServiceError(AppError):
    status_code = status.HTTP_502_BAD_GATEWAY


class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED


class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN


class PaymentRequiredError(AppError):
    """Raised when an organization's subscription doesn't grant access — the
    caller is expected to pass `extra={"entitlements": {...}}` so the client can
    show the right billing-locked state without a second round trip."""

    status_code = status.HTTP_402_PAYMENT_REQUIRED


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT


class TooManyRequestsError(AppError):
    """Rate limited (e.g. repeated failed sign-ins); `extra` carries
    retry_after_seconds for the client."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.warning("AppError on %s %s: %s", request.method, request.url.path, exc.message)
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message, **exc.extra})

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"},
        )
