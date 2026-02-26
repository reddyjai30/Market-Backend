from __future__ import annotations

import json
from abc import ABC, abstractmethod

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.time import utc_now
from app.workers.orchestrator import JobOrchestrator

logger = get_logger(__name__)


class JobQueueBackend(ABC):
    @abstractmethod
    async def start(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def stop(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def enqueue(self, job_id: str, from_stage: str | None = None) -> None:
        raise NotImplementedError


class InProcessJobQueue(JobQueueBackend):
    def __init__(self, orchestrator: JobOrchestrator):
        self.orchestrator = orchestrator

    async def start(self) -> None:
        return

    async def stop(self) -> None:
        return

    async def enqueue(self, job_id: str, from_stage: str | None = None) -> None:
        self.orchestrator.dispatch(job_id, from_stage=from_stage)


def build_queue_payload(
    job_id: str,
    from_stage: str | None = None,
    attempt: int = 0,
    last_error: str | None = None,
) -> str:
    payload = {
        "job_id": job_id,
        "from_stage": from_stage,
        "attempt": attempt,
        "enqueued_at": utc_now().isoformat(),
    }
    if last_error:
        payload["last_error"] = last_error
    return json.dumps(payload)


class RedisJobQueue(JobQueueBackend):
    def __init__(self):
        self.settings = get_settings()
        self._queue_key = self.settings.redis_queue_key
        self._client = None

    async def start(self) -> None:
        import redis.asyncio as redis  # pylint: disable=import-outside-toplevel

        self._client = redis.from_url(self.settings.redis_url, decode_responses=True)
        await self._client.ping()
        logger.info("redis_queue_started", redis_url=self.settings.redis_url, queue=self._queue_key)

    async def stop(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    async def enqueue(self, job_id: str, from_stage: str | None = None) -> None:
        if not self._client:
            raise RuntimeError("Redis queue client is not started")

        payload = build_queue_payload(job_id=job_id, from_stage=from_stage, attempt=0)
        await self._client.lpush(self._queue_key, payload)


def build_job_queue(orchestrator: JobOrchestrator | None = None) -> JobQueueBackend:
    settings = get_settings()
    if settings.queue_backend == "redis":
        return RedisJobQueue()
    if orchestrator is None:
        raise ValueError("In-process queue requires orchestrator instance")
    return InProcessJobQueue(orchestrator)
