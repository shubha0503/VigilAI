"""Unversioned root endpoint."""

from fastapi import APIRouter

from app.schemas.responses import ERROR_RESPONSES, RootResponse

router = APIRouter(tags=["service"])


@router.get(
    "/",
    response_model=RootResponse,
    summary="Welcome",
    description="Confirms that the VigilAI API is reachable.",
    responses={200: {"description": "API welcome message."}, **ERROR_RESPONSES},
)
def root() -> RootResponse:
    """Return a simple API welcome message."""
    return RootResponse(message="Welcome to VigilAI API")

