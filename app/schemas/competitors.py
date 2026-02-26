from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import EvidenceRef, MetaResponse


class CompetitorRecord(BaseModel):
    competitor_id: str
    canonical_key: str | None = None
    brand: str | None = None
    product_name: str
    price: float | None = None
    currency: str | None = None
    pack_size: str | None = None
    normalized_size_value: float | None = None
    normalized_size_unit: str | None = None
    claims: list[str] = Field(default_factory=list)
    rating: float | None = None
    similarity_score: float = 0.0
    premium_score: float = 0.0
    image_url: str | None = None
    extraction_confidence: float = 0.0
    parser_plugin: str | None = None
    last_scanned_at: datetime | None = None
    evidence: list[EvidenceRef] = Field(default_factory=list)


class CompetitorListResponse(BaseModel):
    items: list[CompetitorRecord]
    meta: MetaResponse
