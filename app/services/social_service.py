from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.repositories.social import SocialRepository
from app.models.enums import SocialSort


class SocialService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.repo = SocialRepository(db)

    async def list_social(
        self,
        job_id: str,
        page: int,
        page_size: int,
        sources: list[str] | None,
        sort: SocialSort,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if sources:
            query["source"] = {"$in": sources}

        sort_map = {
            SocialSort.LATEST: [("created_at", -1)],
            SocialSort.ENGAGED: [
                ("engagement.likes", -1),
                ("engagement.comments", -1),
                ("engagement.views", -1),
            ],
            SocialSort.RELEVANT: [("relevance_score", -1)],
        }

        return await self.repo.list(job_id, query, sort_map[sort], page, page_size)
