from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings
from app.core.time import utc_now
from app.db.repositories.base import BaseRepository


class SourceControlRepository(BaseRepository):
    KEY = "global"
    ALLOWED_DISCOVERY_PROVIDERS = {"serpapi", "duckduckgo", "rapidapi"}

    def __init__(self, db: AsyncIOMotorDatabase):
        super().__init__(db)
        self.collection = db.source_controls
        self.settings = get_settings()

    @staticmethod
    def _normalize_string_list(values: object) -> list[str]:
        if not isinstance(values, list):
            return []

        normalized: list[str] = []
        for item in values:
            text = str(item or "").strip().lower()
            if text and text not in normalized:
                normalized.append(text)
        return normalized

    def _normalize_provider_list(self, values: object) -> list[str]:
        normalized = self._normalize_string_list(values)
        return [item for item in normalized if item in self.ALLOWED_DISCOVERY_PROVIDERS]

    def _defaults(self) -> dict:
        return {
            "key": self.KEY,
            "ecommerce_enabled": True,
            "social_enabled": True,
            "reddit_enabled": True,
            "youtube_enabled": True,
            "discovery_search_providers": list(self.settings.discovery_providers),
            "discovery_site_domains": list(self.settings.discovery_domains),
            "updated_at": utc_now(),
        }

    async def get(self) -> dict:
        defaults = self._defaults()
        await self.collection.update_one(
            {"key": self.KEY},
            {"$setOnInsert": defaults},
            upsert=True,
        )
        doc = await self.collection.find_one({"key": self.KEY})
        raw = doc or {}
        return {
            "key": self.KEY,
            "ecommerce_enabled": bool(raw.get("ecommerce_enabled", defaults["ecommerce_enabled"])),
            "social_enabled": bool(raw.get("social_enabled", defaults["social_enabled"])),
            "reddit_enabled": bool(raw.get("reddit_enabled", defaults["reddit_enabled"])),
            "youtube_enabled": bool(raw.get("youtube_enabled", defaults["youtube_enabled"])),
            "discovery_search_providers": self._normalize_provider_list(
                raw.get("discovery_search_providers", defaults["discovery_search_providers"])
            ),
            "discovery_site_domains": self._normalize_string_list(
                raw.get("discovery_site_domains", defaults["discovery_site_domains"])
            ),
            "updated_at": raw.get("updated_at"),
        }

    async def update(self, updates: dict) -> dict:
        payload = dict(updates)
        if "discovery_search_providers" in payload:
            payload["discovery_search_providers"] = self._normalize_provider_list(
                payload["discovery_search_providers"]
            )
        if "discovery_site_domains" in payload:
            payload["discovery_site_domains"] = self._normalize_string_list(
                payload["discovery_site_domains"]
            )

        await self.collection.update_one(
            {"key": self.KEY},
            {"$set": {**payload, "updated_at": utc_now()}},
            upsert=True,
        )
        return await self.get()
