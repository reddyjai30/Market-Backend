from __future__ import annotations

import asyncio
import time
from collections import defaultdict

from app.core.config import get_settings


class DomainRateLimiter:
    def __init__(self) -> None:
        settings = get_settings()
        self._min_interval = max(0.0, float(settings.per_domain_min_interval_seconds))
        self._lock = asyncio.Lock()
        self._next_allowed: dict[str, float] = defaultdict(float)

    async def wait_turn(self, domain: str) -> None:
        if self._min_interval <= 0:
            return

        while True:
            async with self._lock:
                now = time.monotonic()
                nxt = self._next_allowed.get(domain, 0.0)
                if now >= nxt:
                    self._next_allowed[domain] = now + self._min_interval
                    return
                sleep_for = nxt - now
            await asyncio.sleep(sleep_for)


domain_rate_limiter = DomainRateLimiter()
