from __future__ import annotations

import hashlib


def fingerprint(*parts: str) -> str:
    payload = "|".join((p or "").strip().lower() for p in parts)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()
