from __future__ import annotations

from typing import Any

import httpx

from app.connectors.base import Connector
from app.core.config import get_settings


class RapidAPISearchProvider(Connector):
    def __init__(self) -> None:
        self.settings = get_settings()
        self._disabled = False

    async def health(self) -> dict[str, Any]:
        return {
            "provider": "rapidapi",
            "ok": bool(self.settings.rapidapi_key),
            "configured": bool(self.settings.rapidapi_key),
        }

    async def search(self, query: str, max_results: int = 20) -> list[dict[str, Any]]:
        if self._disabled or not self.settings.rapidapi_key:
            return []

        headers = {
            "x-rapidapi-key": self.settings.rapidapi_key,
            "x-rapidapi-host": self.settings.rapidapi_host or "",
        }
        params = {
            "query": query,
            "limit": max_results,
        }

        async with httpx.AsyncClient(timeout=self.settings.http_timeout_seconds) as client:
            response = await client.get(
                self.settings.rapidapi_search_url,
                headers=headers,
                params=params,
            )
            if response.status_code in {401, 403}:
                self._disabled = True
                return []
            response.raise_for_status()
            payload = response.json()

        items = self._extract_rows(payload)
        rows: list[dict[str, Any]] = []
        for idx, item in enumerate(items[:max_results], start=1):
            url = item.get("url") or item.get("link") or item.get("href")
            if not url:
                continue
            rows.append(
                {
                    "title": item.get("title") or item.get("name"),
                    "url": url,
                    "snippet": item.get("snippet") or item.get("description") or item.get("body"),
                    "source": "rapidapi",
                    "rank": idx,
                }
            )
        return rows

    @staticmethod
    def _extract_rows(payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if not isinstance(payload, dict):
            return []

        for key in ("data", "items", "results", "result", "organic_results"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]

        if isinstance(payload.get("data"), dict):
            nested = payload["data"]
            for key in ("items", "results"):
                value = nested.get(key)
                if isinstance(value, list):
                    return [item for item in value if isinstance(item, dict)]

        return []
