from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class SourceControlResponse(BaseModel):
    ecommerce_enabled: bool
    social_enabled: bool
    reddit_enabled: bool
    youtube_enabled: bool
    updated_at: datetime | None = None


class SourceControlUpdateRequest(BaseModel):
    ecommerce_enabled: bool | None = None
    social_enabled: bool | None = None
    reddit_enabled: bool | None = None
    youtube_enabled: bool | None = None
