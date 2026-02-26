from __future__ import annotations

from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.connectors.base import Connector
from app.utils.domain_policy import is_domain_allowed
from app.utils.rate_limit import domain_rate_limiter
from app.utils.url import domain_of


class GenericPageScraper(Connector):
    def __init__(self) -> None:
        settings = get_settings()
        self.timeout = settings.http_timeout_seconds

    async def health(self) -> dict[str, Any]:
        return {"scraper": "generic", "ok": True}

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.6, min=0.6, max=5),
        retry=retry_if_exception_type((httpx.HTTPError, TimeoutError)),
    )
    async def fetch(self, url: str) -> dict[str, Any]:
        if not is_domain_allowed(url):
            raise PermissionError("Domain not allowed by policy")

        domain = domain_of(url)
        if domain:
            await domain_rate_limiter.wait_turn(domain)

        headers = {
            "User-Agent": "market-intelligence-bot/1.0 (+https://example.com/bot)",
            "Accept": "text/html,application/xhtml+xml",
        }
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True, headers=headers) as client:
            response = await client.get(url)
            response.raise_for_status()
            return {
                "url": str(response.url),
                "status_code": response.status_code,
                "html": response.text,
                "headers": dict(response.headers),
            }
