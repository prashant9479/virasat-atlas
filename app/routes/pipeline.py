"""Authenticated workflow overview and draft-generation controls."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from app.core.rate_limit import rate_limit
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models.archive import ArchiveClaim, ArchiveDocument
from app.models.pipeline import AIBudget, AIJob
from app.models.user import User
from app.routes.archive import require_archivist
from app.schemas.pipeline import DraftRequest, JobOut
from app.services import archive_ai

router = APIRouter(prefix="/pipeline", tags=["pipeline"], dependencies=[Depends(require_archivist)])


@router.get("")
async def overview(db: AsyncSession = Depends(get_db)):
    documents = dict((await db.execute(select(ArchiveDocument.status, func.count()).group_by(ArchiveDocument.status))).all())
    claims = dict((await db.execute(select(ArchiveClaim.status, func.count()).group_by(ArchiveClaim.status))).all())
    jobs = dict((await db.execute(select(AIJob.status, func.count()).group_by(AIJob.status))).all())
    budget = await db.get(AIBudget, 1)
    return {"documents": documents, "claims": claims, "jobs": jobs,
            "providers": archive_ai.provider_status(), "reserved_usd": (budget.reserved_microusd if budget else 0) / 1_000_000}


@router.get("/adaption/models")
async def discover_models():
    if not settings.ADAPTION_API_KEY.get_secret_value():
        raise HTTPException(409, "Set ADAPTION_API_KEY on the server first.")
    try:
        async with archive_ai.adaption_client() as client:
            options = {"x_organization_id": settings.ADAPTION_ORGANIZATION_ID} if settings.ADAPTION_ORGANIZATION_ID else {}
            response = await client.models.list(**options)
        return {"models": [{"id": item.id, "name": item.display_name} for item in response.data]}
    except Exception:
        raise HTTPException(502, "Could not verify Adaption model access. Check the server credential, organization and SDK.") from None


@router.get("/documents/{document_id}/jobs", response_model=list[JobOut])
async def list_jobs(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return (await db.scalars(select(AIJob).where(AIJob.document_id == document_id).order_by(AIJob.created_at.desc()))).all()


@router.post("/documents/{document_id}/drafts", response_model=JobOut, dependencies=[Depends(rate_limit("ai", 30, 60))])
async def drafts(document_id: uuid.UUID, data: DraftRequest,
                 user: User = Depends(require_archivist), db: AsyncSession = Depends(get_db)):
    return await archive_ai.create_job(db, document_id, user.id, data)
