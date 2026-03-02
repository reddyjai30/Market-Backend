from __future__ import annotations

import math

from openai import AsyncAzureOpenAI, AsyncOpenAI

from app.core.config import get_settings
from app.utils.text import text_similarity


class EmbeddingService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.client: AsyncAzureOpenAI | AsyncOpenAI | None = None
        self.embedding_model: str | None = None
        provider = self.settings.llm_provider.strip().lower()

        if provider == "azure" or (
            provider == "auto"
            and self.settings.azure_openai_endpoint
            and self.settings.azure_openai_api_key
            and self.settings.azure_embedding_deployment
        ):
            self.client = AsyncAzureOpenAI(
                azure_endpoint=self.settings.azure_openai_endpoint,
                api_key=self.settings.azure_openai_api_key,
                api_version=self.settings.azure_openai_api_version,
            )
            self.embedding_model = self.settings.azure_embedding_deployment
        elif provider == "openai" or (provider == "auto" and self.settings.openai_api_key):
            self.client = AsyncOpenAI(api_key=self.settings.openai_api_key)
            self.embedding_model = self.settings.openai_embedding_model

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        if not a or not b or len(a) != len(b):
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        if na == 0 or nb == 0:
            return 0.0
        return dot / (na * nb)

    async def similarity(self, prompt: str, text: str) -> float:
        if not self.client:
            return text_similarity(prompt, text)

        emb_model = self.embedding_model
        assert emb_model is not None

        try:
            response = await self.client.embeddings.create(model=emb_model, input=[prompt, text])
            vectors = [d.embedding for d in response.data]
            if len(vectors) != 2:
                return text_similarity(prompt, text)
            return max(0.0, min(1.0, self._cosine_similarity(vectors[0], vectors[1])))
        except Exception:  # noqa: BLE001
            return text_similarity(prompt, text)
