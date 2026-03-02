from __future__ import annotations

from typing import Any

import httpx
from dateutil.parser import isoparse

from app.connectors.base import Connector
from app.core.config import get_settings


class YouTubeApiConnector(Connector):
    SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
    VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"

    def __init__(self) -> None:
        self.settings = get_settings()

    async def health(self) -> dict[str, Any]:
        return {"source": "youtube", "configured": bool(self.settings.youtube_api_key)}

    async def search(self, query: str, limit: int = 25, order: str = "relevance") -> list[dict[str, Any]]:
        if not self.settings.youtube_api_key:
            raise RuntimeError("YouTube API key is not configured")

        max_results = min(limit, 50)
        params = {
            "key": self.settings.youtube_api_key,
            "part": "snippet",
            "q": query,
            "type": "video",
            "maxResults": max_results,
            "order": order,
            "safeSearch": "moderate",
        }

        async with httpx.AsyncClient(timeout=20) as client:
            search_resp = await client.get(self.SEARCH_URL, params=params)
            search_resp.raise_for_status()
            search_payload = search_resp.json()

            video_ids = [
                it.get("id", {}).get("videoId")
                for it in search_payload.get("items", [])
                if it.get("id", {}).get("videoId")
            ]

            stats_map: dict[str, dict[str, Any]] = {}
            if video_ids:
                stats_resp = await client.get(
                    self.VIDEOS_URL,
                    params={
                        "key": self.settings.youtube_api_key,
                        "part": "statistics",
                        "id": ",".join(video_ids),
                    },
                )
                stats_resp.raise_for_status()
                for video in stats_resp.json().get("items", []):
                    stats_map[video.get("id")] = video.get("statistics", {})

        items: list[dict[str, Any]] = []
        for it in search_payload.get("items", []):
            vid = it.get("id", {}).get("videoId")
            if not vid:
                continue
            snippet = it.get("snippet", {})
            thumbs = snippet.get("thumbnails", {})
            thumb_url = (
                thumbs.get("high", {}).get("url")
                or thumbs.get("medium", {}).get("url")
                or thumbs.get("default", {}).get("url")
            )
            stats = stats_map.get(vid, {})

            published = snippet.get("publishedAt")
            created_at = isoparse(published) if published else None

            items.append(
                {
                    "social_id": f"youtube:{vid}",
                    "source": "youtube",
                    "source_label": "YouTube",
                    "source_variant": "api",
                    "title": snippet.get("title") or "",
                    "text": snippet.get("description") or "",
                    "thumbnail_url": thumb_url,
                    "image_url": thumb_url,
                    "author": snippet.get("channelTitle"),
                    "permalink": f"https://www.youtube.com/watch?v={vid}",
                    "created_at": created_at,
                    "engagement": {
                        "likes": int(stats.get("likeCount") or 0),
                        "comments": int(stats.get("commentCount") or 0),
                        "shares": 0,
                        "views": int(stats.get("viewCount") or 0),
                    },
                }
            )

        return items
