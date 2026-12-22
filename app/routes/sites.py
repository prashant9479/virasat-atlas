"""Heritage site endpoints."""
import hashlib
import json
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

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
from app.routes.deps import get_current_user
from app.schemas.heritage import (
    NearbyList,
    SiteCreate,
    SiteDetail,
    SiteGallery,
    SiteImage,
    SiteList,
    SiteOut,
    SiteType,
)
from app.services import claims, dates, site_images, site_service

router = APIRouter(prefix="/sites", tags=["sites"])

_optional_bearer = HTTPBearer(auto_error=False)


async def require_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_optional_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Like get_current_user, but a missing header is 401 rather than the framework's 403."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return await get_current_user(credentials, db)


@router.get("", response_model=SiteList)
async def list_sites(
    site_type: SiteType | None = Query(default=None, alias="type"),
    era: str | None = Query(default=None, max_length=50),
    theme: str | None = Query(default=None, max_length=50),
    unesco: bool | None = None,
    state: str | None = Query(default=None, max_length=60),
    limit: int = Query(default=500, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> SiteList:
    """List sites, optionally filtered by type, era, theme, UNESCO status and state, in pages of up to 500."""
    return await site_service.list_sites(db, site_type, era, theme, unesco, state, limit, offset)


# Declared before /{site_id} so "nearby" is never read as an id.
@router.get("/nearby", response_model=NearbyList)
async def nearby_sites(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    radius_km: float = Query(default=25, gt=0, le=500),
    db: AsyncSession = Depends(get_db),
) -> NearbyList:
    """Sites within radius_km of a point, nearest first."""
    return await site_service.nearby_sites(db, lat, lng, radius_km)


def site_slug(name: str) -> str:
    """Readable link form of a name: "Rani ki Vav" -> "rani-ki-vav"."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@router.get("/slug/{slug}", response_model=SiteDetail)
async def get_site_by_slug(slug: str, db: AsyncSession = Depends(get_db)) -> SiteDetail:
    """One site found by its readable name, so a shared link can say site=rani-ki-vav."""
    sites = (await db.execute(select(Site))).scalars().all()
    wanted = site_slug(slug)
    match = next((s for s in sites if site_slug(s.name) == wanted), None)
    if match is None:
        raise HTTPException(status_code=404, detail="No site with that name")
    return await site_service.get_site_detail(db, match.id)


@router.get("/{site_id}", response_model=SiteDetail)
async def get_site(site_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> SiteDetail:
    """One site with its field entries."""
    return await site_service.get_site_detail(db, site_id)


@router.get("/{site_id}/timeline")
async def site_timeline(site_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    """Dates in the archive about this monument, oldest first: from its description and from approved claims.
    Each date says where it came from, so a reader can check it."""
    site = await site_service.get_site_detail(db, site_id)
    items = [{"text": site.description, "key": "description", "source": "description",
              "source_note": site.description_source or "Site record"}]
    rows = await db.execute(claims.public_claims().where(ArchiveClaim.site_id == site_id).order_by(ArchiveClaim.id).limit(100))
    for row in rows:
        claim = claims.public_output(row)
        text = claim.statement if dates.find_dates(claim.statement) else (claim.excerpt or "")
        items.append({"text": text, "key": str(claim.id), "source": "claim", "claim_id": str(claim.id),
                      "url": f"/claim.html?id={claim.id}"})
    return {"site_id": str(site_id), "events": dates.merge_same_dates(dates.timeline(items))}


async def _uploaded_site_photos(db: AsyncSession, site) -> list[dict]:
    """Build gallery entries from user-uploaded field entry photos and approved photo contributions."""
    slug = site_slug(site.name)
    site_url = f"/index.html?site={slug}"
    photos: list[dict] = []
    seen_hashes: set[str] = set()

    entries = (
        await db.scalars(
            select(Entry)
            .where(Entry.site_id == site.id, Entry.image_path.is_not(None))
            .order_by(Entry.created_at.desc())
            .limit(20)
        )
    ).all()
    if entries:
        img_names = [e.image_path for e in entries if e.image_path]
        img_rows = (await db.scalars(select(EntryImage).where(EntryImage.name.in_(img_names)))).all()
        for row in img_rows:
            seen_hashes.add(hashlib.sha256(row.data).hexdigest())
        for ent in entries:
            if not ent.image_path:
                continue
            photos.append({
                "image_url": f"/media/{ent.image_path}",
                "page_url": site_url,
                "title": ent.title or f"{site.name} (uploaded photo)",
                "credit": ent.author or "Field contributor",
                "license": "User uploaded photo",
            })

    contribs = (
        await db.scalars(
            select(PhotoContribution)
            .where(PhotoContribution.site_id == site.id, PhotoContribution.status == "approved")
            .order_by(PhotoContribution.created_at.desc())
            .limit(20)
        )
    ).all()
    for contrib in contribs:
        if contrib.sha256 in seen_hashes:
            continue
        seen_hashes.add(contrib.sha256)
        photos.append({
            "image_url": f"/api/v1/contributions/{contrib.id}/public-image",
            "page_url": site_url,
            "title": f"{site.name} (visitor contribution)",
            "credit": contrib.contributor or "Community contributor",
            "license": "CC BY-SA 4.0 · Visitor contribution",
        })
    return photos


@router.get("/{site_id}/image", response_model=SiteImage)
async def get_site_image(site_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> SiteImage:
    """A representative photo for the site (archive lookup, falling back to uploaded photos)."""
    site = await site_service.get_site_detail(db, site_id)  # 404 if the site does not exist
    image = await site_images.get_site_image(site.name)
    if image:
        return SiteImage(**image)
    uploaded = await _uploaded_site_photos(db, site)
    if uploaded:
        first = uploaded[0]
        return SiteImage(
            image_url=first["image_url"],
            page_url=first["page_url"],
            title=first["title"],
            source=first["credit"],
        )
    return SiteImage()


@router.get("/{site_id}/images", response_model=SiteGallery)
async def get_site_images(site_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> SiteGallery:
    """Uploaded user photos plus freely licensed archive photos of the place."""
    site = await site_service.get_site_detail(db, site_id)  # 404 if the site does not exist
    limit = site_images.CRAFT_GALLERY_MAX if site.site_type == "craft" else site_images.GALLERY_MAX
    uploaded = await _uploaded_site_photos(db, site)
    archive = await site_images.get_site_gallery(site.name, limit)
    return SiteGallery(photos=[*uploaded, *archive])


THEN_NOW = Path(__file__).resolve().parents[2] / "frontend" / "assets" / "then_now.json"


@router.get("/{site_id}/then-now")
async def get_then_now(site_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    """An old public-domain photograph and a modern free-licensed one of the same place, with credits. 404 if none."""
    site = await site_service.get_site_detail(db, site_id)  # 404 if the site does not exist
    try:
        pair = json.loads(THEN_NOW.read_text(encoding="utf-8")).get(site.name)
    except (OSError, ValueError):
        pair = None
    if not pair:
        raise HTTPException(404, "No then-and-now pair for this place.")
    return pair


@router.post("", response_model=SiteOut, status_code=201)
async def create_site(
    data: SiteCreate,
    _: User = Depends(require_user),
    db: AsyncSession = Depends(get_db),
) -> SiteOut:
    """Add a site. Requires a bearer token."""
    return await site_service.create_site(db, data)


class SiteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    site_type: SiteType | None = None
    era: str | None = Field(default=None, max_length=50)
    century: int | None = Field(default=None, ge=-30, le=21)
    district: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=60)
    description: str | None = Field(default=None, max_length=10000)
    folklore: str | None = Field(default=None, max_length=5000)


async def delete_site_record(db: AsyncSession, site_id: uuid.UUID) -> bool:
    """Remove a site and its dependent records safely. Returns False if not found."""
    site = await db.get(Site, site_id)
    if site is None:
        return False
    # Clean up linked entry images and rows
    entry_rows = (await db.scalars(select(Entry).where(Entry.site_id == site_id))).all()
    for ent in entry_rows:
        if ent.image_path:
            await db.execute(delete(EntryImage).where(EntryImage.name == ent.image_path))
        await db.delete(ent)
    # Remove dependent claims/decisions, photo contributions, 3D reviews/assets, and unlink submissions
    claim_ids = (await db.scalars(select(ArchiveClaim.id).where(ArchiveClaim.site_id == site_id))).all()
    if claim_ids:
        await db.execute(delete(ArchiveDecision).where(ArchiveDecision.claim_id.in_(claim_ids)))
        await db.execute(delete(ArchiveClaim).where(ArchiveClaim.id.in_(claim_ids)))
    await db.execute(delete(ArchiveDecision).where(ArchiveDecision.site_id == site_id))
    await db.execute(delete(PhotoContribution).where(PhotoContribution.site_id == site_id))
    await db.execute(delete(RealModelReview).where(RealModelReview.site_id == site_id))
    await db.execute(delete(LandmarkAsset).where(LandmarkAsset.site_id == site_id))
    subs = (await db.scalars(select(SiteSubmission).where(SiteSubmission.created_site_id == site_id))).all()
    for sub in subs:
        sub.created_site_id = None
    await db.delete(site)
    await db.commit()
    await site_service.reindex(db)
    return True


@router.patch("/{site_id}", response_model=SiteOut)
async def update_site(
    site_id: uuid.UUID,
    data: SiteUpdate,
    _: User = Depends(require_archivist),
    db: AsyncSession = Depends(get_db),
) -> SiteOut:
    """Edit a published heritage site (researchers only)."""
    site = await db.get(Site, site_id)
    if site is None:
        raise HTTPException(404, "Site not found.")
    if data.name is not None:
        site.name = data.name.strip()
    if data.site_type is not None:
        site.site_type = data.site_type
    if data.era is not None:
        site.era = data.era.strip() or None
    if data.century is not None:
        site.century = data.century
    if data.district is not None:
        site.district = data.district.strip() or None
    if data.state is not None:
        site.state = await site_service.canonical_state(db, data.state) if data.state.strip() else None
    if data.description is not None:
        site.description = data.description.strip()
    if data.folklore is not None:
        site.folklore = data.folklore.strip() or None
    await db.commit()
    await db.refresh(site)
    await site_service.reindex(db)
    return site_service.site_out(site, 0)


@router.delete("/{site_id}", status_code=204)
async def delete_site(
    site_id: uuid.UUID,
    _: User = Depends(require_archivist),
    db: AsyncSession = Depends(get_db),
):
    """Delete a published heritage site (researchers only)."""
    if not await delete_site_record(db, site_id):
        raise HTTPException(404, "Site not found.")
