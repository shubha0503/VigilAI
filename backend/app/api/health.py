"""Service liveness endpoint, also mounted under the versioned API prefix."""

from fastapi import APIRouter, Request

from app.schemas.responses import ERROR_RESPONSES, HealthResponse

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health",
    description="Reports whether the API process is responding and its version.",
    responses={200: {"description": "Service is responding."}, **ERROR_RESPONSES},
)
def health(request: Request) -> HealthResponse:
    """Return service liveness and version information."""
    settings = request.app.state.settings
    return HealthResponse(status="healthy", version=settings.app_version)

