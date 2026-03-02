from __future__ import annotations

from app.core.config import Settings


def validate_runtime_settings(settings: Settings) -> list[str]:
    warnings: list[str] = []

    if settings.llm_provider == "disabled":
        warnings.append("LLM_PROVIDER is disabled; AI summaries/expansion will use fallback heuristics.")
    elif settings.llm_provider == "auto":
        has_azure = bool(settings.azure_openai_endpoint and settings.azure_openai_api_key)
        has_openai = bool(settings.openai_api_key)
        if not has_azure and not has_openai:
            warnings.append("No LLM provider credentials found; fallback heuristics will be used.")

    if settings.llm_provider in {"azure", "auto"}:
        if settings.llm_provider == "azure" and (
            not settings.azure_openai_endpoint or not settings.azure_openai_api_key
        ):
            warnings.append("Azure provider selected but Azure credentials are missing.")

    if settings.llm_provider in {"openai", "auto"} and settings.llm_provider == "openai":
        if not settings.openai_api_key:
            warnings.append("OpenAI provider selected but OPENAI_API_KEY is missing.")

    if not settings.reddit_client_id or not settings.reddit_client_secret:
        warnings.append(
            "Reddit API credentials missing; reddit will fall back to web-search results with limited metrics."
        )

    if not settings.youtube_api_key:
        warnings.append("YouTube API key missing; youtube social stage may be partial.")

    if "rapidapi" in settings.discovery_providers and not settings.rapidapi_key:
        warnings.append(
            "DISCOVERY_SEARCH_PROVIDERS includes rapidapi but RAPIDAPI_KEY is missing; "
            "falling back to the remaining providers."
        )

    if "serpapi" in settings.discovery_providers and not settings.serpapi_api_key:
        warnings.append(
            "DISCOVERY_SEARCH_PROVIDERS includes serpapi but SERPAPI_API_KEY is missing; "
            "falling back to the remaining providers."
        )

    if settings.browser_render_enabled or settings.browser_screenshot_enabled:
        warnings.append(
            "Browser rendering/screenshot capture is enabled; ensure Playwright is installed "
            "and browser binaries are available on the runtime host."
        )

    if settings.llm_extraction_enabled and settings.llm_provider == "disabled":
        warnings.append(
            "LLM extraction fallback is enabled but LLM_PROVIDER is disabled; only DOM heuristics "
            "will be used for weak pages."
        )

    if settings.queue_backend == "redis" and not settings.redis_url:
        warnings.append("QUEUE_BACKEND=redis but REDIS_URL is missing.")

    return warnings
