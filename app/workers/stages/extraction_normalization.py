from __future__ import annotations

import asyncio

from app.connectors.ecommerce.generic_page_scraper import GenericPageScraper
from app.core.config import get_settings
from app.core.time import utc_now
from app.db.repositories.competitors import CompetitorRepository
from app.db.repositories.snapshots import SnapshotRepository
from app.utils.hash import fingerprint
from app.utils.parsing import parse_product_page
from app.utils.url import domain_of
from app.workers.stages import PipelineContext


async def run_extraction_normalization(ctx: PipelineContext) -> dict:
    settings = get_settings()
    repo = CompetitorRepository(ctx.db)
    snapshots = SnapshotRepository(ctx.db)
    scraper = GenericPageScraper()

    rows = ctx.state.get("candidate_urls", [])
    if not rows:
        ctx.state["competitors"] = []
        return {"extracted": 0, "blocked": 0}

    blocked = 0
    failures: list[dict] = []
    dedup: dict[str, dict] = {}
    semaphore = asyncio.Semaphore(settings.max_parallel_fetches)

    async def process_row(row: dict) -> tuple[dict | None, dict | None]:
        url = row["url"]
        async with semaphore:
            try:
                fetched = await scraper.fetch(url)
                html = fetched["html"]
                if settings.html_snapshot_enabled:
                    max_chars = int(settings.html_snapshot_max_kb * 1024)
                    await snapshots.save_snapshot(
                        job_id=ctx.job_id,
                        url=fetched["url"],
                        domain=domain_of(fetched["url"]),
                        html=html[:max_chars],
                        status_code=int(fetched["status_code"]),
                    )

                parsed = parse_product_page(fetched["url"], html)
                cid = fingerprint(
                    fetched["url"],
                    parsed.get("product_name", ""),
                    str(parsed.get("pack_size", "")),
                )
                competitor = {
                    "competitor_id": cid,
                    "brand": parsed.get("brand"),
                    "product_name": parsed.get("product_name"),
                    "price": parsed.get("price"),
                    "currency": parsed.get("currency") or "USD",
                    "pack_size": parsed.get("pack_size"),
                    "claims": parsed.get("claims", []),
                    "rating": parsed.get("rating"),
                    "image_url": parsed.get("image_url"),
                    "description": parsed.get("description"),
                    "similarity_score": 0.0,
                    "premium_score": 0.0,
                    "last_scanned_at": utc_now(),
                    "extraction_confidence": parsed.get("extraction_confidence", 0),
                    "parser_plugin": parsed.get("parser_plugin", "builtin"),
                    "evidence": [
                        {
                            "url": fetched["url"],
                            "title": row.get("title"),
                            "source": "ecommerce",
                            "snippet": row.get("snippet"),
                        }
                    ],
                }
                return competitor, None
            except Exception as exc:  # noqa: BLE001
                fail = {"source": domain_of(url) or url, "error": str(exc)}
                return None, fail

    results = await asyncio.gather(*(process_row(row) for row in rows))
    for competitor, failure in results:
        if failure:
            blocked += 1
            failures.append(failure)
            continue
        assert competitor is not None
        cid = competitor["competitor_id"]
        existing = dedup.get(cid)
        if not existing or competitor["extraction_confidence"] > existing["extraction_confidence"]:
            dedup[cid] = competitor

    competitors = list(dedup.values())
    await repo.upsert_many(ctx.job_id, competitors)

    ctx.state["competitors"] = competitors
    return {"extracted": len(competitors), "blocked": blocked, "failures": failures}
