"""Reusable API response models."""

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Liveness status and running application version."""

    status: str
    version: str


class RootResponse(BaseModel):
    """Welcome response for the API root."""

    message: str


class SystemInfoResponse(BaseModel):
    """Public application metadata safe to expose to API clients."""

    application_name: str
    version: str
    environment: str


class ErrorResponse(BaseModel):
    """Sanitized error payload returned for API failures."""

    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    details: list[dict[str, str]] | None = None


ERROR_RESPONSES = {
    404: {
        "model": ErrorResponse,
        "description": "The requested resource was not found.",
    },
    422: {"model": ErrorResponse, "description": "The request did not pass validation."},
    500: {
        "model": ErrorResponse,
        "description": "An unexpected server error occurred.",
    },
}

