from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.deps import db_dep, job_service_dep
from app.core.security import require_read_access, require_write_access
from app.db.repositories.snapshots import SnapshotRepository
from app.models.enums import SocialSort, SortBy
from app.schemas.competitors import CompetitorListResponse
from app.schemas.insights import InsightsResponse
from app.schemas.jobs import (
    JobCreateRequest,
    JobCreateResponse,
    JobProgressResponse,
    JobStatusResponse,
    RetryRequest,
)
from app.schemas.social import SocialListResponse
from app.schemas.trends import TrendsResponse
from app.services.insight_service import InsightService
from app.services.product_service import ProductService
from app.services.social_service import SocialService
from app.services.trend_service import TrendService
from app.utils.serialization import to_jsonable

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=JobCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    payload: JobCreateRequest,
    job_service=Depends(job_service_dep),
    _: None = Depends(require_write_access),
) -> JobCreateResponse:
    created = await job_service.create_and_dispatch(payload.model_dump())
    return JobCreateResponse(**created)


@router.get("/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: str,
    job_service=Depends(job_service_dep),
    _: None = Depends(require_read_access),
) -> JobStatusResponse:
    job = await job_service.get_status(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    data = to_jsonable(job)
    return JobStatusResponse(
        job_id=data["_id"],
        status=data.get("status"),
        progress_pct=data.get("progress_pct", 0),
        current_stage=data.get("current_stage"),
        created_at=data.get("created_at"),
        started_at=data.get("started_at"),
        finished_at=data.get("finished_at"),
        summary=data.get("summary", {}),
        partial_failures=data.get("partial_failures", []),
    )


@router.get("/{job_id}/progress", response_model=JobProgressResponse)
async def get_job_progress(
    job_id: str,
    job_service=Depends(job_service_dep),
    _: None = Depends(require_read_access),
) -> JobProgressResponse:
    progress = await job_service.get_progress(job_id)
    if not progress:
        raise HTTPException(status_code=404, detail="Job not found")
    clean = to_jsonable(progress)
    return JobProgressResponse(**clean)


@router.post("/{job_id}/retry")
async def retry_job(
    job_id: str,
    payload: RetryRequest,
    job_service=Depends(job_service_dep),
    _: None = Depends(require_write_access),
) -> dict:
    try:
        return await job_service.retry_job(
            job_id,
            from_stage=payload.from_stage,
            only_failed_sources=payload.only_failed_sources,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{job_id}/competitors", response_model=CompetitorListResponse)
async def get_competitors(
    job_id: str,
    db: AsyncIOMotorDatabase = Depends(db_dep),
    _: None = Depends(require_read_access),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    brand: str | None = None,
    price_min: float | None = None,
    price_max: float | None = None,
    claims: list[str] | None = Query(default=None),
    pack_size: str | None = None,
    sort_by: SortBy = SortBy.SIMILARITY,
) -> CompetitorListResponse:
    service = ProductService(db)
    items, total = await service.list_competitors(
        job_id=job_id,
        page=page,
        page_size=page_size,
        brand=brand,
        price_min=price_min,
        price_max=price_max,
        claims=claims,
        pack_size=pack_size,
        sort_by=sort_by,
    )

    clean = to_jsonable(items)
    return CompetitorListResponse(
        items=clean,
        meta={"total": total, "page": page, "page_size": page_size},
    )


@router.get("/{job_id}/social", response_model=SocialListResponse)
async def get_social_buzz(
    job_id: str,
    db: AsyncIOMotorDatabase = Depends(db_dep),
    _: None = Depends(require_read_access),
    query: str = Query(default=""),
    sources: list[str] | None = Query(default=None),
    sort: SocialSort = SocialSort.RELEVANT,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
) -> SocialListResponse:
    service = SocialService(db)
    items, total = await service.list_social(
        job_id=job_id,
        page=page,
        page_size=page_size,
        sources=sources,
        sort=sort,
    )

    clean = to_jsonable(items)
    return SocialListResponse(
        query=query,
        items=clean,
        meta={"total": total, "page": page, "page_size": page_size},
    )


@router.get("/{job_id}/insights", response_model=InsightsResponse)
async def get_insights(
    job_id: str,
    db: AsyncIOMotorDatabase = Depends(db_dep),
    _: None = Depends(require_read_access),
) -> InsightsResponse:
    service = InsightService(db)
    doc = await service.get(job_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Insights not found for this job")

    clean = to_jsonable(doc)
    return InsightsResponse(**clean)


@router.get("/{job_id}/trends", response_model=TrendsResponse)
async def get_trends(
    job_id: str,
    db: AsyncIOMotorDatabase = Depends(db_dep),
    _: None = Depends(require_read_access),
) -> TrendsResponse:
    service = TrendService(db)
    doc = await service.get(job_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Trends not found for this job")

    clean = to_jsonable(doc)
    return TrendsResponse(**clean)


@router.get("/{job_id}/snapshots")
async def get_snapshots(
    job_id: str,
    db: AsyncIOMotorDatabase = Depends(db_dep),
    _: None = Depends(require_read_access),
    domain: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    repo = SnapshotRepository(db)
    items, total = await repo.list(job_id, domain=domain, page=page, page_size=page_size)
    return {
        "items": to_jsonable(items),
        "meta": {"total": total, "page": page, "page_size": page_size},
    }
