from __future__ import annotations

from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.repositories.base import BaseRepository


class InsightsRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db)
        self.collection = db.insights

    async def save(self, job_id: str, doc: dict[str, Any]) -> None:
        await self.collection.update_one(
            {"job_id": ObjectId(job_id)},
            {"$set": {"job_id": ObjectId(job_id), **doc}},
            upsert=True,
        )

    async def get(self, job_id: str) -> dict[str, Any] | None:
        return await self.collection.find_one({"job_id": ObjectId(job_id)})
