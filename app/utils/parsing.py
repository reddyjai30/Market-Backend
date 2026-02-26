from __future__ import annotations

from typing import Any

import extruct
from bs4 import BeautifulSoup
from w3lib.html import get_base_url

from app.parsers.plugins import get_plugins
from app.utils.text import extract_pack_size, normalize_claim, normalize_text, parse_price


CLAIM_KEYWORDS = {
    "gluten-free",
    "organic",
    "premium",
    "whole grain",
    "durum wheat",
    "high protein",
    "non-gmo",
    "vegan",
}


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


def parse_product_page(url: str, html: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "lxml")
    base_url = get_base_url(html, url)

    title = normalize_text((soup.title.string if soup.title else "") or "")
    description = normalize_text(
        (soup.find("meta", attrs={"name": "description"}) or {}).get("content", "")
    )
    og_image = (soup.find("meta", attrs={"property": "og:image"}) or {}).get("content")

    data = extruct.extract(
        html,
        base_url=base_url,
        syntaxes=["json-ld", "microdata", "opengraph"],
        errors="ignore",
    )

    jsonld_product = _pull_jsonld_product(data.get("json-ld", []) or [])

    product_name = title
    brand = None
    image_url = og_image
    price = None
    currency = None
    rating = None

    if jsonld_product:
        product_name = normalize_text(jsonld_product.get("name") or product_name)
        brand_obj = jsonld_product.get("brand")
        if isinstance(brand_obj, dict):
            brand = normalize_text(brand_obj.get("name") or "") or None
        elif isinstance(brand_obj, str):
            brand = normalize_text(brand_obj)

        image_obj = jsonld_product.get("image")
        if isinstance(image_obj, list) and image_obj:
            image_url = image_obj[0]
        elif isinstance(image_obj, str):
            image_url = image_obj

        offers = jsonld_product.get("offers")
        if isinstance(offers, dict):
            p = offers.get("price")
            c = offers.get("priceCurrency")
            try:
                price = float(p) if p is not None else None
            except (TypeError, ValueError):
                price = None
            currency = c

        aggregate_rating = jsonld_product.get("aggregateRating")
        if isinstance(aggregate_rating, dict):
            try:
                rating = float(aggregate_rating.get("ratingValue"))
            except (TypeError, ValueError):
                rating = None

    combined_text = " ".join(filter(None, [product_name, description]))

    if price is None:
        parsed_price, parsed_currency = parse_price(combined_text)
        price = parsed_price
        currency = currency or parsed_currency

    pack_size = extract_pack_size(combined_text)
    claims = _extract_claims(combined_text)

    confidence = 0.2
    if product_name:
        confidence += 0.2
    if price is not None:
        confidence += 0.2
    if brand:
        confidence += 0.15
    if image_url:
        confidence += 0.1
    if claims:
        confidence += 0.15

    parsed = {
        "brand": brand,
        "product_name": product_name or "unknown product",
        "description": description,
        "price": price,
        "currency": currency,
        "pack_size": pack_size,
        "claims": [normalize_claim(c) for c in claims],
        "rating": rating,
        "image_url": image_url,
        "extraction_confidence": min(round(confidence, 3), 1.0),
        "parser_plugin": "builtin",
    }

    text_corpus = normalize_text(f"{title} {description} {soup.get_text(' ', strip=True)[:2000]}")
    for plugin in get_plugins():
        if plugin.applies(url, text_corpus, parsed):
            parsed = plugin.enrich(url, text_corpus, parsed)
            break

    return parsed
