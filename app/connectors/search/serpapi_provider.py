from __future__ import annotations

from typing import Any

import httpx

from app.connectors.base import Connector
from app.core.config import get_settings


def _detect_currency(value: Any) -> str | None:
    if not isinstance(value, str):
        return None

    for prefix, currency in (("$", "USD"), ("€", "EUR"), ("£", "GBP"), ("₹", "INR")):
        if value.strip().startswith(prefix):
            return currency
    return None


class SerpAPISearchProvider(Connector):
    def __init__(self) -> None:
        self.settings = get_settings()

    async def health(self) -> dict[str, Any]:
        return {
            "provider": "serpapi",
            "ok": bool(self.settings.serpapi_api_key),
            "configured": bool(self.settings.serpapi_api_key),
        }

    async def search(self, query: str, max_results: int = 20) -> list[dict[str, Any]]:
        if not self.settings.serpapi_api_key:
            return []

        params = {
            "engine": self.settings.serpapi_engine,
            "q": query,
            "api_key": self.settings.serpapi_api_key,
            "num": max_results,
            "hl": "en",
            "gl": "us",
        }
        if self.settings.serpapi_tbm:
            params["tbm"] = self.settings.serpapi_tbm

        async with httpx.AsyncClient(timeout=self.settings.http_timeout_seconds) as client:
            response = await client.get(self.settings.serpapi_search_url, params=params)
            response.raise_for_status()
            payload = response.json()

        rows: list[dict[str, Any]] = []
        rank = 1

        for item in payload.get("shopping_results", []) or []:
            if not isinstance(item, dict):
                continue
            url = item.get("link") or item.get("product_link")
            if not url:
                continue
            price_display = item.get("price")
            extracted_price = item.get("extracted_price")
            source_name = item.get("source")
            rating = item.get("rating")
            reviews = item.get("reviews")
            rows.append(
                {
                    "title": item.get("title"),
                    "url": url,
                    "snippet": " | ".join(
                        str(part)
                        for part in (source_name, price_display or extracted_price, item.get("location"))
                        if part not in (None, "")
                    )
                    or item.get("description"),
                    "description": item.get("description") or source_name,
                    "price": extracted_price,
                    "currency": _detect_currency(price_display),
                    "image_url": item.get("thumbnail"),
                    "rating": rating,
                    "review_count": reviews,
                    "market_rank": rank,
                    "market_rank_source": source_name or "serpapi shopping",
                    "store_name": source_name,
                    "source": "serpapi",
                    "rank": rank,
                }
            )
            rank += 1
            if len(rows) >= max_results:
                return rows[:max_results]

        for item in payload.get("organic_results", []) or []:
            if not isinstance(item, dict):
                continue
            url = item.get("link") or item.get("url")
            if not url:
                continue
            rows.append(
                {
                    "title": item.get("title"),
                    "url": url,
                    "snippet": item.get("snippet"),
                    "description": item.get("snippet"),
                    "image_url": item.get("thumbnail"),
                    "source": "serpapi",
                    "rank": rank,
                }
            )
            rank += 1
            if len(rows) >= max_results:
                break

        return rows[:max_results]
