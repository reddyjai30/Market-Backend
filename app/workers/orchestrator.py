from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.constants import (
    JOB_STATUS_COMPLETED,
    JOB_STATUS_FAILED,
    JOB_STATUS_PARTIAL,
    PIPELINE_STAGES,
    STAGE_PROGRESS,
)
from app.core.logging import get_logger
from app.core.metrics import JOB_FAILED
from app.db.repositories.jobs import JobRepository
from app.workers.stages import PipelineContext
from app.workers.stages.canonicalization import run_canonicalization
from app.workers.stages.ecommerce_discovery import run_ecommerce_discovery
from app.workers.stages.extraction_normalization import run_extraction_normalization
from app.workers.stages.insights_matrix import run_insights_matrix
from app.workers.stages.query_expansion import run_query_expansion
from app.workers.stages.similarity_scoring import run_similarity_scoring
from app.workers.stages.social_search import run_social_search
from app.workers.stages.trends_timeline import run_trends_timeline

logger = get_logger(__name__)

StageFn = Callable[[PipelineContext], Awaitable[dict[str, Any]]]

STAGE_RUNNERS: dict[str, StageFn] = {
    "query_expansion": run_query_expansion,
    "ecommerce_discovery": run_ecommerce_discovery,
    "extraction_normalization": run_extraction_normalization,
    "canonicalization": run_canonicalization,
    "similarity_scoring": run_similarity_scoring,
    "insights_matrix": run_insights_matrix,
    "social_search": run_social_search,
    "trends_timeline": run_trends_timeline,
}

CRITICAL_STAGES = {
    "query_expansion",
    "ecommerce_discovery",
    "extraction_normalization",
    "canonicalization",
    "similarity_scoring",
    "insights_matrix",
}


class JobOrchestrator:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.repo = JobRepository(db)
        self.tasks: dict[str, asyncio.Task] = {}

    def is_running(self, job_id: str) -> bool:
        task = self.tasks.get(job_id)
        return bool(task and not task.done())

    def dispatch(self, job_id: str, from_stage: str | None = None) -> None:
        if self.is_running(job_id):
            return
        task = asyncio.create_task(self.run_job(job_id, from_stage=from_stage))
        self.tasks[job_id] = task

    async def run_job(self, job_id: str, from_stage: str | None = None) -> str:
        return await self._run_job(job_id, from_stage=from_stage)

    async def _run_job(self, job_id: str, from_stage: str | None = None) -> str:
        try:
            job = await self.repo.get_job(job_id)
            if not job:
                return "not_found"

            await self.repo.set_running(job_id)
            await self.repo.write_event(job_id, "pipeline", "Job started")

            ctx = PipelineContext(db=self.db, job_id=job_id, request=job["request"])

            stages = list(PIPELINE_STAGES)
            if from_stage and from_stage in stages:
                stages = stages[stages.index(from_stage) :]

            for stage in stages:
                runner = STAGE_RUNNERS[stage]
                await self.repo.update_stage(job_id, stage, STAGE_PROGRESS[stage], status="running")
                await self.repo.write_event(job_id, stage, f"Stage started: {stage}")

                try:
                    result = await runner(ctx)
                    await self.repo.write_event(
                        job_id,
                        stage,
                        f"Stage completed: {stage}",
                        meta=result,
                    )

                    for fail in result.get("failures", []):
                        await self.repo.add_partial_failure(
                            job_id,
                            stage,
                            fail.get("error", "unknown"),
                            source=fail.get("source"),
                            retryable=True,
                        )
                        await self.repo.write_event(
                            job_id,
                            stage,
                            f"Partial failure from {fail.get('source')}: {fail.get('error')}",
                            level="warning",
                            meta=fail,
                        )
                except Exception as exc:
                    error_text = str(exc)
                    await self.repo.add_partial_failure(job_id, stage, error_text)
                    await self.repo.write_event(
                        job_id,
                        stage,
                        f"Stage failed: {error_text}",
                        level="error",
                    )

                    if stage in CRITICAL_STAGES:
                        await self.repo.fail_job(job_id, error_text)
                        JOB_FAILED.inc()
                        await self.repo.write_event(job_id, "pipeline", "Job failed", level="error")
                        return JOB_STATUS_FAILED

            finished_job = await self.repo.get_job(job_id)
            partial_failures = (finished_job or {}).get("partial_failures", [])
            final_status = JOB_STATUS_PARTIAL if partial_failures else JOB_STATUS_COMPLETED

            summary = {
                "queries": len(ctx.state.get("expanded_queries", [])),
                "discovered_urls": len(ctx.state.get("candidate_urls", [])),
                "competitors": len(ctx.state.get("competitors", [])),
                "canonical_groups": len(
                    {c.get("canonical_key") for c in ctx.state.get("competitors", []) if c.get("canonical_key")}
                ),
                "social_items": len(ctx.state.get("social_items", [])),
            }

            await self.repo.complete_job(job_id, summary=summary, status=final_status)
            await self.repo.write_event(job_id, "pipeline", f"Job finished with status={final_status}")
            return final_status
        except Exception as exc:  # noqa: BLE001
            logger.exception("job_orchestrator_error", job_id=job_id, error=str(exc))
            await self.repo.fail_job(job_id, str(exc))
            JOB_FAILED.inc()
            return JOB_STATUS_FAILED
        finally:
            self.tasks.pop(job_id, None)
