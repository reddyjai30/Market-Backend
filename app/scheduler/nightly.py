from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.job_service import JobService

logger = get_logger(__name__)


class NightlyScheduler:
    def __init__(self, job_service: JobService):
        self.settings = get_settings()
        self.job_service = job_service
        self.scheduler: AsyncIOScheduler | None = None

    async def start(self) -> None:
        if not self.settings.enable_nightly:
            logger.info("nightly_scheduler_disabled")
            return

        trigger = CronTrigger.from_crontab(
            self.settings.nightly_cron,
            timezone=self.settings.nightly_timezone,
        )

        self.scheduler = AsyncIOScheduler(timezone=self.settings.nightly_timezone)
        self.scheduler.add_job(self._run_nightly_job, trigger=trigger, id="nightly-market-intel")
        self.scheduler.start()
        logger.info(
            "nightly_scheduler_started",
            cron=self.settings.nightly_cron,
            tz=self.settings.nightly_timezone,
        )

    async def stop(self) -> None:
        if self.scheduler:
            self.scheduler.shutdown(wait=False)
            self.scheduler = None

    async def _run_nightly_job(self) -> None:
        payload = {
            "product_idea": "Premium pasta authentic italian durum wheat",
            "keywords": ["premium pasta", "durum wheat", "authentic italian pasta"],
            "category": "pasta",
            "region": "US",
            "price_min": 2.0,
            "price_max": 12.0,
            "sources": {"ecommerce": True, "social": True},
        }
        created = await self.job_service.create_and_dispatch(payload)
        logger.info("nightly_job_dispatched", job_id=created["job_id"])
