from __future__ import annotations

import asyncio
import contextlib
import json
import signal
import time
from typing import Any

from app.core.config import get_settings
from app.core.constants import JOB_STATUS_FAILED
from app.core.logging import configure_logging, get_logger
from app.core.metrics import JOB_DEAD_LETTERED, JOB_REQUEUED
from app.core.time import utc_now
from app.db.mongodb import mongo
from app.db.repositories.jobs import JobRepository
from app.workers.orchestrator import JobOrchestrator

logger = get_logger(__name__)


class RedisWorker:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._redis = None
        self._stop_event = asyncio.Event()
        self._tasks: list[asyncio.Task] = []

        self.orchestrator: JobOrchestrator | None = None
        self.repo: JobRepository | None = None

    @property
    def queue_key(self) -> str:
        return self.settings.redis_queue_key

    @property
    def processing_key(self) -> str:
        return self.settings.redis_processing_queue_key

    @property
    def delayed_key(self) -> str:
        return self.settings.redis_delayed_queue_key

    @property
    def dead_letter_key(self) -> str:
        return self.settings.redis_dead_letter_queue_key

    async def start(self) -> None:
        import redis.asyncio as redis  # pylint: disable=import-outside-toplevel

        if not self.settings.redis_url:
            raise RuntimeError("REDIS_URL is required for redis worker")

        await mongo.connect()
        self.orchestrator = JobOrchestrator(mongo.db)
        self.repo = JobRepository(mongo.db)

        self._redis = redis.from_url(self.settings.redis_url, decode_responses=True)
        await self._redis.ping()

        if self.settings.worker_recover_processing_on_startup:
            recovered = await self._recover_processing_messages()
            if recovered:
                logger.warning("worker_recovered_processing_messages", count=recovered)

        self._tasks.append(asyncio.create_task(self._promote_delayed_loop()))
        for index in range(self.settings.worker_concurrency):
            self._tasks.append(asyncio.create_task(self._consume_loop(index)))

        logger.info(
            "redis_worker_started",
            redis_url=self.settings.redis_url,
            queue=self.queue_key,
            processing=self.processing_key,
            delayed=self.delayed_key,
            dead_letter=self.dead_letter_key,
            concurrency=self.settings.worker_concurrency,
        )

    async def stop(self) -> None:
        self._stop_event.set()
        for task in self._tasks:
            task.cancel()
        for task in self._tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self._tasks = []

        if self._redis:
            await self._redis.aclose()
            self._redis = None

        await mongo.disconnect()
        logger.info("redis_worker_stopped")

    def request_stop(self) -> None:
        self._stop_event.set()

    async def _consume_loop(self, worker_index: int) -> None:
        while not self._stop_event.is_set():
            try:
                raw = await self._redis.brpoplpush(
                    self.queue_key,
                    self.processing_key,
                    timeout=self.settings.worker_poll_timeout_seconds,
                )
                if raw is None:
                    continue
                await self._process_message(raw, worker_index)
            except asyncio.CancelledError:
                break
            except Exception as exc:  # noqa: BLE001
                logger.warning("redis_worker_consume_error", error=str(exc), worker_index=worker_index)

    async def _process_message(self, raw: str, worker_index: int) -> None:
        payload = self._decode_payload(raw)
        if payload is None:
            await self._ack(raw)
            logger.warning("redis_worker_dropped_invalid_payload")
            return

        job_id = str(payload.get("job_id", "")).strip()
        from_stage = payload.get("from_stage")
        if not job_id:
            await self._ack(raw)
            logger.warning("redis_worker_dropped_missing_job_id")
            return

        attempt = max(int(payload.get("attempt", 0)), 0)
        await self._write_event_safe(
            job_id,
            "pipeline",
            f"Worker picked job (attempt={attempt}, worker={worker_index})",
        )

        if not self.orchestrator:
            raise RuntimeError("Worker orchestrator is not initialized")
        status = await self.orchestrator.run_job(job_id, from_stage=from_stage)
        if status == JOB_STATUS_FAILED:
            await self._retry_or_dead_letter(raw, payload, "job failed")
            return

        await self._ack(raw)
        await self._write_event_safe(
            job_id,
            "pipeline",
            f"Worker acknowledged job with status={status}",
        )

    async def _retry_or_dead_letter(self, raw: str, payload: dict[str, Any], reason: str) -> None:
        await self._ack(raw)

        attempts = max(int(payload.get("attempt", 0)), 0) + 1
        job_id = str(payload.get("job_id", "")).strip()
        payload["attempt"] = attempts
        payload["last_error"] = reason
        payload["last_failed_at"] = utc_now().isoformat()
        encoded = json.dumps(payload)

        if attempts > self.settings.worker_retry_max_attempts:
            await self._redis.lpush(self.dead_letter_key, encoded)
            JOB_DEAD_LETTERED.inc()
            await self._write_event_safe(
                job_id,
                "pipeline",
                f"Moved job to dead-letter queue after {attempts} attempts",
                level="error",
                meta={"reason": reason},
            )
            logger.error("redis_worker_dead_lettered", job_id=job_id, attempts=attempts, reason=reason)
            return

        delay_seconds = self._backoff_seconds(attempts)
        schedule_at = time.time() + delay_seconds
        await self._redis.zadd(self.delayed_key, {encoded: schedule_at})
        JOB_REQUEUED.inc()
        await self._write_event_safe(
            job_id,
            "pipeline",
            f"Scheduled retry attempt={attempts} in {delay_seconds}s",
            level="warning",
            meta={"reason": reason},
        )

        logger.warning(
            "redis_worker_retry_scheduled",
            job_id=job_id,
            attempts=attempts,
            delay_seconds=delay_seconds,
            reason=reason,
        )

    async def _promote_delayed_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                moved = await self._promote_due_messages()
                if moved:
                    logger.info("redis_worker_promoted_delayed_messages", count=moved)
            except asyncio.CancelledError:
                break
            except Exception as exc:  # noqa: BLE001
                logger.warning("redis_worker_promote_error", error=str(exc))
            await asyncio.sleep(self.settings.worker_delayed_promote_interval_seconds)

    async def _promote_due_messages(self) -> int:
        now_ts = time.time()
        items = await self._redis.zrangebyscore(
            self.delayed_key,
            min="-inf",
            max=now_ts,
            start=0,
            num=self.settings.worker_promote_batch_size,
        )
        moved = 0
        for raw in items:
            removed = await self._redis.zrem(self.delayed_key, raw)
            if removed:
                await self._redis.lpush(self.queue_key, raw)
                moved += 1
        return moved

    async def _recover_processing_messages(self) -> int:
        moved = 0
        while True:
            raw = await self._redis.rpoplpush(self.processing_key, self.queue_key)
            if raw is None:
                break
            moved += 1
        return moved

    async def _ack(self, raw: str) -> None:
        await self._redis.lrem(self.processing_key, 1, raw)

    @staticmethod
    def _decode_payload(raw: str) -> dict[str, Any] | None:
        try:
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                return None
            return payload
        except json.JSONDecodeError:
            return None

    def _backoff_seconds(self, attempt: int) -> int:
        base = self.settings.worker_retry_base_delay_seconds
        delay = base * (2 ** max(0, attempt - 1))
        return min(delay, self.settings.worker_retry_max_delay_seconds)

    async def _write_event_safe(
        self,
        job_id: str,
        stage: str,
        message: str,
        level: str = "info",
        meta: dict[str, Any] | None = None,
    ) -> None:
        if not self.repo:
            return
        try:
            await self.repo.write_event(job_id, stage, message, level=level, meta=meta)
        except Exception as exc:  # noqa: BLE001
            logger.warning("redis_worker_write_event_failed", job_id=job_id, error=str(exc))


async def run_worker_forever() -> None:
    configure_logging()
    worker = RedisWorker()
    await worker.start()

    shutdown_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    def _handle_shutdown() -> None:
        worker.request_stop()
        shutdown_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, _handle_shutdown)

    await shutdown_event.wait()
    await worker.stop()


def main() -> None:
    asyncio.run(run_worker_forever())


if __name__ == "__main__":
    main()
