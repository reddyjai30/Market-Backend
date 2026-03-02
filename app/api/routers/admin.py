from __future__ import annotations

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.deps import db_dep
from app.core.security import require_write_access
from app.db.repositories.social import SocialRepository
from app.db.repositories.source_controls import SourceControlRepository
from app.schemas.admin import SourceControlResponse, SourceControlUpdateRequest
from app.schemas.devvit import DevvitRedditIngestRequest, DevvitRedditIngestResponse
from app.utils.serialization import to_jsonable

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_write_access)])


@router.get("/sources", response_model=SourceControlResponse)
async def get_source_controls(db: AsyncIOMotorDatabase = Depends(db_dep)) -> SourceControlResponse:
    repo = SourceControlRepository(db)
    doc = await repo.get()
    clean = to_jsonable(doc)
    return SourceControlResponse(**clean)


@router.post("/sources", response_model=SourceControlResponse)
async def update_source_controls(
    payload: SourceControlUpdateRequest,
    db: AsyncIOMotorDatabase = Depends(db_dep),
) -> SourceControlResponse:
    repo = SourceControlRepository(db)
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    doc = await repo.update(updates)
    clean = to_jsonable(doc)
    return SourceControlResponse(**clean)


@router.post("/devvit/reddit-ingest", response_model=DevvitRedditIngestResponse)
async def ingest_devvit_reddit(
    payload: DevvitRedditIngestRequest,
    db: AsyncIOMotorDatabase = Depends(db_dep),
) -> DevvitRedditIngestResponse:
    repo = SocialRepository(db)

    docs = []
    for item in payload.items:
        doc = item.model_dump()
        doc["source"] = "reddit"
        doc["source_label"] = doc.get("source_label") or "Reddit (devvit)"
        doc["source_variant"] = doc.get("source_variant") or "devvit"
        docs.append(doc)

    await repo.upsert_many(payload.job_id, docs)
    return DevvitRedditIngestResponse(
        job_id=payload.job_id,
        ingested=len(docs),
        query=payload.query,
    )
