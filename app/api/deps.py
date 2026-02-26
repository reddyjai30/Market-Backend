from __future__ import annotations

from fastapi import Depends, Request
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.mongodb import get_db
from app.services.job_service import JobService
from app.workers.orchestrator import JobOrchestrator


async def db_dep(db: AsyncIOMotorDatabase = Depends(get_db)) -> AsyncIOMotorDatabase:
    return db


def orchestrator_dep(request: Request) -> JobOrchestrator:
    return request.app.state.orchestrator


def job_service_dep(request: Request) -> JobService:
    return request.app.state.job_service
