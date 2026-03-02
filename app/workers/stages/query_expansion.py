from app.utils.text import keyword_tokens, normalize_text
from app.workers.stages import PipelineContext


def _deterministic_queries(req: dict) -> list[str]:
    product_idea = normalize_text(str(req.get("product_idea") or ""))
    raw_keywords = req.get("keywords") or []
    if isinstance(raw_keywords, str):
        keywords = [normalize_text(part) for part in raw_keywords.split(",") if normalize_text(part)]
    else:
        keywords = [normalize_text(str(part)) for part in raw_keywords if normalize_text(str(part))]

    category = normalize_text(str(req.get("category") or ""))
    region = normalize_text(str(req.get("region") or ""))
    token_phrase = " ".join(keyword_tokens(" ".join([product_idea, *keywords]))[:6])

    candidates = [
        product_idea,
        *keywords[:6],
        token_phrase,
        f"{product_idea} {category}".strip() if category else "",
        f"{product_idea} {region}".strip() if region else "",
        f"{keywords[0]} {category}".strip() if keywords and category else "",
        f"{keywords[0]} {region}".strip() if keywords and region else "",
    ]

    seen: list[str] = []
    for value in candidates:
        clean = normalize_text(value)
        if clean and clean not in seen:
            seen.append(clean)
    return seen[:12]


async def run_query_expansion(ctx: PipelineContext) -> dict:
    req = ctx.request
    llm_queries = await ctx.llm.expand_queries(req["product_idea"], req.get("keywords", []))
    queries = []
    for value in [*_deterministic_queries(req), *llm_queries]:
        clean = normalize_text(value)
        if clean and clean not in queries:
            queries.append(clean)
    ctx.state["expanded_queries"] = queries
    ctx.state["social_query"] = " ".join(queries[:4])
    return {
        "queries": queries,
        "social_query": ctx.state["social_query"],
    }
