from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import get_settings
from app.connectors.base import Connector


class RedditApiConnector(Connector):
    TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
    SEARCH_URL = "https://oauth.reddit.com/r/all/search"

    def __init__(self) -> None:
        self.settings = get_settings()

    async def health(self) -> dict[str, Any]:
        ok = bool(self.settings.reddit_client_id and self.settings.reddit_client_secret)
        return {"source": "reddit", "configured": ok}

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
            created_utc = data.get("created_utc")
            created_at = (
                datetime.fromtimestamp(created_utc, tz=timezone.utc) if created_utc else None
            )

            thumb = data.get("thumbnail")
            if not isinstance(thumb, str) or thumb in {"", "self", "default", "nsfw", "spoiler"}:
                thumb = None

            items.append(
                {
                    "social_id": f"reddit:{data.get('id')}",
                    "source": "reddit",
                    "title": data.get("title") or "",
                    "text": data.get("selftext") or data.get("url") or "",
                    "thumbnail_url": thumb,
                    "image_url": thumb,
                    "author": data.get("author"),
                    "permalink": f"https://reddit.com{data.get('permalink', '')}",
                    "created_at": created_at,
                    "engagement": {
                        "likes": int(data.get("ups") or 0),
                        "comments": int(data.get("num_comments") or 0),
                        "shares": 0,
                        "views": int(data.get("view_count") or 0),
                    },
                }
            )
        return items
