from __future__ import annotations

from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.connectors.base import Connector
from app.connectors.ecommerce.browser_capture import capture_page
from app.utils.domain_policy import is_domain_allowed
from app.utils.rate_limit import domain_rate_limiter
from app.utils.url import domain_of


class GenericPageScraper(Connector):
    def __init__(self) -> None:
        self.settings = get_settings()
        self.timeout = self.settings.http_timeout_seconds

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
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/123.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "Upgrade-Insecure-Requests": "1",
        }
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True, headers=headers) as client:
            try:
                response = await client.get(url)
                response.raise_for_status()
                result = {
                    "url": str(response.url),
                    "status_code": response.status_code,
                    "html": response.text,
                    "headers": dict(response.headers),
                }
            except httpx.HTTPStatusError as exc:
                if not self.settings.browser_render_enabled:
                    raise
                browser_result = await capture_page(url)
                if browser_result.get("rendered_html"):
                    return {
                        "url": browser_result.get("rendered_url") or url,
                        "status_code": exc.response.status_code,
                        "html": exc.response.text,
                        "headers": dict(exc.response.headers),
                        **browser_result,
                    }
                raise
        browser_result = await capture_page(result["url"])
        if browser_result:
            result.update(browser_result)
        return result
