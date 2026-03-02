from __future__ import annotations

from typing import Any, Callable
from urllib.parse import quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from app.utils.text import normalize_text


SEARCH_URL_BUILDERS: dict[str, Callable[[str], str]] = {
    "amazon.com": lambda q: f"https://www.amazon.com/s?k={quote_plus(q)}",
    "walmart.com": lambda q: f"https://www.walmart.com/search?q={quote_plus(q)}",
    "target.com": lambda q: f"https://www.target.com/s?searchTerm={quote_plus(q)}",
    "instacart.com": lambda q: f"https://www.instacart.com/store/s?k={quote_plus(q)}",
    "kroger.com": lambda q: f"https://www.kroger.com/search?query={quote_plus(q)}&searchType=default_search",
}


def build_site_search_urls(query: str, domains: list[str]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for domain in domains:
        builder = SEARCH_URL_BUILDERS.get(domain)
        if not builder:
            continue
        rows.append(
            {
                "domain": domain,
                "url": builder(query),
            }
        )
    return rows


def extract_listing_candidates(
    listing_url: str,
    html: str,
    expected_domain: str,
    limit: int = 12,
) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "lxml")
    found: list[dict[str, Any]] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href = anchor.get("href")
        if not href:
            continue
        absolute = _make_absolute(listing_url, href)
        if not absolute:
            continue
        if absolute in seen:
            continue
        if not _same_or_child_domain(absolute, expected_domain):
            continue
        if not is_likely_product_url(absolute, expected_domain):
            continue

        seen.add(absolute)
        found.append(
            {
                "url": absolute,
                "title": normalize_text(anchor.get_text(" ", strip=True)) or None,
                "source": "site_catalog",
            }
        )
        if len(found) >= limit:
            break

    return found


def is_likely_product_url(url: str, domain: str) -> bool:
    try:
        parsed = urlparse(url)
    except Exception:
        return False

    path = parsed.path.lower()
    if not path or path == "/":
        return False
    if any(path.endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".gif", ".svg", ".css", ".js", ".ico", ".pdf")):
        return False

    if domain == "amazon.com":
        return "/dp/" in path or "/gp/product/" in path
    if domain == "walmart.com":
        return "/ip/" in path
    if domain == "target.com":
        return "/p/" in path
    if domain == "instacart.com":
        return "/products/" in path
    if domain == "kroger.com":
        return "/p/" in path

    generic_tokens = ("/product", "/products", "/item", "/p/", "/ip/")
    return any(token in path for token in generic_tokens)


def _same_or_child_domain(url: str, expected_domain: str) -> bool:
    host = urlparse(url).netloc.lower().replace("www.", "")
    return host == expected_domain or host.endswith(f".{expected_domain}")


def _make_absolute(base_url: str, href: str) -> str | None:
    try:
        return urljoin(base_url, href)
    except Exception:
        return None
