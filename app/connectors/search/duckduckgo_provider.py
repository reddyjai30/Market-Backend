from __future__ import annotations

from typing import Any

from duckduckgo_search import DDGS

from app.connectors.base import Connector


class DuckDuckGoSearchProvider(Connector):
    async def health(self) -> dict[str, Any]:
        return {"provider": "duckduckgo", "ok": True}

    async def search(self, query: str, max_results: int = 20) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        with DDGS() as ddgs:
            for item in ddgs.text(query, max_results=max_results):
                rows.append(
                    {
                        "title": item.get("title"),
                        "url": item.get("href") or item.get("url"),
                        "snippet": item.get("body"),
                        "source": "duckduckgo",
                    }
                )
        return rows
