from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.social import SocialItem


class DevvitRedditIngestRequest(BaseModel):
    job_id: str = Field(min_length=1)
    query: str = ""
    items: list[SocialItem] = Field(default_factory=list)


class DevvitRedditIngestResponse(BaseModel):
    job_id: str
    ingested: int
    query: str = ""
    source: str = "devvit"
