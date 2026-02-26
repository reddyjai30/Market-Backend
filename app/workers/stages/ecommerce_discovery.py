from app.connectors.search.duckduckgo_provider import DuckDuckGoSearchProvider
from app.core.config import get_settings
from app.db.repositories.source_controls import SourceControlRepository
from app.utils.domain_policy import is_domain_allowed
from app.utils.url import is_candidate_product_domain
from app.workers.stages import PipelineContext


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
    search = DuckDuckGoSearchProvider()

    candidates: dict[str, dict] = {}
    blocked_domains = 0
    for query in ctx.state.get("expanded_queries", []):
        q = f"{query} buy price pack size"
        rows = await search.search(q, max_results=settings.max_discovery_results)
        for row in rows:
            url = row.get("url")
            if not url:
                continue
            if not is_domain_allowed(url):
                blocked_domains += 1
                continue
            if not is_candidate_product_domain(url):
                continue
            candidates[url] = {
                "url": url,
                "title": row.get("title"),
                "snippet": row.get("snippet"),
                "query": query,
            }

    urls = list(candidates.values())[: settings.max_pages_per_job]
    ctx.state["candidate_urls"] = urls
    return {
        "discovered": len(urls),
        "queries_used": len(ctx.state.get("expanded_queries", [])),
        "blocked_domains": blocked_domains,
    }
