from __future__ import annotations

import re
from typing import Any

from app.parsers.plugins.base import ParserPlugin


APPAREL_CLAIMS = {
    "stretch",
    "slim fit",
    "regular fit",
    "straight fit",
    "organic cotton",
    "100% cotton",
    "selvedge",
    "button fly",
}

APPAREL_SIZE_PATTERN = re.compile(r"\b(\d{2}(?:x\d{2})?|xxs|xs|s|m|l|xl|xxl)\b", re.IGNORECASE)


class ApparelParserPlugin(ParserPlugin):
    name = "apparel"

    def applies(self, url: str, text: str, parsed: dict) -> bool:
        hay = f"{url} {text} {parsed.get('product_name', '')}".lower()
        return any(term in hay for term in ["jeans", "denim", "apparel", "levi", "501", "shirt"])

    def enrich(self, url: str, text: str, parsed: dict, **kwargs: Any) -> dict:
        hay = f"{text} {parsed.get('description', '')}".lower()
        claims = set(parsed.get("claims") or [])
        claims.update({claim for claim in APPAREL_CLAIMS if claim in hay})
        parsed["claims"] = sorted(claims)

        if not parsed.get("pack_size"):
            size_match = APPAREL_SIZE_PATTERN.search(hay)
            if size_match:
                parsed["pack_size"] = size_match.group(1).upper()

        current = float(parsed.get("extraction_confidence", 0))
        parsed["extraction_confidence"] = min(1.0, round(current + 0.05, 3))
        parsed["parser_plugin"] = self.name
        return parsed
