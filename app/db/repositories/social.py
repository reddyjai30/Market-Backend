from __future__ import annotations

from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.repositories.base import BaseRepository


class SocialRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db)
        self.collection = db.social_items

    async def upsert_many(self, job_id: str, docs: list[dict[str, Any]]) -> None:
        if not docs:
            return

        oid = ObjectId(job_id)
        for doc in docs:
            social_id = doc["social_id"]
            await self.collection.update_one(
                {"job_id": oid, "social_id": social_id},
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
