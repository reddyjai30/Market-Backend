from __future__ import annotations

import re
from typing import Any

import extruct
from bs4 import BeautifulSoup
from w3lib.html import get_base_url

from app.parsers.plugins import get_plugins
from app.utils.text import (
    extract_market_rank,
    extract_pack_size,
    extract_review_count,
    normalize_claim,
    normalize_text,
    parse_price,
)


CLAIM_KEYWORDS = {
    "gluten-free",
    "organic",
    "premium",
    "whole grain",
    "durum wheat",
    "high protein",
    "non-gmo",
    "vegan",
    "authentic italian",
    "keto",
    "sugar free",
}

INGREDIENT_PATTERNS = [
    re.compile(r"(?:ingredients|ingredient list)\s*[:\-]\s*(.{20,500})", re.IGNORECASE),
    re.compile(r"(?:composition|materials?)\s*[:\-]\s*(.{20,500})", re.IGNORECASE),
]

META_IMAGE_KEYS = (
    ("property", "og:image"),
    ("name", "twitter:image"),
)

META_TITLE_KEYS = (
    ("property", "og:title"),
    ("name", "twitter:title"),
)

META_PRICE_KEYS = (
    ("property", "product:price:amount"),
    ("name", "price"),
    ("itemprop", "price"),
)

META_CURRENCY_KEYS = (
    ("property", "product:price:currency"),
    ("itemprop", "priceCurrency"),
)

META_BRAND_KEYS = (
    ("name", "brand"),
    ("property", "product:brand"),
)


def _extract_claims(text: str) -> list[str]:
    lower = (text or "").lower()
    claims = [c for c in CLAIM_KEYWORDS if c in lower]
    return sorted(set(claims))


def _pull_jsonld_product(items: list[dict[str, Any]]) -> dict[str, Any] | None:
    def is_product_type(v: Any) -> bool:
        if isinstance(v, str):
            return v.lower() == "product"
        if isinstance(v, list):
            return any(isinstance(x, str) and x.lower() == "product" for x in v)
        return False

    for item in items:
        if isinstance(item, dict) and is_product_type(item.get("@type")):
            return item
        if isinstance(item, dict) and isinstance(item.get("@graph"), list):
            for node in item["@graph"]:
                if isinstance(node, dict) and is_product_type(node.get("@type")):
                    return node
    return None


def _meta_content(soup: BeautifulSoup, keys: tuple[tuple[str, str], ...]) -> str | None:
    for attr, value in keys:
        tag = soup.find("meta", attrs={attr: value})
        if tag and tag.get("content"):
            return normalize_text(tag.get("content")) or None
    return None


def _itemprop_content(soup: BeautifulSoup, name: str) -> str | None:
    tag = soup.find(attrs={"itemprop": name})
    if not tag:
        return None
    if tag.get("content"):
        return normalize_text(tag.get("content")) or None
    return normalize_text(tag.get_text(" ", strip=True)) or None


def _extract_ingredients(text: str) -> str | None:
    for pattern in INGREDIENT_PATTERNS:
        match = pattern.search(text or "")
        if not match:
            continue
        raw = re.split(r"\s{2,}|\b(?:nutrition|directions|about this item|details)\b", match.group(1))[0]
        cleaned = normalize_text(raw)
        if cleaned:
            return cleaned[:500]
    return None


def _float_or_none(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _int_or_none(value: Any) -> int | None:
    try:
        if value is None:
            return None
        return int(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def parse_product_page(url: str, html: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "lxml")
    base_url = get_base_url(html, url)

    title = normalize_text((soup.title.string if soup.title and soup.title.string else "") or "")
    og_title = _meta_content(soup, META_TITLE_KEYS)
    description = normalize_text(
        (soup.find("meta", attrs={"name": "description"}) or {}).get("content", "")
    )
    og_image = _meta_content(soup, META_IMAGE_KEYS)

    visible_text = normalize_text(soup.get_text(" ", strip=True))
    text_excerpt = visible_text[:5000]

    data = extruct.extract(
        html,
        base_url=base_url,
        syntaxes=["json-ld", "microdata", "opengraph"],
        errors="ignore",
    )

    jsonld_product = _pull_jsonld_product(data.get("json-ld", []) or [])

    product_name = og_title or title
    brand = _meta_content(soup, META_BRAND_KEYS) or _itemprop_content(soup, "brand")
    image_url = og_image
    price = None
    currency = None
    rating = None
    review_count = None
    market_rank = None
    market_rank_source = None
    ingredients = None

    if jsonld_product:
        product_name = normalize_text(jsonld_product.get("name") or product_name)
        brand_obj = jsonld_product.get("brand")
        if isinstance(brand_obj, dict):
            brand = normalize_text(brand_obj.get("name") or "") or brand
        elif isinstance(brand_obj, str):
            brand = normalize_text(brand_obj) or brand

        image_obj = jsonld_product.get("image")
        if isinstance(image_obj, list) and image_obj:
            image_url = image_obj[0]
        elif isinstance(image_obj, str):
            image_url = image_obj

        offers = jsonld_product.get("offers")
        offer_obj = offers[0] if isinstance(offers, list) and offers else offers
        if isinstance(offer_obj, dict):
            price = _float_or_none(offer_obj.get("price"))
            currency = normalize_text(str(offer_obj.get("priceCurrency") or "")) or currency

        aggregate_rating = jsonld_product.get("aggregateRating")
        if isinstance(aggregate_rating, dict):
            rating = _float_or_none(aggregate_rating.get("ratingValue"))
            review_count = _int_or_none(
                aggregate_rating.get("reviewCount") or aggregate_rating.get("ratingCount")
            )

        additional_property = jsonld_product.get("additionalProperty")
        if isinstance(additional_property, list):
            for item in additional_property:
                if not isinstance(item, dict):
                    continue
                name = normalize_text(str(item.get("name") or "")).lower()
                value = normalize_text(str(item.get("value") or ""))
                if not ingredients and name in {"ingredients", "composition", "material"}:
                    ingredients = value or None

    if price is None:
        price = _float_or_none(_meta_content(soup, META_PRICE_KEYS))
    if currency is None:
        currency = _meta_content(soup, META_CURRENCY_KEYS)

    combined_text = " ".join(filter(None, [product_name, description, text_excerpt]))

    if price is None:
        parsed_price, parsed_currency = parse_price(combined_text)
        price = parsed_price
        currency = currency or parsed_currency

    if rating is None:
        rating = _float_or_none(_itemprop_content(soup, "ratingValue"))

    if review_count is None:
        review_count = _int_or_none(_itemprop_content(soup, "reviewCount")) or extract_review_count(
            combined_text
        )

    if not ingredients:
        ingredients = _extract_ingredients(combined_text)

    pack_size = extract_pack_size(" ".join(filter(None, [product_name, description, text_excerpt[:1200]])))
    claims = _extract_claims(combined_text)

    market_rank, market_rank_source = extract_market_rank(combined_text)

    confidence = 0.18
    if product_name:
        confidence += 0.18
    if price is not None:
        confidence += 0.18
    if brand:
        confidence += 0.12
    if image_url:
        confidence += 0.08
    if claims:
        confidence += 0.08
    if rating is not None:
        confidence += 0.06
    if review_count is not None:
        confidence += 0.05
    if market_rank is not None:
        confidence += 0.05

    parsed = {
        "brand": brand,
        "product_name": product_name or "unknown product",
        "description": description,
        "price": price,
        "currency": currency,
        "pack_size": pack_size,
        "claims": [normalize_claim(c) for c in claims],
        "rating": rating,
        "review_count": review_count,
        "market_rank": market_rank,
        "market_rank_source": market_rank_source,
        "image_url": image_url,
        "ingredients": ingredients,
        "extraction_confidence": min(round(confidence, 3), 1.0),
        "parser_plugin": "builtin",
        "raw_text_excerpt": text_excerpt,
    }

    text_corpus = normalize_text(f"{title} {description} {text_excerpt}")
    for plugin in get_plugins():
        if plugin.applies(url, text_corpus, parsed):
            parsed = plugin.enrich(url, text_corpus, parsed, soup=soup, html=html)

    return parsed
