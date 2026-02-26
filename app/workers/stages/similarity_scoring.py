from __future__ import annotations

from app.db.repositories.competitors import CompetitorRepository
from app.utils.text import text_similarity
from app.workers.stages import PipelineContext


async def run_similarity_scoring(ctx: PipelineContext) -> dict:
    repo = CompetitorRepository(ctx.db)
    prompt = ctx.request["product_idea"]

    competitors = ctx.state.get("competitors", [])
    if not competitors:
        return {"scored": 0}

    for comp in competitors:
        text_blob = " ".join(
            [
                comp.get("product_name") or "",
                comp.get("description") or "",
                " ".join(comp.get("claims") or []),
            ]
        )

        fuzzy = text_similarity(prompt, text_blob)
        embed_sim = await ctx.embedding.similarity(prompt, text_blob)

        final = round((0.45 * fuzzy) + (0.55 * embed_sim), 4)
        comp["similarity_score"] = final

        claims = set(comp.get("claims") or [])
        premium_claims = {"premium", "organic", "durum wheat", "gluten-free", "high protein"}
        claim_factor = len(claims.intersection(premium_claims)) / max(len(premium_claims), 1)

        price = comp.get("price") or 0
        price_factor = 0.0
        if price >= 8:
            price_factor = 1.0
        elif price >= 5:
            price_factor = 0.6
        elif price > 0:
            price_factor = 0.3

        comp["premium_score"] = round((0.6 * claim_factor) + (0.4 * price_factor), 4)

    await repo.upsert_many(ctx.job_id, competitors)
    ctx.state["competitors"] = competitors
    return {"scored": len(competitors)}
