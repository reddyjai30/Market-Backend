from __future__ import annotations

import time

from fastapi import Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware

REQUEST_COUNT = Counter(
    "market_intel_http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "market_intel_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "path"],
)
JOB_CREATED = Counter("market_intel_jobs_created_total", "Total created jobs")
JOB_FAILED = Counter("market_intel_jobs_failed_total", "Total failed jobs")
JOB_REQUEUED = Counter("market_intel_jobs_requeued_total", "Total auto-requeued jobs")
JOB_DEAD_LETTERED = Counter("market_intel_jobs_dead_lettered_total", "Total dead-lettered jobs")


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start

        path = request.url.path
        method = request.method
        status = str(response.status_code)

        REQUEST_COUNT.labels(method=method, path=path, status=status).inc()
        REQUEST_LATENCY.labels(method=method, path=path).observe(elapsed)
        return response


def metrics_response() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
