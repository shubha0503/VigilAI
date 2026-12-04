"""VigilAI FastAPI application factory and ASGI entry point."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.root import router as root_router
from app.api.v1.router import router as v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API using environment-backed settings."""
    application_settings = settings or get_settings()
    application_logger = logging.getLogger("app")
    application_logger.setLevel(
        logging.DEBUG if application_settings.debug else logging.INFO
    )
    application = FastAPI(
        title=application_settings.app_name,
        version=application_settings.app_version,
        description=(
            "VigilAI audits autonomous voice-agent conversations for safety and "
            "policy compliance. This API foundation exposes service metadata."
        ),
        # Keep Starlette's traceback debug page disabled so 500 responses stay sanitized.
        debug=False,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    application.state.settings = application_settings
    application.add_middleware(
        CORSMiddleware,
        allow_origins=application_settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(application)
    application.include_router(root_router)
    application.include_router(health_router)
    application.include_router(v1_router, prefix=application_settings.api_prefix)
    return application


app = create_app()

