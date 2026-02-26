from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.repositories.trends import TrendsRepository


class TrendService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.repo = TrendsRepository(db)

    async def get(self, job_id: str) -> dict | None:
        return await self.repo.get(job_id)
