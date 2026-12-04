"""Redis-backed request deduplication for evaluation submissions."""

from uuid import UUID

import redis

from app.core.config import get_settings

LOCK_TTL_SECONDS = 3600
_RELEASE_SCRIPT = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end"


class SubmissionLock:
    """Protect one call from concurrent submissions without storing payloads."""

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.celery_broker_url:
            raise RuntimeError("Background processing is not configured.")
        self.client = redis.Redis.from_url(
            settings.celery_broker_url.get_secret_value(), decode_responses=True
        )

    @staticmethod
    def key(call_id: UUID) -> str:
        return f"vigilai:evaluation:call:{call_id}"

    def claim(self, call_id: UUID, task_id: str) -> str | None:
        """Return existing owner id, or None when this task acquired the lock."""
        key = self.key(call_id)
        if self.client.set(key, task_id, nx=True, ex=LOCK_TTL_SECONDS):
            return None
        return self.client.get(key)

    def release(self, call_id: UUID, task_id: str) -> None:
        """Release only if this task still owns the call lock."""
        self.client.eval(_RELEASE_SCRIPT, 1, self.key(call_id), task_id)

