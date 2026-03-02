from __future__ import annotations

import warnings
from typing import Any

try:
    from ddgs import DDGS
    _USING_LEGACY_DDGS = False
except ImportError:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        from duckduckgo_search import DDGS
    _USING_LEGACY_DDGS = True

from app.connectors.base import Connector


class DuckDuckGoSearchProvider(Connector):
    async def health(self) -> dict[str, Any]:
        return {"provider": "duckduckgo", "ok": True}

    async def search(self, query: str, max_results: int = 20) -> list[dict[str, Any]]:
        if _USING_LEGACY_DDGS:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                return self._search_sync(query, max_results)
        return self._search_sync(query, max_results)

    @staticmethod
    def _search_sync(query: str, max_results: int) -> list[dict[str, Any]]:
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
