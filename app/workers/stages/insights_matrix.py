from __future__ import annotations

from statistics import mean

from app.db.repositories.competitors import CompetitorRepository
from app.db.repositories.insights import InsightsRepository
from app.workers.stages import PipelineContext


async def run_insights_matrix(ctx: PipelineContext) -> dict:
    comp_repo = CompetitorRepository(ctx.db)
    insight_repo = InsightsRepository(ctx.db)

    competitors = ctx.state.get("competitors", [])
    top = sorted(competitors, key=lambda x: x.get("similarity_score", 0), reverse=True)[:10]

    matrix = [
        {
            "competitor_id": c["competitor_id"],
            "label": c.get("product_name", "unknown"),
            "x_price": float(c.get("price") or 0),
            "y_premium_score": float(c.get("premium_score") or 0),
            "is_user_idea": False,
        }
        for c in top
    ]
    req_price_min = ctx.request.get("price_min")
    req_price_max = ctx.request.get("price_max")
    if req_price_min is not None and req_price_max is not None:
        idea_price = float((req_price_min + req_price_max) / 2)
    else:
        idea_price = 0.0

    matrix.append(
        {
            "competitor_id": "your_idea",
            "label": "Your Idea",
            "x_price": idea_price,
            "y_premium_score": 0.75,
            "is_user_idea": True,
        }
    )

    claim_rows = await comp_repo.aggregate_claims(ctx.job_id)
    top_claims = [{"name": r["_id"], "value": r["count"], "evidence_count": r["count"]} for r in claim_rows[:8]]

    payload = {
        "top_similar_names": [c.get("product_name") for c in top],
        "top_claims": top_claims,
        "avg_similarity": mean([c.get("similarity_score", 0) for c in top]) if top else 0,
        "idea": ctx.request.get("product_idea"),
        "sources": [
            {"title": c.get("product_name"), "url": (c.get("evidence") or [{}])[0].get("url")}
            for c in top
            if c.get("evidence")
        ],
    }
    llm_summary = await ctx.llm.summarize_insights(payload)

    evidence_citations = []
    for c in top[:5]:
        ev = (c.get("evidence") or [{}])[0]
        if ev.get("url"):
            evidence_citations.append(
                {
                    "title": c.get("product_name"),
                    "url": ev.get("url"),
                    "reason": "Top similar competitor evidence",
                }
            )
    llm_citations = llm_summary.get("citations", [])
    citations = [*evidence_citations, *llm_citations][:15]

    insight_doc = {
        "job_id": ctx.job_id,
        "positioning_matrix": matrix,
        "top_similar_competitors": [c.get("product_name", c["competitor_id"]) for c in top],
        "key_market_signals": top_claims,
        "ai_summary": llm_summary.get("summary"),
        "citations": citations,
        "gap_analysis": llm_summary.get("gap_analysis", []),
        "risk_notes": llm_summary.get("risk_notes", []),
    }

    await insight_repo.save(ctx.job_id, insight_doc)
    return {
        "matrix_points": len(matrix),
        "top_claims": len(top_claims),
    }
