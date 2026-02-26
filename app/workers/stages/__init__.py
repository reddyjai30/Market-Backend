from dataclasses import dataclass, field
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LLMService


@dataclass
class PipelineContext:
    db: AsyncIOMotorDatabase
    job_id: str
    request: dict[str, Any]
    state: dict[str, Any] = field(default_factory=dict)
    llm: LLMService = field(default_factory=LLMService)
    embedding: EmbeddingService = field(default_factory=EmbeddingService)
