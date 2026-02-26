from __future__ import annotations

from collections import defaultdict

from app.db.repositories.canonical_products import CanonicalProductRepository
from app.db.repositories.competitors import CompetitorRepository
from app.utils.text import canonical_product_key, normalize_unit_size
from app.workers.stages import PipelineContext


async def run_canonicalization(ctx: PipelineContext) -> dict:
    competitors = list(ctx.state.get("competitors", []))
    if not competitors:
        return {"canonical_groups": 0, "canonical_records": 0}

    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in competitors:
        key = canonical_product_key(row.get("brand"), row.get("product_name"), row.get("pack_size"))
        grouped[key].append(row)

    canonical_docs: list[dict] = []
    deduped_competitors: list[dict] = []

    for canonical_key, rows in grouped.items():
        winner = max(rows, key=lambda x: float(x.get("extraction_confidence") or 0))
        winner["canonical_key"] = canonical_key
        qty, unit = normalize_unit_size(winner.get("pack_size"))
        winner["normalized_size_value"] = qty
        winner["normalized_size_unit"] = unit
        deduped_competitors.append(winner)
        canonical_docs.append(
            {
                "canonical_key": canonical_key,
                "brand": winner.get("brand"),
                "name": winner.get("product_name"),
                "normalized_size_value": qty,
                "normalized_size_unit": unit,
                "product_refs": [r.get("competitor_id") for r in rows],
                "primary_competitor_id": winner.get("competitor_id"),
            }
        )

    ctx.state["competitors"] = deduped_competitors

    comp_repo = CompetitorRepository(ctx.db)
    can_repo = CanonicalProductRepository(ctx.db)
    await comp_repo.upsert_many(ctx.job_id, deduped_competitors)
    await can_repo.upsert_many(ctx.job_id, canonical_docs)

    return {
        "canonical_groups": len(grouped),
        "canonical_records": len(canonical_docs),
        "deduped_competitors": len(deduped_competitors),
    }
