from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import EvidenceRef, MetaResponse


class CompetitorRecord(BaseModel):
    competitor_id: str
    canonical_key: str | None = None
    brand: str | None = None
    product_name: str
    description: str | None = None
    price: float | None = None
    currency: str | None = None
    pack_size: str | None = None
    normalized_size_value: float | None = None
    normalized_size_unit: str | None = None
    claims: list[str] = Field(default_factory=list)
    rating: float | None = None
    review_count: int | None = None
    market_rank: int | None = None
    market_rank_source: str | None = None
    similarity_score: float = 0.0
    premium_score: float = 0.0
    image_url: str | None = None
    ingredients: str | None = None
    search_rank: int | None = None
    search_hits: int | None = None
    discovery_sources: list[str] = Field(default_factory=list)
    discovery_queries: list[str] = Field(default_factory=list)
    extraction_confidence: float = 0.0
    parser_plugin: str | None = None
    last_scanned_at: datetime | None = None
    evidence: list[EvidenceRef] = Field(default_factory=list)

    @field_validator("ingredients", mode="before")
    @classmethod
    def _normalize_ingredients(cls, value: object) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            return value
        if isinstance(value, (list, tuple, set)):
            parts = [str(item).strip() for item in value if str(item).strip()]
            return ", ".join(parts) or None
        return str(value)


class CompetitorListResponse(BaseModel):
    items: list[CompetitorRecord]
    meta: MetaResponse
