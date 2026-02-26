from __future__ import annotations

import json
import re
from typing import Any

from openai import AsyncAzureOpenAI, AsyncOpenAI

from app.core.config import get_settings
from app.utils.text import keyword_tokens


class LLMService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.client: AsyncAzureOpenAI | AsyncOpenAI | None = None
        self.provider = "disabled"
        self.model_name = ""

        provider = self.settings.llm_provider.strip().lower()
        if provider == "azure" or (
            provider == "auto"
            and self.settings.azure_openai_endpoint
            and self.settings.azure_openai_api_key
        ):
            self.client = AsyncAzureOpenAI(
                azure_endpoint=self.settings.azure_openai_endpoint,
                api_key=self.settings.azure_openai_api_key,
                api_version=self.settings.azure_openai_api_version,
            )
            self.provider = "azure"
            self.model_name = self.settings.azure_openai_deployment
        elif provider == "openai" or (provider == "auto" and self.settings.openai_api_key):
            self.client = AsyncOpenAI(api_key=self.settings.openai_api_key)
            self.provider = "openai"
            self.model_name = self.settings.openai_model

    @staticmethod
    def _safe_json(text: str) -> dict[str, Any]:
        raw = (text or "").strip()
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if not match:
                return {}
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return {}

    async def expand_queries(self, product_idea: str, keywords: list[str]) -> list[str]:
        base = [product_idea, *keywords]
        if not self.client:
            tokens = keyword_tokens(" ".join(base))
            return list(dict.fromkeys([product_idea, *keywords, *tokens[:10]]))

        prompt = (
            "Return strict JSON: {\"queries\": [..]} with short search queries for competitor discovery. "
            "Focus on real product phrases and ecommerce intent."
        )
        user_content = {
            "product_idea": product_idea,
            "keywords": keywords,
            "max_queries": 12,
        }

        response = await self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(user_content)},
            ],
            temperature=0.2,
        )
        content = response.choices[0].message.content or "{}"
        parsed = self._safe_json(content)
        queries = parsed.get("queries") or []
        cleaned = [str(q).strip() for q in queries if str(q).strip()]
        if product_idea not in cleaned:
            cleaned.insert(0, product_idea)
        return list(dict.fromkeys(cleaned))[:15]

    async def summarize_insights(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.client:
            top = payload.get("top_similar_names", [])[:3]
            return {
                "summary": (
                    "Opportunity appears strongest where competitor density is high but claim overlap is low. "
                    f"Closest products: {', '.join(top) if top else 'n/a'}."
                ),
                "gap_analysis": [
                    "Differentiate using clearer premium proof points",
                    "Avoid crowded generic benefit claims",
                ],
                "risk_notes": [
                    "Price positioning too high can reduce conversion in mainstream channels",
                    "Ensure claim substantiation for regulated terms",
                ],
            }

        prompt = (
            "You are a market intelligence analyst. Return strict JSON with keys: "
            "summary (string), gap_analysis (string[]), risk_notes (string[]), citations (array of objects with title,url,reason)."
        )
        response = await self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(payload)},
            ],
            temperature=0.1,
        )
        return self._safe_json(response.choices[0].message.content or "{}")
