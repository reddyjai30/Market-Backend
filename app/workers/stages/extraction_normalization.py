from __future__ import annotations

import asyncio
from typing import Any

from app.connectors.ecommerce.generic_page_scraper import GenericPageScraper
from app.core.config import get_settings
from app.core.time import utc_now
from app.db.repositories.competitors import CompetitorRepository
from app.db.repositories.snapshots import SnapshotRepository
from app.utils.hash import fingerprint
from app.utils.parsing import parse_product_page
from app.utils.url import domain_of
from app.workers.stages import PipelineContext

RICH_FIELDS = (
    "brand",
    "product_name",
    "description",
    "price",
    "currency",
    "pack_size",
    "claims",
    "rating",
    "review_count",
    "market_rank",
    "market_rank_source",
    "image_url",
    "ingredients",
)


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, set, dict)):
        return len(value) == 0
    return False


def _first_present(*values: Any) -> Any:
    for value in values:
        if not _is_missing(value):
            return value
    return None


def _merge_llm_fields(parsed: dict[str, Any], llm_fields: dict[str, Any]) -> dict[str, Any]:
    if not llm_fields:
        return parsed

    merged = dict(parsed)
    for key in RICH_FIELDS:
        candidate = llm_fields.get(key)
        if key == "claims" and candidate:
            existing = [str(item).strip().lower() for item in merged.get("claims", []) if str(item).strip()]
            llm_claims = [str(item).strip().lower() for item in candidate if str(item).strip()]
            merged["claims"] = sorted(set(existing + llm_claims))
            continue
        if _is_missing(merged.get(key)) and not _is_missing(candidate):
            merged[key] = candidate

    llm_confidence = llm_fields.get("confidence")
    try:
        if llm_confidence is not None:
            merged["extraction_confidence"] = max(
                float(merged.get("extraction_confidence") or 0),
                min(float(llm_confidence), 1.0),
            )
    except (TypeError, ValueError):
        merged["extraction_confidence"] = max(float(merged.get("extraction_confidence") or 0), 0.75)

    if llm_fields and merged.get("parser_plugin") == "builtin":
        merged["parser_plugin"] = "builtin+llm"
    return merged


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
    failures: list[dict[str, Any]] = []
    dedup: dict[str, dict[str, Any]] = {}
    semaphore = asyncio.Semaphore(settings.max_parallel_fetches)
    llm_budget = settings.llm_extraction_max_pages if settings.llm_extraction_enabled else 0
    llm_budget_lock = asyncio.Lock()

    async def maybe_extract_with_llm(
        row: dict[str, Any], parsed: dict[str, Any], fetched: dict[str, Any]
    ) -> dict[str, Any]:
        nonlocal llm_budget
        if not settings.llm_extraction_enabled:
            return {}
        if float(parsed.get("extraction_confidence") or 0) >= settings.llm_extraction_min_confidence:
            return {}

        async with llm_budget_lock:
            if llm_budget <= 0:
                return {}
            llm_budget -= 1

        text_excerpt = str(parsed.get("raw_text_excerpt") or "")[: settings.llm_extraction_max_chars]
        payload = {
            "url": fetched["url"],
            "page_title": row.get("title"),
            "search_snippet": row.get("snippet"),
            "search_rank": row.get("search_rank"),
            "current_parse": {k: parsed.get(k) for k in RICH_FIELDS},
            "content_excerpt": text_excerpt,
        }
        try:
            return await ctx.llm.extract_product_fields(payload)
        except Exception:  # noqa: BLE001
            return {}

    async def process_row(row: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        url = row["url"]
        async with semaphore:
            try:
                fetched = await scraper.fetch(url)
                parsed_html = fetched.get("rendered_html") or fetched["html"]
                if settings.html_snapshot_enabled:
                    max_chars = int(settings.html_snapshot_max_kb * 1024)
                    await snapshots.save_snapshot(
                        job_id=ctx.job_id,
                        url=fetched.get("rendered_url") or fetched["url"],
                        domain=domain_of(fetched.get("rendered_url") or fetched["url"]),
                        html=parsed_html[:max_chars],
                        status_code=int(fetched["status_code"]),
                        screenshot_base64=fetched.get("screenshot_base64"),
                        screenshot_content_type=fetched.get("screenshot_content_type"),
                        rendered=bool(fetched.get("rendered")),
                        capture_error=fetched.get("capture_error"),
                        capture_warning=fetched.get("capture_warning"),
                    )

                parsed = parse_product_page(fetched["url"], parsed_html)
                llm_fields = await maybe_extract_with_llm(row, parsed, fetched)
                parsed = _merge_llm_fields(parsed, llm_fields)
                parsed.pop("raw_text_excerpt", None)

                product_name = parsed.get("product_name")
                if product_name == "unknown product":
                    product_name = None

                cid = fingerprint(
                    fetched["url"],
                    product_name or row.get("title") or "",
                    str(parsed.get("pack_size", "")),
                )
                competitor = {
                    "competitor_id": cid,
                    "brand": _first_present(parsed.get("brand"), row.get("brand")),
                    "product_name": product_name or row.get("title") or "unknown product",
                    "price": _first_present(parsed.get("price"), row.get("price")),
                    "currency": _first_present(parsed.get("currency"), row.get("currency")) or "USD",
                    "pack_size": _first_present(parsed.get("pack_size"), row.get("pack_size")),
                    "claims": parsed.get("claims", []),
                    "rating": _first_present(parsed.get("rating"), row.get("rating")),
                    "review_count": _first_present(parsed.get("review_count"), row.get("review_count")),
                    "market_rank": _first_present(parsed.get("market_rank"), row.get("market_rank")),
                    "market_rank_source": _first_present(
                        parsed.get("market_rank_source"),
                        row.get("market_rank_source"),
                    ),
                    "image_url": _first_present(parsed.get("image_url"), row.get("image_url")),
                    "description": _first_present(
                        parsed.get("description"),
                        row.get("description"),
                        row.get("snippet"),
                    ),
                    "ingredients": _first_present(parsed.get("ingredients"), row.get("ingredients")),
                    "similarity_score": 0.0,
                    "premium_score": 0.0,
                    "search_rank": row.get("search_rank"),
                    "search_hits": row.get("search_hits", 1),
                    "discovery_sources": row.get("sources", []),
                    "discovery_queries": row.get("queries", []),
                    "last_scanned_at": utc_now(),
                    "extraction_confidence": parsed.get("extraction_confidence", 0),
                    "parser_plugin": parsed.get("parser_plugin", "builtin"),
                    "evidence": [
                        {
                            "url": fetched.get("rendered_url") or fetched["url"],
                            "title": row.get("title") or product_name or "Source page",
                            "source": "ecommerce",
                            "snippet": _first_present(row.get("description"), row.get("snippet")),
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
    return {
        "extracted": len(competitors),
        "blocked": blocked,
        "failures": failures,
        "llm_fallbacks_used": max(settings.llm_extraction_max_pages - llm_budget, 0),
    }
