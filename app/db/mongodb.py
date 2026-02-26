from __future__ import annotations

from collections.abc import AsyncIterator

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import get_settings


class MongoManager:
    def __init__(self) -> None:
        self._client: AsyncIOMotorClient | None = None
        self._db: AsyncIOMotorDatabase | None = None

    @property
    def db(self) -> AsyncIOMotorDatabase:
        if self._db is None:
            raise RuntimeError("Mongo DB not initialized")
        return self._db

    async def connect(self) -> None:
        settings = get_settings()
        self._client = AsyncIOMotorClient(settings.mongo_uri)
        self._db = self._client[settings.mongo_db]
        await self._ensure_indexes()

    async def disconnect(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None
            self._db = None

    async def _ensure_indexes(self) -> None:
        assert self._db is not None
        await self._db.jobs.create_index("status")
        await self._db.jobs.create_index("created_at")
        await self._db.job_events.create_index([("job_id", 1), ("timestamp", -1)])
        await self._db.competitors.create_index([("job_id", 1), ("similarity_score", -1)])
        await self._db.competitors.create_index([("job_id", 1), ("brand", 1)])
        await self._db.canonical_products.create_index([("job_id", 1), ("canonical_key", 1)], unique=True)
        await self._db.social_items.create_index([("job_id", 1), ("created_at", -1)])
        await self._db.html_snapshots.create_index([("job_id", 1), ("url", 1)])
        await self._db.html_snapshots.create_index([("domain", 1), ("_id", -1)])
        await self._db.source_controls.create_index("key", unique=True)
        await self._db.insights.create_index("job_id", unique=True)
        await self._db.trends.create_index("job_id", unique=True)


mongo = MongoManager()


async def get_db() -> AsyncIterator[AsyncIOMotorDatabase]:
    yield mongo.db
