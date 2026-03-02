from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx

from app.connectors.base import Connector
from app.connectors.search.duckduckgo_provider import DuckDuckGoSearchProvider
from app.core.config import get_settings


class RedditApiConnector(Connector):
    TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
    SEARCH_URL = "https://oauth.reddit.com/r/all/search"
    PUBLIC_SEARCH_URL = "https://www.reddit.com/search.json"

    def __init__(self) -> None:
        self.settings = get_settings()

    async def health(self) -> dict[str, Any]:
        oauth_ok = bool(self.settings.reddit_client_id and self.settings.reddit_client_secret)
        return {
            "source": "reddit",
            "configured": True,
            "oauth_configured": oauth_ok,
            "mode": "oauth_plus_public" if oauth_ok else "public_json_fallback",
        }

    async def _token(self) -> str:
        if not (self.settings.reddit_client_id and self.settings.reddit_client_secret):
            raise RuntimeError("Reddit credentials are not configured")

        auth = (self.settings.reddit_client_id, self.settings.reddit_client_secret)
        data = {"grant_type": "client_credentials"}
        headers = {"User-Agent": self.settings.reddit_user_agent}

        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(self.TOKEN_URL, data=data, auth=auth, headers=headers)
            resp.raise_for_status()
            payload = resp.json()
            return payload["access_token"]

    async def search(self, query: str, limit: int = 25, sort: str = "relevance") -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []

        if self.settings.reddit_client_id and self.settings.reddit_client_secret:
            try:
                oauth_items = await self._search_oauth(query, limit=limit, sort=sort)
                self._extend_unique(items, oauth_items, limit)
            except Exception:  # noqa: BLE001
                pass

        if len(items) < limit:
            try:
                public_items = await self._search_public_json(query, limit=limit, sort=sort)
                self._extend_unique(items, public_items, limit)
            except Exception:  # noqa: BLE001
                pass

        if len(items) < limit:
            fallback_items = await self._search_fallback(query, limit)
            self._extend_unique(items, fallback_items, limit)

        return items[:limit]

    async def _search_oauth(
        self,
        query: str,
        limit: int = 25,
        sort: str = "relevance",
    ) -> list[dict[str, Any]]:
        token = await self._token()
        headers = {
            "Authorization": f"Bearer {token}",
            "User-Agent": self.settings.reddit_user_agent,
        }
        params = {
            "q": query,
            "limit": min(limit, 100),
            "sort": sort,
            "restrict_sr": False,
            "include_over_18": False,
            "type": "link",
        }

        async with httpx.AsyncClient(timeout=20, headers=headers) as client:
            resp = await client.get(self.SEARCH_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()

        items: list[dict[str, Any]] = []
        for child in payload.get("data", {}).get("children", []):
            data = child.get("data", {})
            item = self._normalize_item(
                data,
                source_label="Reddit",
                source_variant="api",
            )
            if item:
                items.append(item)
        return items

    async def _search_public_json(
        self,
        query: str,
        limit: int = 25,
        sort: str = "relevance",
    ) -> list[dict[str, Any]]:
        params = {
            "q": query,
            "limit": min(limit, 100),
            "sort": sort,
            "raw_json": "1",
        }
        if sort in {"new", "top", "comments"}:
            params["t"] = "day"

        headers = {
            "User-Agent": self.settings.reddit_user_agent,
            "Accept": "application/json",
        }

        async with httpx.AsyncClient(timeout=20, headers=headers) as client:
            resp = await client.get(self.PUBLIC_SEARCH_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()

        items: list[dict[str, Any]] = []
        for child in payload.get("data", {}).get("children", []):
            data = child.get("data", {})
            item = self._normalize_item(
                data,
                source_label="Reddit (public)",
                source_variant="public",
            )
            if item:
                items.append(item)
        return items

    async def _search_fallback(self, query: str, limit: int) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        seen: set[str] = set()
        search_queries = [
            f"site:reddit.com/r {query}".strip(),
            f"site:reddit.com {query}".strip(),
        ]

        for search_query in search_queries:
            rows = await DuckDuckGoSearchProvider().search(search_query, max_results=max(limit * 2, 10))
            for row in rows:
                url = row.get("url")
                if not self._is_reddit_link(url):
                    continue

                canonical_url = self._canonical_url(str(url))
                if canonical_url in seen:
                    continue
                seen.add(canonical_url)

                image_url = row.get("image_url")
                items.append(
                    {
                        "social_id": self._fallback_social_id(canonical_url),
                        "source": "reddit",
                        "source_label": "Reddit (web)",
                        "source_variant": "web",
                        "title": row.get("title") or "",
                        "text": row.get("snippet") or row.get("description") or "",
                        "thumbnail_url": image_url,
                        "image_url": image_url,
                        "author": None,
                        "permalink": canonical_url,
                        "created_at": None,
                        "engagement": {
                            "likes": 0,
                            "comments": 0,
                            "shares": 0,
                            "views": 0,
                        },
                    }
                )
                if len(items) >= limit:
                    return items

        return items

    @staticmethod
    def _is_reddit_link(url: Any) -> bool:
        if not isinstance(url, str) or not url:
            return False
        parsed = urlparse(url)
        host = (parsed.netloc or "").lower()
        if host.startswith("www."):
            host = host[4:]
        if host not in {"reddit.com", "old.reddit.com", "np.reddit.com"}:
            return False
        return "/r/" in parsed.path

    @staticmethod
    def _canonical_url(url: str) -> str:
        parsed = urlparse(url)
        scheme = parsed.scheme or "https"
        host = (parsed.netloc or "reddit.com").lower()
        if host.startswith("www."):
            host = host[4:]
        path = parsed.path.rstrip("/")
        return f"{scheme}://{host}{path}"

    @staticmethod
    def _fallback_social_id(url: str) -> str:
        parsed = urlparse(url)
        path = parsed.path.strip("/").replace("/", ":") or "unknown"
        return f"reddit:web:{path[:160]}"

    @staticmethod
    def _normalize_thumbnail(value: Any) -> str | None:
        if not isinstance(value, str):
            return None
        clean = value.strip()
        if not clean or clean in {"self", "default", "nsfw", "spoiler"}:
            return None
        if clean.startswith("http://") or clean.startswith("https://"):
            return clean
        return None

    def _normalize_item(
        self,
        data: dict[str, Any],
        *,
        source_label: str,
        source_variant: str,
    ) -> dict[str, Any] | None:
        item_id = data.get("id")
        permalink = data.get("permalink")
        if not item_id or not permalink:
            return None

        created_utc = data.get("created_utc")
        created_at = (
            datetime.fromtimestamp(created_utc, tz=timezone.utc) if created_utc else None
        )
        thumb = self._normalize_thumbnail(data.get("thumbnail"))

        return {
            "social_id": f"reddit:{item_id}",
            "source": "reddit",
            "source_label": source_label,
            "source_variant": source_variant,
            "title": data.get("title") or "",
            "text": data.get("selftext") or data.get("url_overridden_by_dest") or data.get("url") or "",
            "thumbnail_url": thumb,
            "image_url": thumb,
            "author": data.get("author"),
            "permalink": f"https://reddit.com{permalink}",
            "created_at": created_at,
            "engagement": {
                "likes": int(data.get("ups") or 0),
                "comments": int(data.get("num_comments") or 0),
                "shares": int(data.get("num_crossposts") or 0),
                "views": int(data.get("view_count") or 0),
            },
        }

    def _extend_unique(
        self,
        items: list[dict[str, Any]],
        candidates: list[dict[str, Any]],
        limit: int,
    ) -> None:
        seen = {
            self._canonical_url(item.get("permalink"))
            for item in items
            if isinstance(item.get("permalink"), str) and item.get("permalink")
        }

        for item in candidates:
            permalink = item.get("permalink")
            key = self._canonical_url(permalink) if isinstance(permalink, str) and permalink else item.get(
                "social_id"
            )
            if not key or key in seen:
                continue
            seen.add(key)
            items.append(item)
            if len(items) >= limit:
                return
