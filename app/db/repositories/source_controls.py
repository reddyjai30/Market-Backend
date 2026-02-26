from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.time import utc_now
from app.db.repositories.base import BaseRepository


class SourceControlRepository(BaseRepository):
    KEY = "global"

    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db)
        self.collection = db.source_controls

    async def get(self) -> dict:
        await self.collection.update_one(
            {"key": self.KEY},
            {
                "$setOnInsert": {
                    "key": self.KEY,
                    "ecommerce_enabled": True,
                    "social_enabled": True,
                    "reddit_enabled": True,
                    "youtube_enabled": True,
                    "updated_at": utc_now(),
                }
            },
            upsert=True,
        )
        doc = await self.collection.find_one({"key": self.KEY})
        return doc or {}

    async def update(self, updates: dict) -> dict:
        await self.collection.update_one(
            {"key": self.KEY},
            {"$set": {**updates, "updated_at": utc_now()}},
            upsert=True,
        )
        return await self.get()
