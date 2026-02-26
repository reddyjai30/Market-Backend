from fastapi import APIRouter, Request

from app.core.metrics import metrics_response
from app.core.time import utc_now

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    return {"ok": True, "timestamp": utc_now().isoformat()}


@router.get("/ready")
async def ready(request: Request) -> dict:
    warnings = getattr(request.app.state, "startup_warnings", [])
    return {
        "ok": True,
        "timestamp": utc_now().isoformat(),
        "warnings": warnings,
        "provider": getattr(request.app.state, "llm_provider", "unknown"),
        "version": getattr(request.app.state, "app_version", "unknown"),
    }


@router.get("/metrics")
async def metrics():
    return metrics_response()
