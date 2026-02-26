from pydantic import BaseModel, Field


class TrendPoint(BaseModel):
    date: str
    value: int


class TrendSeries(BaseModel):
    key: str
    points: list[TrendPoint] = Field(default_factory=list)


class TrendsResponse(BaseModel):
    job_id: str
    keyword_growth: list[TrendSeries] = Field(default_factory=list)
    claim_frequency: list[TrendSeries] = Field(default_factory=list)
    new_product_events: list[dict] = Field(default_factory=list)
