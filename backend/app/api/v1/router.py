"""Composition of version 1 API routes."""

from fastapi import APIRouter

from app.api.health import router as health_router
from app.api.v1.system import router as system_router
from app.api.v1.evaluations import router as evaluations_router
from app.api.v1.calls import router as calls_router
from app.api.v1.violations import router as violations_router
from app.api.v1.policies import router as policies_router
from app.api.v1.analytics import router as analytics_router

router = APIRouter()
router.include_router(health_router)
router.include_router(system_router)
router.include_router(evaluations_router)
router.include_router(calls_router)
router.include_router(violations_router)
router.include_router(policies_router)
router.include_router(analytics_router)

