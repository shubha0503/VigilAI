"""Composition of version 1 API routes."""

from fastapi import APIRouter

from app.api.health import router as health_router
from app.api.v1.system import router as system_router
from app.api.v1.evaluations import router as evaluations_router

router = APIRouter()
router.include_router(health_router)
router.include_router(system_router)
router.include_router(evaluations_router)

