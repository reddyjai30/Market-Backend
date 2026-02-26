from __future__ import annotations

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.deps import db_dep
from app.core.security import require_write_access
from app.db.repositories.source_controls import SourceControlRepository
from app.schemas.admin import SourceControlResponse, SourceControlUpdateRequest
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
