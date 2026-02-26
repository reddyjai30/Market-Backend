from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class MetaResponse(BaseModel):
    total: int
    page: int
    page_size: int


class EvidenceRef(BaseModel):
    url: str
    title: str | None = None
    source: str
    snippet: str | None = None


class StageLog(BaseModel):
    timestamp: datetime
    stage: str
    level: str = "info"
    message: str
    meta: dict[str, Any] = Field(default_factory=dict)
