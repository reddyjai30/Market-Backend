from __future__ import annotations

from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.repositories.base import BaseRepository


class CompetitorRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db)
        self.collection = db.competitors

    async def upsert_many(self, job_id: str, docs: list[dict[str, Any]]) -> None:
        if not docs:
            return

        oid = ObjectId(job_id)
        for doc in docs:
            competitor_id = doc["competitor_id"]
            await self.collection.update_one(
                {"job_id": oid, "competitor_id": competitor_id},
                {"$set": {**doc, "job_id": oid}},
                upsert=True,
            )

    async def list(
        self,
        job_id: str,
        query: dict[str, Any],
        sort: list[tuple[str, int]],
        page: int,
        page_size: int,
    ) -> tuple[list[dict[str, Any]], int]:
        oid = ObjectId(job_id)
        mongo_query = {"job_id": oid, **query}
        total = await self.collection.count_documents(mongo_query)

        cursor = (
            self.collection.find(mongo_query)
            .sort(sort)
            .skip((page - 1) * page_size)
            .limit(page_size)
        )
        items = await cursor.to_list(length=page_size)
        return items, total

    async def top_by_similarity(self, job_id: str, limit: int = 10) -> list[dict[str, Any]]:
        cursor = (
            self.collection.find({"job_id": ObjectId(job_id)})
            .sort("similarity_score", -1)
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def aggregate_claims(self, job_id: str) -> list[dict[str, Any]]:
        pipeline = [
            {"$match": {"job_id": ObjectId(job_id)}},
            {"$unwind": "$claims"},
            {"$group": {"_id": "$claims", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        return await self.collection.aggregate(pipeline).to_list(length=100)
