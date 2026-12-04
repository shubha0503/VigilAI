"""Versioned system metadata endpoint."""

from fastapi import APIRouter, Request

from app.schemas.responses import ERROR_RESPONSES, SystemInfoResponse

router = APIRouter(prefix="/system", tags=["system"])


@router.get(
    "/info",
    response_model=SystemInfoResponse,
    summary="System information",
    description="Returns public application metadata without exposing configuration secrets.",
    responses={
        200: {"description": "Public application name, version, and environment."},
        **ERROR_RESPONSES,
    },
)
def system_info(request: Request) -> SystemInfoResponse:
    """Return non-sensitive application metadata."""
    settings = request.app.state.settings
    return SystemInfoResponse(
        application_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )

