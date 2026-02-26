from __future__ import annotations

from app.core.config import get_settings
from app.utils.url import domain_of


def is_domain_allowed(url: str) -> bool:
    settings = get_settings()
    domain = domain_of(url)
    if not domain:
        return False

    allowlist = settings.allowlist_domains
    blocklist = settings.blocklist_domains

    if blocklist and any(domain == d or domain.endswith(f".{d}") for d in blocklist):
        return False

    if allowlist:
        return any(domain == d or domain.endswith(f".{d}") for d in allowlist)

    return True
