from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.constants import PIPELINE_STAGES
from app.core.metrics import JOB_CREATED
from app.core.time import utc_now
from app.db.repositories.jobs import JobRepository
from app.workers.orchestrator import JobOrchestrator
from app.workers.queue import JobQueueBackend


class JobService:
    def __init__(
        self,
        db: AsyncIOMotorDatabase,
        orchestrator: JobOrchestrator,
        queue_backend: JobQueueBackend,
    ):
        self.repo = JobRepository(db)
        self.orchestrator = orchestrator
        self.queue_backend = queue_backend

    async def create_and_dispatch(self, payload: dict[str, Any]) -> dict[str, Any]:
        job = await self.repo.create_job(payload)
        job_id = str(job["_id"])
        await self.queue_backend.enqueue(job_id)
        JOB_CREATED.inc()
        return {
            "job_id": job_id,
            "status": "queued",
            "created_at": job["created_at"],
        }

    async def get_status(self, job_id: str) -> dict[str, Any] | None:
        return await self.repo.get_job(job_id)

    async def list_jobs(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        return await self.repo.list_jobs(page=page, page_size=page_size, status=status)

    async def get_progress(self, job_id: str) -> dict[str, Any] | None:
        job = await self.repo.get_job(job_id)
        if not job:
            return None

        events = await self.repo.list_events(job_id)

        current_stage = job.get("current_stage")
        stages = []
        for stage in PIPELINE_STAGES:
            if job.get("status") in {"completed", "partial"}:
                stage_status = "done"
            elif current_stage is None:
                stage_status = "pending"
            elif stage == current_stage:
                stage_status = "running"
            elif PIPELINE_STAGES.index(stage) < PIPELINE_STAGES.index(current_stage):
                stage_status = "done"
            else:
                stage_status = "pending"

            stages.append(
                {
                    "stage": stage,
                    "status": stage_status,
                    "progress_pct": int(job.get("progress_pct", 0)),
                    "started_at": job.get("started_at"),
                    "finished_at": job.get("finished_at") if stage_status == "done" else None,
                }
            )

        return {
            "job_id": str(job["_id"]),
            "status": job.get("status"),
            "progress_pct": int(job.get("progress_pct", 0)),
            "current_stage": current_stage,
            "stages": stages,
            "logs": events,
        }

    async def retry_job(
        self,
        job_id: str,
        from_stage: str | None = None,
        only_failed_sources: bool = True,
    ) -> dict[str, Any]:
        job = await self.repo.get_job(job_id)
        if not job:
            raise ValueError("Job not found")

        if job.get("status") == "running" or self.orchestrator.is_running(job_id):
            return {
                "job_id": job_id,
                "status": "running",
                "message": "Job is already running",
            }

        if only_failed_sources and not from_stage:
            failures = job.get("partial_failures", [])
            if failures:
                first = failures[0]
                stage = first.get("stage")
                if stage in PIPELINE_STAGES:
                    from_stage = stage

        await self.repo.collection.update_one(
            {"_id": job["_id"]},
            {
                "$set": {
                    "status": "queued",
                    "progress_pct": 0,
                    "current_stage": from_stage,
                    "updated_at": utc_now(),
                    "started_at": None,
                    "finished_at": None,
                    "partial_failures": [],
                }
            },
        )
        await self.queue_backend.enqueue(job_id, from_stage=from_stage)

        return {
            "job_id": job_id,
            "status": "queued",
            "from_stage": from_stage,
        }
