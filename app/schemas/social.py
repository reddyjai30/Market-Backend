from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import MetaResponse


class SocialMetrics(BaseModel):
    likes: int = 0
    comments: int = 0
    shares: int = 0
    views: int = 0


class SocialItem(BaseModel):
    social_id: str
    source: str
    source_label: str | None = None
    source_variant: str | None = None
    title: str
    text: str | None = None
    thumbnail_url: str | None = None
    image_url: str | None = None
    author: str | None = None
    permalink: str
    created_at: datetime | None = None
    relevance_score: float = 0.0
    engagement: SocialMetrics = Field(default_factory=SocialMetrics)


class SocialListResponse(BaseModel):
    query: str
    items: list[SocialItem]
    meta: MetaResponse
