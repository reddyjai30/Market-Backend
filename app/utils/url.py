from urllib.parse import urlparse


EXCLUDED_DOMAINS = {
    "reddit.com",
    "youtube.com",
    "youtu.be",
    "x.com",
    "twitter.com",
    "facebook.com",
    "instagram.com",
    "linkedin.com",
}


def domain_of(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().replace("www.", "")
    except Exception:
        return ""


def is_candidate_product_domain(url: str) -> bool:
    host = domain_of(url)
    if not host:
        return False
    return all(not host.endswith(d) for d in EXCLUDED_DOMAINS)
