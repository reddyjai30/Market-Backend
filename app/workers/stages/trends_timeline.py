from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from app.db.repositories.competitors import CompetitorRepository
from app.db.repositories.trends import TrendsRepository
from app.workers.stages import PipelineContext


async def run_trends_timeline(ctx: PipelineContext) -> dict:
    trend_repo = TrendsRepository(ctx.db)
    comp_repo = CompetitorRepository(ctx.db)

    social_items = ctx.state.get("social_items", [])
    claim_rows = await comp_repo.aggregate_claims(ctx.job_id)

    daily_keywords: dict[str, int] = defaultdict(int)
    for item in social_items:
        created = item.get("created_at")
        if created is None:
            continue
        date_key = created.date().isoformat()
        daily_keywords[date_key] += 1

    now = datetime.now(timezone.utc)

    keyword_series = [
        {
            "key": "social_mentions",
            "points": [
                {"date": date_key, "value": value}
                for date_key, value in sorted(daily_keywords.items())
            ],
        }
    ]
    if not keyword_series[0]["points"]:
        keyword_series[0]["points"] = [{"date": now.date().isoformat(), "value": 0}]

    seven_days = now - timedelta(days=7)
    thirty_days = now - timedelta(days=30)
    last_7 = sum(1 for item in social_items if item.get("created_at") and item["created_at"] >= seven_days)
    last_30 = sum(1 for item in social_items if item.get("created_at") and item["created_at"] >= thirty_days)
    keyword_series.append(
        {
            "key": "social_mentions_windows",
            "points": [
                {"date": "last_7_days", "value": last_7},
                {"date": "last_30_days", "value": last_30},
            ],
        }
    )

    claim_frequency = [
        {
            "key": row.get("_id") or "unknown",
            "points": [{"date": "current", "value": row.get("count", 0)}],
        }
        for row in claim_rows[:10]
    ]

    new_events = [
        {
            "type": "new_product_detection",
            "count": len(ctx.state.get("competitors", [])),
            "label": "Products detected in this run",
            "evidence": [
                {
                    "competitor_id": c.get("competitor_id"),
                    "name": c.get("product_name"),
                    "url": (c.get("evidence") or [{}])[0].get("url"),
                }
                for c in ctx.state.get("competitors", [])[:10]
            ],
        }
    ]

    doc = {
        "job_id": ctx.job_id,
        "keyword_growth": keyword_series,
        "claim_frequency": claim_frequency,
        "new_product_events": new_events,
    }
    await trend_repo.save(ctx.job_id, doc)

    return {
        "keyword_series": len(keyword_series),
        "claim_series": len(claim_frequency),
    }
