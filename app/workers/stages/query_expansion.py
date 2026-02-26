from app.workers.stages import PipelineContext


async def run_query_expansion(ctx: PipelineContext) -> dict:
    req = ctx.request
    queries = await ctx.llm.expand_queries(req["product_idea"], req.get("keywords", []))
    ctx.state["expanded_queries"] = queries
    ctx.state["social_query"] = " ".join(queries[:4])
    return {
        "queries": queries,
        "social_query": ctx.state["social_query"],
    }
