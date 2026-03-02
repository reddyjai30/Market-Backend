from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class SourceControlResponse(BaseModel):
    ecommerce_enabled: bool
    social_enabled: bool
    reddit_enabled: bool
    youtube_enabled: bool
    discovery_search_providers: list[str] = Field(default_factory=list)
    discovery_site_domains: list[str] = Field(default_factory=list)
    updated_at: datetime | None = None


class SourceControlUpdateRequest(BaseModel):
    ecommerce_enabled: bool | None = None
    social_enabled: bool | None = None
    reddit_enabled: bool | None = None
    youtube_enabled: bool | None = None
    discovery_search_providers: list[str] | None = None
    discovery_site_domains: list[str] | None = None
