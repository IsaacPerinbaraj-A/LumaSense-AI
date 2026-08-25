"""Error handling.

Every failure leaves through the same envelope — ``{"detail": "<code>"}`` —
because the web app renders ``detail`` through its translation catalogue. A
sentence here would reach a Tamil-speaking clinician in English.

The handlers also make sure an unexpected exception cannot leak a stack trace,
a query, or a connection string to a caller.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("lumasense.api")


class ApiError(Exception):
    """A failure with a chosen status code and a stable machine code."""

    def __init__(self, *, status_code: int, detail: str, code: str | None = None) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.code = code


def _body(detail: str, code: str | None = None) -> dict[str, str]:
    """Build the error envelope.

    Args:
        detail: the machine code.
        code: an optional secondary code.

    Returns:
        The response body.
    """
    body = {"detail": detail}
    if code is not None:
        body["code"] = code
    return body


def register_error_handlers(app: FastAPI) -> None:
    """Install the handlers on an application.

    Args:
        app: the FastAPI application.
    """

    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError) -> JSONResponse:
        """Render a deliberate failure.

        Args:
            request: the incoming request.
            exc: the raised error.

        Returns:
            The error response.
        """
        del request
        return JSONResponse(status_code=exc.status_code, content=_body(exc.detail, exc.code))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        """Render a framework-raised failure in the same envelope.

        Args:
            request: the incoming request.
            exc: the raised error.

        Returns:
            The error response.
        """
        del request
        detail = exc.detail if isinstance(exc.detail, str) else "error"
        return JSONResponse(status_code=exc.status_code, content=_body(detail))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        """Render a rejected request body.

        The field errors are returned, because a clinician needs to know which
        field is wrong — but the submitted *values* are dropped. A validation
        error on an identity form would otherwise echo a child's name into a
        response body and, from there, into whatever logs it.

        Args:
            request: the incoming request.
            exc: the validation failure.

        Returns:
            The error response.
        """
        del request
        fields = [
            {
                "field": ".".join(str(part) for part in error["loc"][1:]) or "body",
                "error": error["type"],
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": "validation_error", "fields": fields},
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        """Render anything unexpected without leaking internals.

        Args:
            request: the incoming request.
            exc: the exception.

        Returns:
            A generic 500.
        """
        logger.exception("unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_body("internal_error"),
        )
