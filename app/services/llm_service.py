from __future__ import annotations

import json
import logging
import re
from typing import Any

from openai import AsyncAzureOpenAI, AsyncOpenAI

from app.core.config import get_settings
from app.utils.text import keyword_tokens, normalize_text

logger = logging.getLogger(__name__)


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
            try:
                self.client = AsyncAzureOpenAI(
                    azure_endpoint=self.settings.azure_openai_endpoint,
                    api_key=self.settings.azure_openai_api_key,
                    api_version=self.settings.azure_openai_api_version,
                )
                self.provider = "azure"
                self.model_name = self.settings.azure_openai_deployment
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "LLM client initialization failed for Azure OpenAI. Falling back to local heuristics.",
                    exc_info=exc,
                )
        elif provider == "openai" or (provider == "auto" and self.settings.openai_api_key):
            try:
                self.client = AsyncOpenAI(api_key=self.settings.openai_api_key)
                self.provider = "openai"
                self.model_name = self.settings.openai_model
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "LLM client initialization failed for OpenAI. Falling back to local heuristics.",
                    exc_info=exc,
                )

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

    @staticmethod
    def _fallback_queries(product_idea: str, keywords: list[str]) -> list[str]:
        base = [product_idea, *keywords]
        tokens = keyword_tokens(" ".join(base))
        return list(dict.fromkeys([product_idea, *keywords, *tokens[:10]]))

    @staticmethod
    def _fallback_insights(payload: dict[str, Any]) -> dict[str, Any]:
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
            "citations": [],
        }

    @staticmethod
    def _fallback_assist(product_idea: str, keywords: list[str]) -> dict[str, Any]:
        cleaned_idea = normalize_text(product_idea)
        raw_suggestions = LLMService._fallback_queries(product_idea, keywords)
        normalized = [normalize_text(item) for item in raw_suggestions if normalize_text(item)]

        seen: list[str] = []
        for suggestion in normalized:
            lower = suggestion.lower()
            if cleaned_idea and lower == cleaned_idea.lower():
                continue
            if lower not in seen:
                seen.append(lower)

        display_keywords: list[str] = []
        for value in normalized:
            lower = value.lower()
            if lower in seen and value not in display_keywords and lower != cleaned_idea.lower():
                display_keywords.append(value)

        return {
            "formatted_product_idea": cleaned_idea,
            "suggested_keywords": display_keywords[:8],
            "provider": "fallback",
        }

    async def expand_queries(self, product_idea: str, keywords: list[str]) -> list[str]:
        if not self.client:
            return self._fallback_queries(product_idea, keywords)

        prompt = (
            "Return strict JSON: {\"queries\": [..]} with short search queries for competitor discovery. "
            "Focus on real product phrases and ecommerce intent."
        )
        user_content = {
            "product_idea": product_idea,
            "keywords": keywords,
            "max_queries": 12,
        }

        try:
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
        except Exception:  # noqa: BLE001
            return self._fallback_queries(product_idea, keywords)

    async def summarize_insights(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.client:
            return self._fallback_insights(payload)

        prompt = (
            "You are a market intelligence analyst. Return strict JSON with keys: "
            "summary (string), gap_analysis (string[]), risk_notes (string[]), citations (array of objects with title,url,reason)."
        )
        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": json.dumps(payload)},
                ],
                temperature=0.1,
            )
            parsed = self._safe_json(response.choices[0].message.content or "{}")
            if parsed:
                return parsed
        except Exception:  # noqa: BLE001
            pass

        return self._fallback_insights(payload)

    async def extract_product_fields(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.client:
            return {}

        prompt = (
            "You extract evidence-backed product fields from ecommerce content. "
            "Return strict JSON only with keys: "
            "brand, product_name, description, price, currency, pack_size, claims, rating, "
            "review_count, market_rank, market_rank_source, image_url, ingredients, confidence. "
            "Use null for unknown scalar values and [] for unknown claims. "
            "Do not invent facts that are not grounded in the supplied content."
        )
        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": json.dumps(payload)},
                ],
                temperature=0.0,
            )
            return self._safe_json(response.choices[0].message.content or "{}")
        except Exception:  # noqa: BLE001
            return {}

    async def assist_idea(self, product_idea: str, keywords: list[str]) -> dict[str, Any]:
        cleaned_idea = normalize_text(product_idea)
        cleaned_keywords = [normalize_text(keyword) for keyword in keywords if normalize_text(keyword)]

        if not self.client:
            return self._fallback_assist(cleaned_idea, cleaned_keywords)

        prompt = (
            "You help prepare user input for market research discovery. "
            "Return strict JSON with keys: formatted_product_idea (string), suggested_keywords (string[]). "
            "Keep the idea concise and factual, preserving user intent. "
            "Suggested keywords should be short ecommerce search phrases, not full sentences."
        )

        payload = {
            "product_idea": cleaned_idea,
            "keywords": cleaned_keywords,
            "max_keywords": 8,
        }

        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": json.dumps(payload)},
                ],
                temperature=0.2,
            )
            parsed = self._safe_json(response.choices[0].message.content or "{}")
            formatted = normalize_text(str(parsed.get("formatted_product_idea") or cleaned_idea))
            suggestions = [
                normalize_text(str(item))
                for item in (parsed.get("suggested_keywords") or [])
                if normalize_text(str(item))
            ]

            if not formatted and not suggestions:
                return self._fallback_assist(cleaned_idea, cleaned_keywords)

            deduped: list[str] = []
            for suggestion in suggestions:
                if suggestion.lower() == formatted.lower():
                    continue
                if suggestion.lower() not in {item.lower() for item in deduped}:
                    deduped.append(suggestion)

            return {
                "formatted_product_idea": formatted or cleaned_idea,
                "suggested_keywords": deduped[:8],
                "provider": self.provider,
            }
        except Exception:  # noqa: BLE001
            return self._fallback_assist(cleaned_idea, cleaned_keywords)
