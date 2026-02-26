from __future__ import annotations

from fastapi import Header, HTTPException, status

from app.core.config import get_settings


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    if not authorization.lower().startswith("bearer "):
        return None
    return authorization.split(" ", 1)[1].strip()


def _is_authorized(x_api_key: str | None, authorization: str | None) -> bool:
    settings = get_settings()

    api_keys = settings.api_keys
    tokens = settings.bearer_tokens
    bearer = _extract_bearer(authorization)

    if x_api_key and x_api_key in api_keys:
        return True
    if bearer and bearer in tokens:
        return True
    return False


async def require_internal_api_key(
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> None:
    settings = get_settings()
    protected = bool(settings.api_keys or settings.bearer_tokens)
    if not protected:
        return

    if not _is_authorized(x_api_key, authorization):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")


async def require_write_access(
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> None:
    settings = get_settings()
    protected = bool(settings.api_keys or settings.bearer_tokens)
    if not protected:
        return
    if not _is_authorized(x_api_key, authorization):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")


async def require_read_access(
    x_api_key: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> None:
    settings = get_settings()
    protected = bool(settings.api_keys or settings.bearer_tokens)
    if not protected:
        return

    if settings.allow_public_read and not settings.enforce_auth_on_reads:
        return

    if not _is_authorized(x_api_key, authorization):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
