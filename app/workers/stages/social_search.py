from __future__ import annotations

import asyncio

from app.connectors.social.reddit_api import RedditApiConnector
from app.connectors.social.youtube_api import YouTubeApiConnector
from app.core.config import get_settings
from app.db.repositories.social import SocialRepository
from app.db.repositories.source_controls import SourceControlRepository
from app.utils.text import text_similarity
from app.workers.stages import PipelineContext


async def run_social_search(ctx: PipelineContext) -> dict:
    req_sources = ctx.request.get("sources", {})
    source_ctrl = await SourceControlRepository(ctx.db).get()
    if not source_ctrl.get("social_enabled", True):
        ctx.state["social_items"] = []
        return {"skipped": True, "reason": "social disabled by admin"}

    if not req_sources.get("social", False):
        ctx.state["social_items"] = []
        return {"skipped": True, "reason": "social disabled"}

    settings = get_settings()
    prompt = ctx.request["product_idea"]
    query = ctx.state.get("social_query") or prompt

    social_items: list[dict] = []
    failures = []

    reddit = RedditApiConnector()
    youtube = YouTubeApiConnector()

    search_tasks: list[tuple[str, object]] = []
    if source_ctrl.get("reddit_enabled", True):
        search_tasks.append(("reddit", reddit.search(query, limit=min(40, settings.max_social_results))))

    if source_ctrl.get("youtube_enabled", True):
        search_tasks.append(
            ("youtube", youtube.search(query, limit=min(40, settings.max_social_results)))
        )

    if search_tasks:
        results = await asyncio.gather(
            *(task for _, task in search_tasks),
            return_exceptions=True,
        )
        for (source_name, _), result in zip(search_tasks, results):
            if isinstance(result, Exception):
                failures.append({"source": source_name, "error": str(result)})
                continue
            social_items.extend(result)

    for item in social_items:
        text = f"{item.get('title', '')} {item.get('text', '')}"
        item["relevance_score"] = round(text_similarity(prompt, text), 4)

    social_items = sorted(social_items, key=lambda x: x.get("relevance_score", 0), reverse=True)
    social_items = social_items[: settings.max_social_results]

    repo = SocialRepository(ctx.db)
    await repo.upsert_many(ctx.job_id, social_items)

    ctx.state["social_items"] = social_items
    return {
        "query": query,
        "fetched": len(social_items),
        "failures": failures,
    }
