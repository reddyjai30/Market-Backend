from __future__ import annotations

from hashlib import sha1
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.repositories.base import BaseRepository


class SnapshotRepository(BaseRepository):
    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db)
        self.collection = db.html_snapshots

    async def save_snapshot(
        self,
        job_id: str,
        url: str,
        domain: str,
        html: str,
        status_code: int,
    ) -> None:
        digest = sha1(html.encode("utf-8", errors="ignore")).hexdigest()
        doc = {
            "job_id": ObjectId(job_id),
            "url": url,
            "domain": domain,
            "status_code": status_code,
            "html_sha1": digest,
            "html": html,
        }
        await self.collection.insert_one(doc)

    async def list(
        self,
        job_id: str,
        domain: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {"job_id": ObjectId(job_id)}
        if domain:
            query["domain"] = domain
        total = await self.collection.count_documents(query)
        cursor = (
            self.collection.find(query, {"html": 0})
            .sort("_id", -1)
            .skip((page - 1) * page_size)
            .limit(page_size)
        )
        rows = await cursor.to_list(length=page_size)
        return rows, total
