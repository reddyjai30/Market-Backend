from __future__ import annotations

import re
from typing import Any

from app.parsers.plugins.base import ParserPlugin
from app.utils.url import domain_of


class _RetailerBasePlugin(ParserPlugin):
    retailer_domains: tuple[str, ...] = ()

    def applies(self, url: str, text: str, parsed: dict) -> bool:
        host = domain_of(url)
        return any(host == domain or host.endswith(f".{domain}") for domain in self.retailer_domains)

    @staticmethod
    def _first_text(soup: Any, selectors: list[str]) -> str | None:
        for selector in selectors:
            node = soup.select_one(selector)
            if not node:
                continue
            text = ""
            if node.has_attr("content"):
                text = str(node.get("content") or "")
            elif node.name == "img" and node.get("src"):
                text = str(node.get("src") or "")
            else:
                text = node.get_text(" ", strip=True)
            text = re.sub(r"\s+", " ", text).strip()
            if text:
                return text
        return None

    @staticmethod
    def _parse_float(value: Any) -> float | None:
        if value is None:
            return None
        cleaned = re.sub(r"[^0-9.]+", "", str(value))
        if not cleaned:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None

    @staticmethod
    def _parse_int(value: Any) -> int | None:
        if value is None:
            return None
        cleaned = re.sub(r"[^0-9]+", "", str(value))
        if not cleaned:
            return None
        try:
            return int(cleaned)
        except ValueError:
            return None

    @staticmethod
    def _apply_if_missing(parsed: dict[str, Any], key: str, value: Any) -> None:
        current = parsed.get(key)
        if current in (None, "", [], {}):
            if value not in (None, "", [], {}):
                parsed[key] = value

    @staticmethod
    def _boost(parsed: dict[str, Any], amount: float) -> None:
        current = float(parsed.get("extraction_confidence") or 0)
        parsed["extraction_confidence"] = min(1.0, round(current + amount, 3))


class AmazonParserPlugin(_RetailerBasePlugin):
    name = "amazon"
    retailer_domains = ("amazon.com",)

    def enrich(self, url: str, text: str, parsed: dict, **kwargs: Any) -> dict:
        soup = kwargs.get("soup")
        if not soup:
            return parsed

        self._apply_if_missing(
            parsed,
            "product_name",
            self._first_text(soup, ["#productTitle", "meta[property='og:title']"]),
        )
        brand = self._first_text(soup, ["#bylineInfo", "a#bylineInfo", "tr.po-brand td.a-span9 span"])
        if brand:
            brand = re.sub(r"^visit the\s+|\s+store$", "", brand, flags=re.IGNORECASE).strip()
        self._apply_if_missing(parsed, "brand", brand)
        self._apply_if_missing(
            parsed,
            "price",
            self._parse_float(
                self._first_text(
                    soup,
                    ["span.a-price span.a-offscreen", "#corePriceDisplay_desktop_feature_div span.a-offscreen"],
                )
            ),
        )
        self._apply_if_missing(
            parsed,
            "rating",
            self._parse_float(
                self._first_text(
                    soup,
                    ["span[data-hook='rating-out-of-text']", "i[data-hook='average-star-rating'] span.a-icon-alt"],
                )
            ),
        )
        self._apply_if_missing(
            parsed,
            "review_count",
            self._parse_int(
                self._first_text(soup, ["#acrCustomerReviewText", "span[data-hook='total-review-count']"])
            ),
        )
        self._apply_if_missing(
            parsed,
            "image_url",
            self._first_text(soup, ["#landingImage", "#imgTagWrapperId img", "meta[property='og:image']"]),
        )
        bullets = [re.sub(r"\s+", " ", li.get_text(" ", strip=True)).strip() for li in soup.select("#feature-bullets li")]
        bullets = [item for item in bullets if item]
        if bullets and not parsed.get("description"):
            parsed["description"] = " ".join(bullets[:4])[:600]
        if not parsed.get("ingredients"):
            info = self._first_text(
                soup,
                ["#important-information", "#productFactsDesktopExpander", "#productOverview_feature_div"],
            )
            if info:
                parsed["ingredients"] = info[:500]
        if any(parsed.get(key) not in (None, "") for key in ("product_name", "price", "image_url")):
            parsed["parser_plugin"] = self.name
            self._boost(parsed, 0.12)
        return parsed


class WalmartParserPlugin(_RetailerBasePlugin):
    name = "walmart"
    retailer_domains = ("walmart.com",)

    def enrich(self, url: str, text: str, parsed: dict, **kwargs: Any) -> dict:
        soup = kwargs.get("soup")
        if not soup:
            return parsed

        self._apply_if_missing(
            parsed,
            "product_name",
            self._first_text(soup, ["h1[data-automation-id='product-title']", "meta[property='og:title']"]),
        )
        self._apply_if_missing(
            parsed,
            "price",
            self._parse_float(
                self._first_text(
                    soup,
                    ["span[itemprop='price']", "[data-automation-id='product-price']", "meta[itemprop='price']"],
                )
            ),
        )
        self._apply_if_missing(
            parsed,
            "rating",
            self._parse_float(
                self._first_text(soup, ["span[itemprop='ratingValue']", "[data-testid='average-rating']"])
            ),
        )
        self._apply_if_missing(
            parsed,
            "review_count",
            self._parse_int(
                self._first_text(soup, ["span[itemprop='ratingCount']", "[data-testid='reviews-count']"])
            ),
        )
        self._apply_if_missing(
            parsed,
            "image_url",
            self._first_text(soup, ["img[data-testid='hero-image']", "meta[property='og:image']"]),
        )
        self._apply_if_missing(
            parsed,
            "description",
            self._first_text(soup, ["[data-testid='product-description']", "#product-description"]),
        )
        if not parsed.get("ingredients"):
            details = self._first_text(soup, ["[data-testid='product-highlights']", "#specifications"])
            if details:
                parsed["ingredients"] = details[:500]
        if any(parsed.get(key) not in (None, "") for key in ("product_name", "price", "image_url")):
            parsed["parser_plugin"] = self.name
            self._boost(parsed, 0.12)
        return parsed


class TargetParserPlugin(_RetailerBasePlugin):
    name = "target"
    retailer_domains = ("target.com",)

    def enrich(self, url: str, text: str, parsed: dict, **kwargs: Any) -> dict:
        soup = kwargs.get("soup")
        if not soup:
            return parsed

        self._apply_if_missing(
            parsed,
            "product_name",
            self._first_text(soup, ["[data-test='product-title']", "h1", "meta[property='og:title']"]),
        )
        self._apply_if_missing(
            parsed,
            "price",
            self._parse_float(
                self._first_text(
                    soup,
                    ["[data-test='product-price']", "[data-test='current-price']", "meta[itemprop='price']"],
                )
            ),
        )
        self._apply_if_missing(
            parsed,
            "rating",
            self._parse_float(
                self._first_text(soup, ["[data-test='rating-stars']", "span[data-test='ratingCountText']"])
            ),
        )
        self._apply_if_missing(
            parsed,
            "review_count",
            self._parse_int(
                self._first_text(soup, ["[data-test='ratingCountText']", "[data-test='reviewCountText']"])
            ),
        )
        self._apply_if_missing(
            parsed,
            "image_url",
            self._first_text(
                soup,
                ["img[data-test='product-image']", "img[data-test='primary-image']", "meta[property='og:image']"],
            ),
        )
        self._apply_if_missing(
            parsed,
            "description",
            self._first_text(soup, ["[data-test='item-details-description']", "[data-test='product-details']"]),
        )
        if not parsed.get("ingredients"):
            details = self._first_text(soup, ["[data-test='item-details']", "[data-test='highlights']"])
            if details:
                parsed["ingredients"] = details[:500]
        if any(parsed.get(key) not in (None, "") for key in ("product_name", "price", "image_url")):
            parsed["parser_plugin"] = self.name
            self._boost(parsed, 0.12)
        return parsed
