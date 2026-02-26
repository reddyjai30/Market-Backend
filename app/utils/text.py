from __future__ import annotations

import re
from collections import Counter

from rapidfuzz import fuzz


STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "this",
    "that",
    "100",
    "premium",
    "authentic",
}

PRICE_PATTERNS = [
    re.compile(r"\$\s*(\d{1,4}(?:\.\d{1,2})?)"),
    re.compile(r"(\d{1,4}(?:\.\d{1,2})?)\s*(usd|eur|gbp)", re.IGNORECASE),
]

PACK_SIZE_PATTERN = re.compile(
    r"\b(\d+(?:\.\d+)?)\s?(g|kg|ml|l|oz|lb|lbs|fl oz)\b",
    re.IGNORECASE,
)


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def normalize_claim(claim: str) -> str:
    claim = normalize_text(claim).lower()
    claim = re.sub(r"[^a-z0-9\-\s]", "", claim)
    return claim


def extract_pack_size(text: str) -> str | None:
    match = PACK_SIZE_PATTERN.search(text or "")
    if not match:
        return None
    qty, unit = match.group(1), match.group(2).lower()
    return f"{qty}{unit}"


def normalize_unit_size(pack_size: str | None) -> tuple[float | None, str | None]:
    if not pack_size:
        return None, None

    match = PACK_SIZE_PATTERN.search(pack_size.lower())
    if not match:
        return None, None

    qty = float(match.group(1))
    unit = match.group(2).lower().strip()

    if unit == "kg":
        return qty * 1000, "g"
    if unit in {"g", "ml"}:
        return qty, unit
    if unit == "l":
        return qty * 1000, "ml"
    if unit == "oz":
        return qty * 28.3495, "g"
    if unit == "fl oz":
        return qty * 29.5735, "ml"
    if unit in {"lb", "lbs"}:
        return qty * 453.592, "g"
    return qty, unit


def parse_price(text: str) -> tuple[float | None, str | None]:
    for pattern in PRICE_PATTERNS:
        match = pattern.search(text or "")
        if not match:
            continue
        try:
            value = float(match.group(1))
        except (ValueError, IndexError):
            continue

        currency = "USD"
        if len(match.groups()) > 1 and match.group(2):
            currency = match.group(2).upper()
        return value, currency
    return None, None


def keyword_tokens(text: str) -> list[str]:
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", (text or "").lower())
    tokens = [tok for tok in cleaned.split() if len(tok) > 2 and tok not in STOPWORDS]
    return tokens


def top_terms(texts: list[str], limit: int = 12) -> list[tuple[str, int]]:
    counter: Counter[str] = Counter()
    for text in texts:
        counter.update(keyword_tokens(text))
    return counter.most_common(limit)


def text_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return fuzz.token_set_ratio(a, b) / 100.0


def normalize_name(name: str | None) -> str:
    if not name:
        return ""
    lowered = re.sub(r"[^a-z0-9\\s]", " ", name.lower())
    return re.sub(r"\\s+", " ", lowered).strip()


def canonical_product_key(brand: str | None, name: str | None, pack_size: str | None) -> str:
    n_brand = normalize_name(brand)
    n_name = normalize_name(name)
    qty, unit = normalize_unit_size(pack_size)
    if qty is None:
        size_token = ""
    else:
        size_token = f"{round(qty, 2)}{unit}"
    return "|".join([n_brand, n_name, size_token])
