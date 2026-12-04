"""Centralized, sanitized API exception responses."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.responses import ErrorResponse

logger = logging.getLogger(__name__)
HTTP_ERROR_MESSAGES = {
    400: "The request could not be processed.",
    401: "Authentication is required.",
    403: "You are not allowed to access this resource.",
    404: "The requested resource was not found.",
    405: "This method is not allowed for this resource.",
    429: "Too many requests. Try again later.",
    500: "An unexpected error occurred.",
}


def register_exception_handlers(application: FastAPI) -> None:
    """Register consistent JSON responses for expected and unexpected errors."""

    @application.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        del request
        code = "not_found" if exc.status_code == 404 else "http_error"
        message = HTTP_ERROR_MESSAGES.get(
            exc.status_code, "The request could not be completed."
        )
        payload = ErrorResponse(code=code, message=message)
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        del request
        details: list[dict[str, str]] = [
            {
                "location": ".".join(str(part) for part in error["loc"]),
                "message": error["msg"],
                "type": error["type"],
            }
            for error in exc.errors()
        ]
        payload = ErrorResponse(
            code="invalid_request",
            message="The request did not pass validation.",
            details=details,
        )
        return JSONResponse(status_code=422, content=payload.model_dump())

    @application.exception_handler(Exception)
    async def unexpected_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.error(
            "Unhandled API exception for %s %s (%s)",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        payload = ErrorResponse(
            code="internal_server_error",
            message="An unexpected error occurred.",
        )
        return JSONResponse(status_code=500, content=payload.model_dump())

