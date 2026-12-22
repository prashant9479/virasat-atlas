import hashlib
import json
import re
import uuid
from pathlib import Path
from urllib.parse import urlparse

from pydantic import BaseModel, field_validator
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models.pipeline import LandmarkAsset, RealModelReview
from app.models.site import Site
from app.models.user import User
from app.routes.archive import require_archivist
from app.services.entry_service import read_upload
from app.services import footprints, real_models
from app.services.landmarks import PILOT, sketchfab_search, validate_glb

router = APIRouter(prefix="/landmarks", tags=["landmarks"])

RECONSTRUCTIONS = Path(__file__).resolve().parents[2] / "frontend" / "assets" / "reconstructions" / "manifest.json"


def reconstruction_for(name: str) -> dict | None:
    """A rebuild of this monument from free photos (point cloud, photo count, credits), or None."""
    try:
        entry = json.loads(RECONSTRUCTIONS.read_text(encoding="utf-8")).get(name)
    except (OSError, ValueError):
        return None
    if not entry:
        return None
    return {"view_url": f"/reconstruction.html?name={entry['slug']}", "points": entry["points"],
            "credits": entry["credits"], "photos_used": entry["photos_used"],
            "photos_total": entry["photos_total"], "point_count": entry["point_count"], "method": entry["method"]}


def _record(site: Site, pilot: dict | None, asset: LandmarkAsset | None) -> dict:
    """One site's 3D entry. Every site is viewable: without a real model the viewer builds a
    generic one from the site type, and `model_kind` says which it is."""
    model, kind = None, "generated"
    if asset:
        kind = "imported"
        model = {"url": f"/api/v1/landmarks/{site.id}/model?v={asset.sha256[:16]}",
                 "width_metres": asset.width_metres, "bearing": asset.bearing,
                 "credit": asset.credit, "license": asset.license, "source_url": asset.source_url,
                 "accuracy": asset.accuracy}
    elif pilot:
        kind = "pilot"
        model = {"url": f"/assets/{pilot['asset']}.glb", "width_metres": pilot["width_metres"],
                 "bearing": pilot["bearing"], "credit": "Virasat Atlas local pilot",
                 "license": "Project illustrative geometry", "source_url": "",
                 "accuracy": "illustrative"}
    return {"id": str(site.id), "name": site.name, "lat": site.lat, "lng": site.lng,
            "type": site.site_type, "era": site.era, "state": site.state,
            "description": site.description, "model": model, "model_kind": kind,
            "features": pilot["features"] if pilot else [],
            "walk_url": f"/explore.html?site={site.id}" if pilot else None,
            # A living craft (weaving, painting) has no building to show, so no 3D unless a real model was added.
            "has_3d": site.site_type != "craft" or asset is not None,
            "reconstruction": reconstruction_for(site.name),
            "view_url": f"/model.html?site={site.id}"}


@router.get("")
async def manifest(response: Response, db: AsyncSession = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    sites = (await db.scalars(select(Site))).all()
    custom = {asset.site_id: asset for asset in (await db.scalars(select(LandmarkAsset))).all()}
    defaults = {item["name"]: item for item in PILOT}
    records = [_record(site, defaults.get(site.name), custom.get(site.id)) for site in sites]
    return {"items": records, "note": "Miniature scale and geometry are illustrative; positions use site coordinates."}


@router.get("/providers", dependencies=[Depends(require_archivist)])
async def providers():
    return {"sketchfab_token_configured": bool(settings.SKETCHFAB_API_TOKEN.get_secret_value()),
            "paid_generation": False, "local_glb_import": True}


@router.get("/search", dependencies=[Depends(require_archivist)])
async def search(q: str = Query(min_length=2, max_length=150)):
    return {"items": await sketchfab_search(q.strip())}


@router.get("/{site_id}")
async def one(site_id: uuid.UUID, response: Response, db: AsyncSession = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    site = await db.get(Site, site_id)
    if site is None:
        raise HTTPException(404, "Site not found.")
    row = (await db.execute(select(LandmarkAsset).where(LandmarkAsset.site_id == site_id))).scalar_one_or_none()
    pilot = next((item for item in PILOT if item["name"] == site.name), None)
    return _record(site, pilot, row)


@router.get("/{site_id}/real")
async def real_model(site_id: uuid.UUID, response: Response, db: AsyncSession = Depends(get_db)):
    """A real, embeddable scan of this monument on Sketchfab, or 404 when none credibly matches."""
    site = await db.get(Site, site_id)
    if site is None:
        raise HTTPException(404, "Site not found.")
    review = await db.get(RealModelReview, site_id)
    response.headers["Cache-Control"] = "no-store"
    if review and review.status == "rejected":
        raise HTTPException(404, "No matching real model.")
    if review:
        return {**review.match, "reviewed": True}
    result = await real_models.real_model_for(str(site_id), site.name)
    if result is None:
        raise HTTPException(404, "No matching real model.")
    return {**result, "reviewed": False}


class RealReviewIn(BaseModel):
    uid: str
    status: str

    @field_validator("uid")
    @classmethod
    def valid_uid(cls, value: str) -> str:
        if not re.fullmatch(r"[a-f0-9]{32}", value):
            raise ValueError("Invalid model id.")
        return value

    @field_validator("status")
    @classmethod
    def valid_status(cls, value: str) -> str:
        if value not in {"approved", "rejected"}:
            raise ValueError("Choose approved or rejected.")
        return value


@router.post("/{site_id}/real/review")
async def review_real_model(site_id: uuid.UUID, data: RealReviewIn, user: User = Depends(require_archivist),
                            db: AsyncSession = Depends(get_db)):
    """Approve the suggested real model for a site, or reject it so it is never shown again."""
    site = await db.get(Site, site_id)
    if site is None:
        raise HTTPException(404, "Site not found.")
    suggestion = await real_models.real_model_for(str(site_id), site.name)
    if suggestion is None or suggestion["uid"] != data.uid:
        raise HTTPException(409, "The suggested model changed. Look it up again before deciding.")
    row = await db.get(RealModelReview, site_id)
    if row is None:
        row = RealModelReview(site_id=site_id)
        db.add(row)
    row.actor_id, row.uid, row.status, row.match = user.id, data.uid, data.status, suggestion
    await db.commit()
    return {"site_id": str(site_id), "uid": data.uid, "status": data.status}


@router.get("/{site_id}/footprint")
async def footprint(site_id: uuid.UUID, response: Response, db: AsyncSession = Depends(get_db)):
    """The site's real outline from OpenStreetMap, or 404 so the viewer uses its generic model."""
    site = await db.get(Site, site_id)
    if site is None:
        raise HTTPException(404, "Site not found.")
    result = await footprints.footprint_for(str(site_id), site.name, site.lat, site.lng)
    if result is None:
        raise HTTPException(404, "No matching building outline.")
    response.headers["Cache-Control"] = "public, max-age=600"
    return result


@router.post("/{site_id}/model")
async def upload_model(site_id: uuid.UUID, file: UploadFile = File(),
                       credit: str = Form(min_length=1, max_length=300),
                       license: str = Form(min_length=1, max_length=300),
                       source_url: str = Form("", max_length=1000),
                       width_metres: float = Form(80, ge=5, le=200),
                       bearing: float = Form(0, ge=-180, le=180),
                       rights_confirmed: bool = Form(False),
                       user: User = Depends(require_archivist), db: AsyncSession = Depends(get_db)):
    if not rights_confirmed or not credit.strip() or not license.strip():
        raise HTTPException(422, "Record attribution and confirm permission to display and distribute this model.")
    if source_url and (urlparse(source_url).scheme != "https" or not urlparse(source_url).hostname or urlparse(source_url).username):
        raise HTTPException(422, "The source link must be a public HTTPS page.")
    if await db.get(Site, site_id) is None:
        raise HTTPException(404, "Site not found.")
    data = await read_upload(file, settings.MAX_MODEL_MB)
    validate_glb(data)
    asset = await db.get(LandmarkAsset, site_id)
    if asset is None:
        asset = LandmarkAsset(site_id=site_id)
        db.add(asset)
    asset.actor_id, asset.credit, asset.license = user.id, credit.strip(), license.strip()
    asset.source_url, asset.width_metres, asset.bearing = source_url, width_metres, bearing
    asset.data, asset.sha256, asset.accuracy = data, hashlib.sha256(data).hexdigest(), "illustrative"
    await db.commit()
    return {"site_id": str(site_id), "sha256": asset.sha256, "url": f"/landmarks.html?site={site_id}",
            "view_url": f"/model.html?site={site_id}"}


@router.get("/{site_id}/model")
async def model(site_id: uuid.UUID, v: str | None = Query(None, max_length=64), db: AsyncSession = Depends(get_db)):
    row = (await db.execute(select(LandmarkAsset.data, LandmarkAsset.sha256)
                            .where(LandmarkAsset.site_id == site_id))).one_or_none()
    if row is None:
        raise HTTPException(404, "Model not found.")
    # The manifest URL carries a content hash, so that exact URL can be cached for good.
    cache = "public, max-age=31536000, immutable" if v and row.sha256.startswith(v) else "no-cache"
    return Response(row.data, media_type="model/gltf-binary", headers={"Cache-Control": cache})
