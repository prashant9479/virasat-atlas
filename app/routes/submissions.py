"""Visitor monument submissions: open to submit, private until verified by a researcher."""
import hashlib
import uuid
from datetime import datetime, timezone
from typing import Literal, get_args

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.models.archive import ArchiveClaim, ArchiveDecision
from app.models.contribution import PhotoContribution
from app.models.entry import Entry
from app.models.entry_image import EntryImage
from app.models.pipeline import LandmarkAsset, RealModelReview
from app.models.site import Site
from app.models.site_submission import SiteSubmission
from app.models.user import User
from app.routes.archive import require_archivist
from app.schemas.heritage import SiteType
from app.services import contributions as contrib_service
from app.services import entry_service, site_service
from app.utils.geo import haversine

router = APIRouter(prefix="/site-submissions", tags=["site submissions"])


def _clean_opt(value: str | None, limit: int) -> str | None:
    text = (value or "").strip()
    return text[:limit] if text else None


def _parse_int(raw: str | None, low: int, high: int, label: str) -> int | None:
    if raw is None or not raw.strip():
        return None
    try:
        val = int(raw)
    except ValueError:
        raise HTTPException(422, f"{label} must be a whole number.")
    if not low <= val <= high:
        raise HTTPException(422, f"{label} must be between {low} and {high}.")
    return val


@router.post("", status_code=201, dependencies=[Depends(rate_limit("upload", 10, 60))])
async def submit_monument(
    name: str = Form(min_length=2, max_length=200),
    site_type: str = Form(...),
    lat: float = Form(ge=-90, le=90),
    lng: float = Form(ge=-180, le=180),
    description: str = Form(min_length=10, max_length=10000),
    era: str | None = Form(default=None, max_length=50),
    century: str | None = Form(default=None),
    district: str | None = Form(default=None, max_length=100),
    state: str | None = Form(default=None, max_length=60),
    folklore: str | None = Form(default=None, max_length=5000),
    contributor_name: str | None = Form(default=None, max_length=100),
    source_note: str | None = Form(default=None, max_length=300),
    photo: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Allow a visitor to propose a historical monument. Held as pending until researcher review."""
    if site_type not in get_args(SiteType):
        raise HTTPException(422, f"site_type must be one of: {', '.join(get_args(SiteType))}")
    century_val = _parse_int(century, -30, 21, "century")

    clean_state = await site_service.canonical_state(db, state) if state and state.strip() else None
    if clean_state is None:
        clean_state = await site_service.nearest_state(db, lat, lng)

    photo_bytes = photo_w = photo_h = None
    if photo is not None and (photo.filename or "").strip():
        raw = await entry_service.read_upload(photo, contrib_service.MAX_UPLOAD_MB)
        try:
            photo_bytes, photo_w, photo_h, _ = contrib_service.clean_photo(raw)
        except contrib_service.ContributionError as exc:
            raise HTTPException(422, str(exc)) from None

    submission = SiteSubmission(
        name=name.strip(),
        site_type=site_type,
        era=_clean_opt(era, 50),
        century=century_val,
        district=_clean_opt(district, 100),
        state=clean_state,
        lat=round(lat, 6),
        lng=round(lng, 6),
        description=description.strip(),
        folklore=_clean_opt(folklore, 5000),
        themes=[],
        contributor_name=_clean_opt(contributor_name, 100),
        source_note=_clean_opt(source_note, 300),
        photo_data=photo_bytes,
        photo_width=photo_w,
        photo_height=photo_h,
        status="pending",
    )
    db.add(submission)
    await db.commit()
    await db.refresh(submission)
    return {
        "id": str(submission.id),
        "status": submission.status,
        "message": "Thank you! Your monument submission is waiting for researcher verification before appearing on the public map.",
    }


@router.get("")
async def list_submissions(
    status: Literal["pending", "approved", "rejected"] = "pending",
    _: User = Depends(require_archivist),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """List visitor monument submissions for researcher verification."""
    rows = (
        await db.scalars(
            select(SiteSubmission)
            .where(SiteSubmission.status == status)
            .order_by(SiteSubmission.created_at.desc())
            .limit(100)
        )
    ).all()
    sites = (await db.scalars(select(Site))).all()
    items = []
    for sub in rows:
        nearest = None
        best_m = 500.0
        for s in sites:
            d = haversine(sub.lat, sub.lng, s.lat, s.lng)
            if d < best_m:
                best_m = d
                nearest = {"id": str(s.id), "name": s.name, "distance_m": round(d)}
        items.append({
            "id": str(sub.id),
            "name": sub.name,
            "site_type": sub.site_type,
            "era": sub.era,
            "century": sub.century,
            "district": sub.district,
            "state": sub.state,
            "lat": sub.lat,
            "lng": sub.lng,
            "description": sub.description,
            "folklore": sub.folklore,
            "contributor_name": sub.contributor_name,
            "source_note": sub.source_note,
            "has_photo": sub.photo_data is not None,
            "photo_width": sub.photo_width,
            "photo_height": sub.photo_height,
            "status": sub.status,
            "reviewer_note": sub.reviewer_note,
            "created_site_id": str(sub.created_site_id) if sub.created_site_id else None,
            "nearby_existing": nearest,
            "created_at": sub.created_at.isoformat(),
        })
    return {"items": items}


@router.get("/{submission_id}/photo")
async def submission_photo(
    submission_id: uuid.UUID,
    _: User = Depends(require_archivist),
    db: AsyncSession = Depends(get_db),
):
    sub = await db.get(SiteSubmission, submission_id)
    if sub is None or sub.photo_data is None:
        raise HTTPException(404, "Photo not found.")
    return Response(sub.photo_data, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


class SubmissionReview(BaseModel):
    status: Literal["approved", "rejected"]
    reviewer_note: str | None = Field(default=None, max_length=1200)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    site_type: SiteType | None = None
    era: str | None = Field(default=None, max_length=50)
    century: int | None = Field(default=None, ge=-30, le=21)
    district: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=60)
    description: str | None = Field(default=None, max_length=10000)
    folklore: str | None = Field(default=None, max_length=5000)


@router.post("/{submission_id}/review")
async def review_submission(
    submission_id: uuid.UUID,
    body: SubmissionReview,
    user: User = Depends(require_archivist),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Approve or reject a visitor monument submission. Approval publishes the monument to the public map."""
    sub = await db.get(SiteSubmission, submission_id)
    if sub is None:
        raise HTTPException(404, "Monument submission not found.")
    if sub.status == "approved" and sub.created_site_id is not None:
        raise HTTPException(409, "This monument submission was already approved and published.")

    now = datetime.now(timezone.utc)
    sub.reviewer_note = _clean_opt(body.reviewer_note, 1200)
    sub.reviewed_by = user.id
    sub.reviewed_at = now

    if body.status == "rejected":
        sub.status = "rejected"
        await db.commit()
        return {"id": str(sub.id), "status": sub.status, "site_id": None}

    # Apply researcher edits before publishing
    name = (body.name or sub.name).strip()
    site_type = body.site_type or sub.site_type
    era = body.era.strip() if body.era is not None and body.era.strip() else sub.era
    century = body.century if body.century is not None else sub.century
    district = body.district.strip() if body.district is not None and body.district.strip() else sub.district
    state = (await site_service.canonical_state(db, body.state) if body.state and body.state.strip() else sub.state)
    description = (body.description if body.description is not None else sub.description).strip()
    folklore = body.folklore.strip() if body.folklore is not None and body.folklore.strip() else sub.folklore

    source_Parts = [p for p in (sub.source_note, f"Contributed by {sub.contributor_name}" if sub.contributor_name else None, "Verified by researcher") if p]
    site = Site(
        name=name,
        site_type=site_type,
        era=era,
        century=century,
        district=district,
        state=state,
        lat=sub.lat,
        lng=sub.lng,
        description=description,
        description_source="; ".join(source_Parts)[:300],
        folklore=folklore,
        themes=list(sub.themes or []),
        unesco=False,
    )
    db.add(site)
    await db.flush()

    if sub.photo_data is not None:
        image_name = entry_service.save_image(db, sub.photo_data, ".jpg")
        db.add(Entry(
            site_id=site.id,
            state=site.state,
            title=f"{site.name} — visitor contribution",
            body=description,
            kind="photo",
            language="en",
            author=sub.contributor_name or "Community contributor",
            lat=site.lat,
            lng=site.lng,
            image_path=image_name,
            tags={"site_type": site.site_type, "era": site.era, "century": site.century, "themes": [], "language": "en", "source": "submission"},
        ))
        digest = hashlib.sha256(sub.photo_data).hexdigest()
        db.add(PhotoContribution(
            site_id=site.id,
            data=sub.photo_data,
            sha256=digest,
            width=sub.photo_width or 0,
            height=sub.photo_height or 0,
            contributor=sub.contributor_name,
            status="approved",
            reviewed_by=user.id,
            reviewed_at=now,
        ))

    sub.status = "approved"
    sub.created_site_id = site.id
    await db.commit()
    await site_service.reindex(db)
    return {"id": str(sub.id), "status": sub.status, "site_id": str(site.id)}


class SubmissionEdit(BaseModel):
    reviewer_note: str | None = Field(default=None, max_length=1200)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    site_type: SiteType | None = None
    era: str | None = Field(default=None, max_length=50)
    century: int | None = Field(default=None, ge=-30, le=21)
    district: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=60)
    description: str | None = Field(default=None, max_length=10000)
    folklore: str | None = Field(default=None, max_length=5000)


@router.patch("/{submission_id}")
async def update_submission(
    submission_id: uuid.UUID,
    body: SubmissionEdit,
    _: User = Depends(require_archivist),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Edit a submission (and sync edits to its published Site if already approved)."""
    sub = await db.get(SiteSubmission, submission_id)
    if sub is None:
        raise HTTPException(404, "Monument submission not found.")
    if body.name is not None:
        sub.name = body.name.strip()
    if body.site_type is not None:
        sub.site_type = body.site_type
    if body.era is not None:
        sub.era = body.era.strip() or None
    if body.century is not None:
        sub.century = body.century
    if body.district is not None:
        sub.district = body.district.strip() or None
    if body.state is not None:
        sub.state = await site_service.canonical_state(db, body.state) if body.state.strip() else None
    if body.description is not None:
        sub.description = body.description.strip()
    if body.folklore is not None:
        sub.folklore = body.folklore.strip() or None
    if body.reviewer_note is not None:
        sub.reviewer_note = _clean_opt(body.reviewer_note, 1200)

    if sub.created_site_id is not None:
        site = await db.get(Site, sub.created_site_id)
        if site is not None:
            site.name = sub.name
            site.site_type = sub.site_type
            site.era = sub.era
            site.century = sub.century
            site.district = sub.district
            site.state = sub.state
            site.description = sub.description
            site.folklore = sub.folklore
    await db.commit()
    if sub.created_site_id is not None:
        await site_service.reindex(db)
    return {"id": str(sub.id), "status": sub.status, "site_id": str(sub.created_site_id) if sub.created_site_id else None}


@router.delete("/{submission_id}", status_code=204)
async def delete_submission(
    submission_id: uuid.UUID,
    _: User = Depends(require_archivist),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a submission, and unpublish its Site from the map if it was approved."""
    from app.routes.sites import delete_site_record

    sub = await db.get(SiteSubmission, submission_id)
    if sub is None:
        raise HTTPException(404, "Monument submission not found.")
    site_id = sub.created_site_id
    await db.delete(sub)
    await db.commit()
    if site_id is not None:
        await delete_site_record(db, site_id)
    return Response(status_code=204)
