"""Visitor photo contributions for building 3D models. Uploading is public; looking at the photos is for researchers."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from app.core.rate_limit import rate_limit
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.contribution import PhotoContribution
from app.models.site import Site
from app.models.user import User
from app.routes.archive import require_archivist
from app.services import contributions as service
from app.services.entry_service import read_upload

router = APIRouter(tags=["contributions"])


def visitor_id(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return (forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown"))[:64]


@router.post("/sites/{site_id}/contributions", status_code=201, dependencies=[Depends(rate_limit("upload", 10, 60))])
async def contribute_photo(
    site_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(),
    rights: bool = Form(False),
    name: str = Form(""),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Offer one photo of a place. It stays private until a researcher approves it."""
    if not rights:
        raise HTTPException(422, "Confirm that you took this photo and share it under the CC BY-SA 4.0 licence.")
    if await db.get(Site, site_id) is None:
        raise HTTPException(404, "Site not found.")
    data = await read_upload(file, service.MAX_UPLOAD_MB)
    try:
        service.limiter.check(visitor_id(request))
        jpeg, width, height, digest = service.clean_photo(data)
    except service.ContributionError as error:
        raise HTTPException(422, str(error)) from None
    db.add(PhotoContribution(site_id=site_id, data=jpeg, sha256=digest, width=width, height=height,
                             contributor=(name.strip()[:80] or None)))
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "This photo was already sent for this place. Thank you!") from None
    return {"status": "pending", "message": "Thank you. A researcher will check your photo before it is used."}


@router.get("/sites/{site_id}/contributions/count")
async def contribution_count(site_id: uuid.UUID, response: Response, db: AsyncSession = Depends(get_db)) -> dict:
    """How many approved photos exist for the place, and how many are waiting. Counts only: no photos are shown."""
    response.headers["Cache-Control"] = "no-store"
    if await db.get(Site, site_id) is None:
        raise HTTPException(404, "Site not found.")
    rows = (await db.execute(select(PhotoContribution.status, func.count()).where(PhotoContribution.site_id == site_id)
                             .group_by(PhotoContribution.status))).all()
    counts = {status: number for status, number in rows}
    return {"approved": counts.get("approved", 0), "pending": counts.get("pending", 0), "goal": service.GOAL}


@router.get("/contributions")
async def list_contributions(status: str = "pending", _: User = Depends(require_archivist), db: AsyncSession = Depends(get_db)) -> dict:
    if status not in {"pending", "approved", "rejected"}:
        raise HTTPException(422, "Choose pending, approved or rejected.")
    rows = (await db.execute(
        select(PhotoContribution, Site.name).join(Site, Site.id == PhotoContribution.site_id)
        .where(PhotoContribution.status == status).order_by(PhotoContribution.created_at).limit(100))).all()
    return {"items": [{"id": str(c.id), "site_id": str(c.site_id), "site_name": name, "contributor": c.contributor,
                       "width": c.width, "height": c.height, "created_at": c.created_at.isoformat()} for c, name in rows]}


@router.get("/contributions/{contribution_id}/image")
async def contribution_image(contribution_id: uuid.UUID, _: User = Depends(require_archivist), db: AsyncSession = Depends(get_db)):
    row = await db.get(PhotoContribution, contribution_id)
    if row is None:
        raise HTTPException(404, "Photo not found.")
    return Response(row.data, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/contributions/{contribution_id}/public-image")
async def public_contribution_image(contribution_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Serve visitor photo publicly only once approved by a researcher."""
    row = await db.get(PhotoContribution, contribution_id)
    if row is None or row.status != "approved":
        raise HTTPException(404, "Approved photo not found.")
    return Response(row.data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


class Review(BaseModel):
    status: str


@router.post("/contributions/{contribution_id}/review")
async def review_contribution(contribution_id: uuid.UUID, body: Review, user: User = Depends(require_archivist),
                              db: AsyncSession = Depends(get_db)) -> dict:
    if body.status not in {"approved", "rejected"}:
        raise HTTPException(422, "Choose approved or rejected.")
    row = await db.get(PhotoContribution, contribution_id)
    if row is None:
        raise HTTPException(404, "Photo not found.")
    row.status, row.reviewed_by, row.reviewed_at = body.status, user.id, datetime.now(timezone.utc)
    await db.commit()
    return {"id": str(row.id), "status": row.status}
