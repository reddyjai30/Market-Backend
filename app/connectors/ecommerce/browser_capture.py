from __future__ import annotations

import base64
from typing import Any

from app.core.config import get_settings


async def capture_page(url: str) -> dict[str, Any]:
    settings = get_settings()
    if not (settings.browser_render_enabled or settings.browser_screenshot_enabled):
        return {}

    try:
        from playwright.async_api import async_playwright
    except Exception as exc:  # noqa: BLE001
        return {"capture_error": f"playwright unavailable: {exc}"}

    timeout_ms = settings.browser_render_timeout_seconds * 1000

    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            page = await browser.new_page(
                viewport={"width": 1440, "height": 1200},
                user_agent="Mozilla/5.0 (compatible; MarketIntelBot/1.0)",
            )
            await page.goto(url, wait_until="networkidle", timeout=timeout_ms)

            result: dict[str, Any] = {
                "rendered": True,
                "rendered_url": page.url,
            }
            if settings.browser_render_enabled:
                result["rendered_html"] = await page.content()
            if settings.browser_screenshot_enabled:
                image = await page.screenshot(full_page=settings.browser_screenshot_full_page)
                if len(image) <= settings.browser_screenshot_max_kb * 1024:
                    result["screenshot_base64"] = base64.b64encode(image).decode("ascii")
                    result["screenshot_content_type"] = "image/png"
                else:
                    result["capture_warning"] = (
                        "screenshot skipped because it exceeded "
                        f"{settings.browser_screenshot_max_kb} KB"
                    )
            await browser.close()
            return result
    except Exception as exc:  # noqa: BLE001
        return {"capture_error": str(exc)}
