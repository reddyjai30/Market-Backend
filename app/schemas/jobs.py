from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import MetaResponse


class SourceToggle(BaseModel):
    ecommerce: bool = True
    social: bool = False


class JobCreateRequest(BaseModel):
    product_idea: str = Field(min_length=5)
    keywords: list[str] = Field(default_factory=list)
    category: str | None = None
    region: str | None = None
    price_min: float | None = None
    price_max: float | None = None
    sources: SourceToggle = Field(default_factory=SourceToggle)


class IdeaAssistRequest(BaseModel):
    product_idea: str = ""
    keywords: list[str] = Field(default_factory=list)


class IdeaAssistResponse(BaseModel):
    formatted_product_idea: str = ""
    suggested_keywords: list[str] = Field(default_factory=list)
    provider: str = "fallback"


class JobCreateResponse(BaseModel):
    job_id: str
    status: str
    created_at: datetime


class PartialFailure(BaseModel):
    stage: str
    source: str | None = None
    error: str
    retryable: bool = True


class StageState(BaseModel):
    stage: str
    status: str
    progress_pct: int
    started_at: datetime | None = None
    finished_at: datetime | None = None


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    progress_pct: int
    current_stage: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    summary: dict[str, Any] = Field(default_factory=dict)
    partial_failures: list[PartialFailure] = Field(default_factory=list)


class JobHistoryItem(BaseModel):
    job_id: str
    status: str
    progress_pct: int
    current_stage: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    product_idea: str = ""
    keywords: list[str] = Field(default_factory=list)
    category: str | None = None
    region: str | None = None
    sources: SourceToggle = Field(default_factory=SourceToggle)
    summary: dict[str, Any] = Field(default_factory=dict)
    partial_failures: list[PartialFailure] = Field(default_factory=list)


class JobHistoryListResponse(BaseModel):
    items: list[JobHistoryItem] = Field(default_factory=list)
    meta: MetaResponse


class JobProgressResponse(BaseModel):
    job_id: str
    status: str
    progress_pct: int
    current_stage: str | None = None
    stages: list[StageState] = Field(default_factory=list)
    logs: list[dict[str, Any]] = Field(default_factory=list)


class RetryRequest(BaseModel):
    from_stage: str | None = None
    only_failed_sources: bool = True
