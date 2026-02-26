from __future__ import annotations

from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.repositories.base import BaseRepository


class CanonicalProductRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db)
        self.collection = db.canonical_products

    async def upsert_many(self, job_id: str, docs: list[dict[str, Any]]) -> None:
        oid = ObjectId(job_id)
        for doc in docs:
            key = doc["canonical_key"]
            await self.collection.update_one(
                {"job_id": oid, "canonical_key": key},
                {"$set": {**doc, "job_id": oid}},
                upsert=True,
            )
