"""Celery configuration; memory transport keeps imports safe without Redis."""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()
broker_url = (
    settings.celery_broker_url.get_secret_value()
    if settings.celery_broker_url
    else "memory://"
)
result_backend = (
    settings.celery_result_backend.get_secret_value()
    if settings.celery_result_backend
    else "cache+memory://"
)

celery_app = Celery(
    "vigilai",
    broker=broker_url,
    backend=result_backend,
    include=["app.workers.evaluation_tasks"],
)
celery_app.conf.update(
    accept_content=["json"],
    task_serializer="json",
    result_serializer="json",
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=240,
    task_soft_time_limit=210,
    result_expires=3600,
    enable_utc=True,
    timezone="UTC",
)

