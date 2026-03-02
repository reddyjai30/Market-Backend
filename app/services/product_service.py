from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.repositories.competitors import CompetitorRepository
from app.models.enums import SortBy


class ProductService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.repo = CompetitorRepository(db)

    async def list_competitors(
        self,
        job_id: str,
        page: int,
        page_size: int,
        brand: str | None,
        price_min: float | None,
        price_max: float | None,
        claims: list[str] | None,
        pack_size: str | None,
        sort_by: SortBy,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if brand:
            query["brand"] = brand
        if price_min is not None or price_max is not None:
            query["price"] = {}
            if price_min is not None:
                query["price"]["$gte"] = price_min
            if price_max is not None:
                query["price"]["$lte"] = price_max
        if claims:
            query["claims"] = {"$all": claims}
        if pack_size:
            query["pack_size"] = pack_size

        sort_map = {
            SortBy.SIMILARITY: [("similarity_score", -1)],
            SortBy.PRICE: [("price", 1)],
            SortBy.RATING: [("rating", -1)],
            SortBy.MARKET_RANK: [("market_rank", 1), ("search_rank", 1)],
        }
        sort = sort_map[sort_by]
        return await self.repo.list(job_id, query, sort, page, page_size)
