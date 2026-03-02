from __future__ import annotations

import re
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.repositories.social import SocialRepository
from app.models.enums import SocialSort
from app.utils.text import keyword_tokens


class SocialService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.repo = SocialRepository(db)

    async def list_social(
        self,
        job_id: str,
        page: int,
        page_size: int,
        query_text: str | None,
        sources: list[str] | None,
        sort: SocialSort,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if sources:
            query["source"] = {"$in": sources}
        if query_text:
            terms = keyword_tokens(query_text)[:4]
            if not terms:
                terms = [query_text.strip()]
            regexes = [{"$regex": re.escape(term), "$options": "i"} for term in terms if term]
            if regexes:
                query["$or"] = [{"title": pattern} for pattern in regexes] + [
                    {"text": pattern} for pattern in regexes
                ]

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
