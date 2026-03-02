from __future__ import annotations

from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.time import utc_now
from app.db.repositories.base import BaseRepository


class JobRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db)
        self.collection = db.jobs
        self.events = db.job_events

    async def create_job(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "status": "queued",
            "progress_pct": 0,
            "current_stage": None,
            "request": payload,
            "created_at": now,
            "updated_at": now,
            "started_at": None,
            "finished_at": None,
            "summary": {},
            "partial_failures": [],
        }
        result = await self.collection.insert_one(doc)
        doc["_id"] = result.inserted_id
        return doc

    async def get_job(self, job_id: str) -> dict[str, Any] | None:
        if not ObjectId.is_valid(job_id):
            return None
        return await self.collection.find_one({"_id": ObjectId(job_id)})

    async def list_jobs(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if status:
            query["status"] = status

        skip = max(page - 1, 0) * page_size
        cursor = self.collection.find(query).sort("created_at", -1).skip(skip).limit(page_size)
        items = await cursor.to_list(length=page_size)
        total = await self.collection.count_documents(query)
        return items, total

    async def set_running(self, job_id: str) -> None:
        now = utc_now()
        await self.collection.update_one(
            {"_id": ObjectId(job_id)},
            {
                "$set": {
                    "status": "running",
                    "started_at": now,
                    "updated_at": now,
                }
            },
        )

    async def update_stage(
        self,
        job_id: str,
        stage: str,
        progress_pct: int,
        status: str = "running",
    ) -> None:
        await self.collection.update_one(
            {"_id": ObjectId(job_id)},
            {
                "$set": {
                    "current_stage": stage,
                    "progress_pct": progress_pct,
                    "status": status,
                    "updated_at": utc_now(),
                }
            },
        )

    async def complete_job(self, job_id: str, summary: dict[str, Any], status: str = "completed") -> None:
        now = utc_now()
        await self.collection.update_one(
            {"_id": ObjectId(job_id)},
            {
                "$set": {
                    "status": status,
                    "progress_pct": 100,
                    "current_stage": "completed",
                    "summary": summary,
                    "finished_at": now,
                    "updated_at": now,
                }
            },
        )

    async def fail_job(self, job_id: str, error: str) -> None:
        now = utc_now()
        await self.collection.update_one(
            {"_id": ObjectId(job_id)},
            {
                "$set": {
                    "status": "failed",
                    "finished_at": now,
                    "updated_at": now,
                },
                "$push": {
                    "partial_failures": {
                        "stage": "pipeline",
                        "source": None,
                        "error": error,
                        "retryable": True,
                    }
                },
            },
        )

    async def add_partial_failure(
        self,
        job_id: str,
        stage: str,
        error: str,
        source: str | None = None,
        retryable: bool = True,
    ) -> None:
        await self.collection.update_one(
            {"_id": ObjectId(job_id)},
            {
                "$push": {
                    "partial_failures": {
                        "stage": stage,
                        "source": source,
                        "error": error,
                        "retryable": retryable,
                    }
                },
                "$set": {"updated_at": utc_now()},
            },
        )

    async def write_event(
        self,
        job_id: str,
        stage: str,
        message: str,
        level: str = "info",
        meta: dict[str, Any] | None = None,
    ) -> None:
        await self.events.insert_one(
            {
                "job_id": ObjectId(job_id),
                "timestamp": utc_now(),
                "stage": stage,
                "level": level,
                "message": message,
                "meta": meta or {},
            }
        )

    async def list_events(self, job_id: str, limit: int = 200) -> list[dict[str, Any]]:
        cursor = self.events.find({"job_id": ObjectId(job_id)}).sort("timestamp", 1).limit(limit)
        return await cursor.to_list(length=limit)
