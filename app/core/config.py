from __future__ import annotations

from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="dev", alias="APP_ENV")
    app_name: str = Field(default="market-intelligence-backend", alias="APP_NAME")
    api_prefix: str = Field(default="/api/v1", alias="API_PREFIX")
    app_version: str = Field(default="0.2.0", alias="APP_VERSION")

    mongo_uri: str = Field(default="mongodb://localhost:27017", alias="MONGO_URI")
    mongo_db: str = Field(default="market_intel", alias="MONGO_DB")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    enable_nightly: bool = Field(default=False, alias="ENABLE_NIGHTLY")
    nightly_cron: str = Field(default="0 2 * * *", alias="NIGHTLY_CRON")
    nightly_timezone: str = Field(default="America/Chicago", alias="NIGHTLY_TIMEZONE")

    allow_public_read: bool = Field(default=True, alias="ALLOW_PUBLIC_READ")
    internal_api_key: str | None = Field(default=None, alias="INTERNAL_API_KEY")
    internal_api_keys: str | None = Field(default=None, alias="INTERNAL_API_KEYS")
    auth_bearer_tokens: str | None = Field(default=None, alias="AUTH_BEARER_TOKENS")
    enforce_auth_on_reads: bool = Field(default=False, alias="ENFORCE_AUTH_ON_READS")

    llm_provider: str = Field(default="auto", alias="LLM_PROVIDER")
    llm_enable_fallback: bool = Field(default=True, alias="LLM_ENABLE_FALLBACK")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    openai_embedding_model: str = Field(
        default="text-embedding-3-small", alias="OPENAI_EMBEDDING_MODEL"
    )

    azure_openai_endpoint: str | None = Field(default=None, alias="AZURE_OPENAI_ENDPOINT")
    azure_openai_api_key: str | None = Field(default=None, alias="AZURE_OPENAI_API_KEY")
    azure_openai_deployment: str = Field(default="gpt-4.1", alias="AZURE_OPENAI_DEPLOYMENT")
    azure_openai_api_version: str = Field(
        default="2024-12-01-preview", alias="AZURE_OPENAI_API_VERSION"
    )
    azure_embedding_deployment: str | None = Field(
        default=None, alias="AZURE_EMBEDDING_DEPLOYMENT"
    )

    reddit_client_id: str | None = Field(default=None, alias="REDDIT_CLIENT_ID")
    reddit_client_secret: str | None = Field(default=None, alias="REDDIT_CLIENT_SECRET")
    reddit_user_agent: str = Field(default="market-intelligence-bot/1.0", alias="REDDIT_USER_AGENT")
    youtube_api_key: str | None = Field(default=None, alias="YOUTUBE_API_KEY")

    http_timeout_seconds: int = Field(default=20, alias="HTTP_TIMEOUT_SECONDS")
    discovery_search_providers: str | None = Field(
        default="serpapi,duckduckgo,rapidapi", alias="DISCOVERY_SEARCH_PROVIDERS"
    )
    discovery_site_domains: str | None = Field(
        default="amazon.com,walmart.com,target.com,instacart.com",
        alias="DISCOVERY_SITE_DOMAINS",
    )
    max_site_queries_per_term: int = Field(default=3, alias="MAX_SITE_QUERIES_PER_TERM")
    max_discovery_results: int = Field(default=40, alias="MAX_DISCOVERY_RESULTS")
    max_pages_per_job: int = Field(default=60, alias="MAX_PAGES_PER_JOB")
    max_social_results: int = Field(default=80, alias="MAX_SOCIAL_RESULTS")
    max_parallel_fetches: int = Field(default=8, alias="MAX_PARALLEL_FETCHES")
    per_domain_min_interval_seconds: float = Field(
        default=0.5, alias="PER_DOMAIN_MIN_INTERVAL_SECONDS"
    )
    ecom_allowlist_domains: str | None = Field(default=None, alias="ECOM_ALLOWLIST_DOMAINS")
    ecom_blocklist_domains: str | None = Field(default=None, alias="ECOM_BLOCKLIST_DOMAINS")
    rapidapi_key: str | None = Field(default=None, alias="RAPIDAPI_KEY")
    rapidapi_host: str | None = Field(
        default="real-time-web-search.p.rapidapi.com", alias="RAPIDAPI_HOST"
    )
    rapidapi_search_url: str = Field(
        default="https://real-time-web-search.p.rapidapi.com/search",
        alias="RAPIDAPI_SEARCH_URL",
    )
    serpapi_api_key: str | None = Field(default=None, alias="SERPAPI_API_KEY")
    serpapi_search_url: str = Field(
        default="https://serpapi.com/search.json",
        alias="SERPAPI_SEARCH_URL",
    )
    serpapi_engine: str = Field(default="google", alias="SERPAPI_ENGINE")
    serpapi_tbm: str | None = Field(default="shop", alias="SERPAPI_TBM")
    html_snapshot_enabled: bool = Field(default=True, alias="HTML_SNAPSHOT_ENABLED")
    html_snapshot_max_kb: int = Field(default=512, alias="HTML_SNAPSHOT_MAX_KB")
    browser_render_enabled: bool = Field(default=False, alias="BROWSER_RENDER_ENABLED")
    browser_screenshot_enabled: bool = Field(default=False, alias="BROWSER_SCREENSHOT_ENABLED")
    browser_screenshot_full_page: bool = Field(
        default=True, alias="BROWSER_SCREENSHOT_FULL_PAGE"
    )
    browser_render_timeout_seconds: int = Field(default=20, alias="BROWSER_RENDER_TIMEOUT_SECONDS")
    browser_screenshot_max_kb: int = Field(default=256, alias="BROWSER_SCREENSHOT_MAX_KB")
    llm_extraction_enabled: bool = Field(default=True, alias="LLM_EXTRACTION_ENABLED")
    llm_extraction_min_confidence: float = Field(
        default=0.68, alias="LLM_EXTRACTION_MIN_CONFIDENCE"
    )
    llm_extraction_max_pages: int = Field(default=10, alias="LLM_EXTRACTION_MAX_PAGES")
    llm_extraction_max_chars: int = Field(default=6000, alias="LLM_EXTRACTION_MAX_CHARS")

    queue_backend: str = Field(default="inprocess", alias="QUEUE_BACKEND")
    redis_url: str | None = Field(default=None, alias="REDIS_URL")
    redis_queue_key: str = Field(default="market_intel:jobs", alias="REDIS_QUEUE_KEY")
    redis_processing_queue_key: str = Field(
        default="market_intel:jobs:processing", alias="REDIS_PROCESSING_QUEUE_KEY"
    )
    redis_delayed_queue_key: str = Field(
        default="market_intel:jobs:delayed", alias="REDIS_DELAYED_QUEUE_KEY"
    )
    redis_dead_letter_queue_key: str = Field(
        default="market_intel:jobs:dead", alias="REDIS_DEAD_LETTER_QUEUE_KEY"
    )
    worker_concurrency: int = Field(default=2, alias="WORKER_CONCURRENCY")
    worker_retry_max_attempts: int = Field(default=3, alias="WORKER_RETRY_MAX_ATTEMPTS")
    worker_retry_base_delay_seconds: int = Field(default=30, alias="WORKER_RETRY_BASE_DELAY_SECONDS")
    worker_retry_max_delay_seconds: int = Field(default=600, alias="WORKER_RETRY_MAX_DELAY_SECONDS")
    worker_poll_timeout_seconds: int = Field(default=2, alias="WORKER_POLL_TIMEOUT_SECONDS")
    worker_delayed_promote_interval_seconds: float = Field(
        default=1.0, alias="WORKER_DELAYED_PROMOTE_INTERVAL_SECONDS"
    )
    worker_promote_batch_size: int = Field(default=100, alias="WORKER_PROMOTE_BATCH_SIZE")
    worker_recover_processing_on_startup: bool = Field(
        default=True, alias="WORKER_RECOVER_PROCESSING_ON_STARTUP"
    )

    @model_validator(mode="after")
    def _validate_provider(self):
        provider = self.llm_provider.strip().lower()
        if provider not in {"auto", "azure", "openai", "disabled"}:
            raise ValueError("LLM_PROVIDER must be one of: auto, azure, openai, disabled")

        if provider == "azure":
            if not (self.azure_openai_endpoint and self.azure_openai_api_key):
                raise ValueError(
                    "LLM_PROVIDER=azure requires AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY"
                )
        if provider == "openai":
            if not self.openai_api_key:
                raise ValueError("LLM_PROVIDER=openai requires OPENAI_API_KEY")

        if self.queue_backend not in {"inprocess", "redis"}:
            raise ValueError("QUEUE_BACKEND must be inprocess or redis")
        if self.queue_backend == "redis" and not self.redis_url:
            raise ValueError("QUEUE_BACKEND=redis requires REDIS_URL")

        if self.max_parallel_fetches < 1:
            raise ValueError("MAX_PARALLEL_FETCHES must be >= 1")
        if self.max_site_queries_per_term < 0:
            raise ValueError("MAX_SITE_QUERIES_PER_TERM must be >= 0")
        if self.worker_concurrency < 1:
            raise ValueError("WORKER_CONCURRENCY must be >= 1")
        if self.browser_render_timeout_seconds < 1:
            raise ValueError("BROWSER_RENDER_TIMEOUT_SECONDS must be >= 1")
        if self.browser_screenshot_max_kb < 16:
            raise ValueError("BROWSER_SCREENSHOT_MAX_KB must be >= 16")
        if not 0 <= self.llm_extraction_min_confidence <= 1:
            raise ValueError("LLM_EXTRACTION_MIN_CONFIDENCE must be between 0 and 1")
        if self.llm_extraction_max_pages < 0:
            raise ValueError("LLM_EXTRACTION_MAX_PAGES must be >= 0")
        if self.llm_extraction_max_chars < 500:
            raise ValueError("LLM_EXTRACTION_MAX_CHARS must be >= 500")
        if self.worker_retry_max_attempts < 0:
            raise ValueError("WORKER_RETRY_MAX_ATTEMPTS must be >= 0")
        if self.worker_retry_base_delay_seconds < 1:
            raise ValueError("WORKER_RETRY_BASE_DELAY_SECONDS must be >= 1")
        if self.worker_retry_max_delay_seconds < self.worker_retry_base_delay_seconds:
            raise ValueError(
                "WORKER_RETRY_MAX_DELAY_SECONDS must be >= WORKER_RETRY_BASE_DELAY_SECONDS"
            )
        if self.worker_poll_timeout_seconds < 1:
            raise ValueError("WORKER_POLL_TIMEOUT_SECONDS must be >= 1")
        if self.worker_delayed_promote_interval_seconds <= 0:
            raise ValueError("WORKER_DELAYED_PROMOTE_INTERVAL_SECONDS must be > 0")
        if self.worker_promote_batch_size < 1:
            raise ValueError("WORKER_PROMOTE_BATCH_SIZE must be >= 1")
        if not self.redis_queue_key.strip():
            raise ValueError("REDIS_QUEUE_KEY cannot be empty")
        if not self.redis_processing_queue_key.strip():
            raise ValueError("REDIS_PROCESSING_QUEUE_KEY cannot be empty")
        if not self.redis_delayed_queue_key.strip():
            raise ValueError("REDIS_DELAYED_QUEUE_KEY cannot be empty")
        if not self.redis_dead_letter_queue_key.strip():
            raise ValueError("REDIS_DEAD_LETTER_QUEUE_KEY cannot be empty")
        providers = self.discovery_providers
        unsupported = [p for p in providers if p not in {"duckduckgo", "rapidapi", "serpapi"}]
        if unsupported:
            raise ValueError(
                "DISCOVERY_SEARCH_PROVIDERS contains unsupported values: "
                + ", ".join(sorted(set(unsupported)))
            )

        return self

    @staticmethod
    def _split_csv(raw: str | None) -> list[str]:
        if not raw:
            return []
        return [item.strip() for item in raw.split(",") if item.strip()]

    @property
    def allowlist_domains(self) -> list[str]:
        return [d.lower() for d in self._split_csv(self.ecom_allowlist_domains)]

    @property
    def blocklist_domains(self) -> list[str]:
        return [d.lower() for d in self._split_csv(self.ecom_blocklist_domains)]

    @property
    def discovery_providers(self) -> list[str]:
        configured = [p.lower() for p in self._split_csv(self.discovery_search_providers)]
        ordered: list[str] = []

        def add(provider: str) -> None:
            if provider and provider not in ordered:
                ordered.append(provider)

        if self.serpapi_api_key:
            add("serpapi")

        for provider in configured:
            add(provider)

        if not ordered:
            add("serpapi" if self.serpapi_api_key else "duckduckgo")

        return ordered

    @property
    def discovery_domains(self) -> list[str]:
        return [d.lower() for d in self._split_csv(self.discovery_site_domains)]

    @property
    def api_keys(self) -> set[str]:
        keys = set(self._split_csv(self.internal_api_keys))
        if self.internal_api_key:
            keys.add(self.internal_api_key.strip())
        return {k for k in keys if k}

    @property
    def bearer_tokens(self) -> set[str]:
        return set(self._split_csv(self.auth_bearer_tokens))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
