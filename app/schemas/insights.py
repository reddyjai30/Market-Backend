from __future__ import annotations

from pydantic import BaseModel, Field


class InsightCitation(BaseModel):
    title: str | None = None
    url: str
    reason: str | None = None


class MatrixPoint(BaseModel):
    competitor_id: str
    label: str
    x_price: float = 0
    y_premium_score: float = 0
    is_user_idea: bool = False


class MarketSignal(BaseModel):
    name: str
    value: float | int | str
    evidence_count: int = 0


class InsightsResponse(BaseModel):
    job_id: str
    positioning_matrix: list[MatrixPoint] = Field(default_factory=list)
    top_similar_competitors: list[str] = Field(default_factory=list)
    key_market_signals: list[MarketSignal] = Field(default_factory=list)
    ai_summary: str | None = None
    citations: list[InsightCitation] = Field(default_factory=list)
    gap_analysis: list[str] = Field(default_factory=list)
    risk_notes: list[str] = Field(default_factory=list)
