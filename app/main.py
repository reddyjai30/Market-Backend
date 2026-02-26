from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers.admin import router as admin_router
from app.api.routers.health import router as health_router
from app.api.routers.jobs import router as jobs_router
from app.core.config import get_settings
from app.core.env_validation import validate_runtime_settings
from app.core.logging import configure_logging, get_logger
from app.core.metrics import MetricsMiddleware
from app.db.mongodb import mongo
from app.scheduler.nightly import NightlyScheduler
from app.services.job_service import JobService
from app.workers.orchestrator import JobOrchestrator
from app.workers.queue import build_job_queue

settings = get_settings()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    startup_warnings = validate_runtime_settings(settings)
    for warning in startup_warnings:
        logger.warning("startup_warning", warning=warning)

    await mongo.connect()

    orchestrator = JobOrchestrator(mongo.db)
    queue_backend = build_job_queue(orchestrator)
    await queue_backend.start()
    job_service = JobService(mongo.db, orchestrator, queue_backend)
    scheduler = NightlyScheduler(job_service)

    app.state.orchestrator = orchestrator
    app.state.job_service = job_service
    app.state.scheduler = scheduler
    app.state.queue_backend = queue_backend
    app.state.startup_warnings = startup_warnings
    app.state.llm_provider = settings.llm_provider
    app.state.app_version = settings.app_version

    await scheduler.start()
    logger.info("app_started", env=settings.app_env)

    yield

    await scheduler.stop()
    await queue_backend.stop()
    await mongo.disconnect()
    logger.info("app_stopped")


app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
app.add_middleware(MetricsMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix=settings.api_prefix)
app.include_router(jobs_router, prefix=settings.api_prefix)
app.include_router(admin_router, prefix=settings.api_prefix)
