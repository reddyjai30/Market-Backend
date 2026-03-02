from __future__ import annotations

from typing import Any

from app.connectors.ecommerce.generic_page_scraper import GenericPageScraper
from app.connectors.ecommerce.site_catalog_search import (
    build_site_search_urls,
    extract_listing_candidates,
)
from app.connectors.search.duckduckgo_provider import DuckDuckGoSearchProvider
from app.connectors.search.rapidapi_provider import RapidAPISearchProvider
from app.connectors.search.serpapi_provider import SerpAPISearchProvider
from app.core.config import get_settings
from app.db.repositories.source_controls import SourceControlRepository
from app.utils.domain_policy import is_domain_allowed
from app.utils.url import domain_of, is_candidate_product_domain
from app.workers.stages import PipelineContext


def _build_search_providers(selected_names: list[str] | None = None) -> list[tuple[str, Any]]:
    settings = get_settings()
    providers: list[tuple[str, Any]] = []
    configured_names = settings.discovery_providers if selected_names is None else selected_names

    for name in configured_names:
        if name == "duckduckgo":
            providers.append((name, DuckDuckGoSearchProvider()))
        elif name == "rapidapi" and settings.rapidapi_key:
            providers.append((name, RapidAPISearchProvider()))
        elif name == "serpapi" and settings.serpapi_api_key:
            providers.append((name, SerpAPISearchProvider()))
    if not providers and selected_names is None:
        providers.append(("duckduckgo", DuckDuckGoSearchProvider()))
    return providers


def _matches_seed_domains(url: str, domains: list[str]) -> bool:
    if not domains:
        return True
    host = domain_of(url)
    if not host:
        return False
    return any(host == domain or host.endswith(f".{domain}") for domain in domains)


def _query_variants(base_query: str, domains: list[str], max_site_queries: int) -> list[str]:
    queries = [
        base_query,
        f"{base_query} buy price pack size image",
        f"{base_query} product details ingredients",
    ]
    for domain in domains[:max_site_queries]:
        queries.append(f"site:{domain} {base_query} price image")
    deduped: list[str] = []
    for query in queries:
        clean = str(query or "").strip()
        if clean and clean not in deduped:
            deduped.append(clean)
    return deduped


def _upsert_candidate(
    candidates: dict[str, dict[str, Any]],
    *,
    row: dict[str, Any],
    url: str,
    title: str | None,
    snippet: str | None,
    base_query: str,
    search_query: str,
    source_name: str,
    rank: int,
) -> None:
    def merge_rich_fields(target: dict[str, Any]) -> None:
        for key in ("brand", "description", "price", "currency", "image_url", "rating", "review_count"):
            candidate_value = row.get(key)
            if target.get(key) in (None, "", []) and candidate_value not in (None, "", []):
                target[key] = candidate_value

        row_market_rank = row.get("market_rank")
        if row_market_rank is None:
            return

        existing_rank = target.get("market_rank")
        if existing_rank is None or int(row_market_rank) < int(existing_rank):
            target["market_rank"] = int(row_market_rank)
            target["market_rank_source"] = row.get("market_rank_source") or f"search:{source_name}"

    existing = candidates.get(url)
    if not existing:
        created = {
            "url": url,
            "title": title,
            "snippet": snippet,
            "query": base_query,
            "queries": [search_query],
            "search_rank": rank,
            "market_rank": rank,
            "market_rank_source": f"search:{source_name}",
            "sources": [source_name],
            "search_hits": 1,
        }
        merge_rich_fields(created)
        candidates[url] = created
        return

    if title and not existing.get("title"):
        existing["title"] = title
    if snippet and not existing.get("snippet"):
        existing["snippet"] = snippet
    if search_query not in existing["queries"]:
        existing["queries"].append(search_query)
    if source_name not in existing["sources"]:
        existing["sources"].append(source_name)
    existing["search_hits"] += 1
    if rank < int(existing.get("search_rank") or rank):
        existing["search_rank"] = rank
        existing["market_rank"] = rank
        existing["market_rank_source"] = f"search:{source_name}"
    merge_rich_fields(existing)


async def run_ecommerce_discovery(ctx: PipelineContext) -> dict:
    req_sources = ctx.request.get("sources", {})
    source_ctrl = await SourceControlRepository(ctx.db).get()
    if not source_ctrl.get("ecommerce_enabled", True):
        ctx.state["candidate_urls"] = []
        return {"skipped": True, "reason": "ecommerce disabled by admin"}

    if not req_sources.get("ecommerce", True):
        ctx.state["candidate_urls"] = []
        return {"skipped": True, "reason": "ecommerce disabled"}

    settings = get_settings()
    provider_names = source_ctrl.get("discovery_search_providers")
    if not isinstance(provider_names, list):
        provider_names = None

    providers = _build_search_providers(provider_names)
    scraper = GenericPageScraper()

    candidates: dict[str, dict[str, Any]] = {}
    blocked_domains = 0
    executed_queries = 0
    source_hits: dict[str, int] = {name: 0 for name, _ in providers}
    source_hits["site_catalog"] = 0
    provider_errors: list[dict[str, str]] = []
    site_catalog_errors: list[dict[str, str]] = []
    queries = ctx.state.get("expanded_queries", []) or [ctx.request.get("product_idea", "")]
    per_query_limit = max(5, min(settings.max_discovery_results, 12))
    seed_domains = source_ctrl.get("discovery_site_domains", settings.discovery_domains)

    for base_query in queries:
        if not base_query:
            continue
        for search_query in _query_variants(
            base_query,
            seed_domains,
            settings.max_site_queries_per_term,
        ):
            executed_queries += 1
            for provider_name, provider in providers:
                try:
                    rows = await provider.search(search_query, max_results=per_query_limit)
                except Exception as exc:  # noqa: BLE001
                    provider_errors.append(
                        {
                            "provider": provider_name,
                            "query": search_query,
                            "error": str(exc),
                        }
                    )
                    continue
                source_hits[provider_name] = source_hits.get(provider_name, 0) + len(rows)
                for idx, row in enumerate(rows, start=1):
                    url = row.get("url")
                    if not url:
                        continue
                    if not is_domain_allowed(url):
                        blocked_domains += 1
                        continue
                    if not is_candidate_product_domain(url):
                        continue

                    rank = int(row.get("rank") or idx)
                    _upsert_candidate(
                        candidates,
                        row=row,
                        url=url,
                        title=row.get("title"),
                        snippet=row.get("snippet"),
                        base_query=base_query,
                        search_query=search_query,
                        source_name=provider_name,
                        rank=rank,
                    )

    # Node-style source discovery: hit seeded retailer search pages, then extract same-host product links.
    for base_query in queries[:4]:
        if not base_query:
            continue
        for source in build_site_search_urls(base_query, seed_domains[: settings.max_site_queries_per_term]):
            executed_queries += 1
            try:
                fetched = await scraper.fetch(source["url"])
                page_url = fetched.get("rendered_url") or fetched["url"]
                html = fetched.get("rendered_html") or fetched["html"]
                rows = extract_listing_candidates(page_url, html, source["domain"], limit=per_query_limit)
            except Exception as exc:  # noqa: BLE001
                site_catalog_errors.append(
                    {
                        "provider": "site_catalog",
                        "query": source["url"],
                        "error": str(exc),
                    }
                )
                continue

            source_hits["site_catalog"] += len(rows)
            for idx, row in enumerate(rows, start=1):
                url = row.get("url")
                if not url:
                    continue
                if not is_domain_allowed(url):
                    blocked_domains += 1
                    continue
                if not _matches_seed_domains(url, seed_domains):
                    continue
                _upsert_candidate(
                    candidates,
                    row=row,
                    url=url,
                    title=row.get("title"),
                    snippet=f"Discovered from {source['domain']} live catalog scan",
                    base_query=base_query,
                    search_query=source["url"],
                    source_name="site_catalog",
                    rank=idx,
                )

    urls = sorted(
        candidates.values(),
        key=lambda row: (int(row.get("search_rank") or 999999), -int(row.get("search_hits") or 0)),
    )[: settings.max_pages_per_job]
    ctx.state["candidate_urls"] = urls
    return {
        "discovered": len(urls),
        "queries_used": executed_queries,
        "blocked_domains": blocked_domains,
        "providers": [name for name, _ in providers] + ["site_catalog"],
        "source_hits": source_hits,
        "provider_errors": provider_errors,
        "site_catalog_errors": site_catalog_errors,
    }
