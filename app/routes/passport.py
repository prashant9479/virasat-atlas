"""Monument passport: everything about one monument on a single printable page.

GET /api/v1/passport/{site} (an id or a readable name such as rani-ki-vav) gathers the photo and its credit, the sourced
description, the dates timeline, the approved facts with the page each one comes from, the monument's names in Hindi
and Gujarati, and QR codes. The QR codes point at the public site (PUBLIC_SITE_URL) and use readable names, so a printed
passport opens the same monument on any phone. The page frontend/passport.html lays it out on one A4 sheet; the browser's
"Save as PDF" turns it into a PDF with correct Hindi and Gujarati lettering.
"""
import json
import uuid
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models.archive import ArchiveClaim
from app.models.site import Site
from app.routes.landmarks import reconstruction_for
from app.routes.sites import site_slug
from app.services import claims, dates, search_rank, site_images, site_service

router = APIRouter(prefix="/passport", tags=["passport"])
VIEWS = Path(__file__).resolve().parents[2] / "frontend" / "assets" / "heritage_views.json"


def qr_svg(url: str) -> str:
    """A small QR code as inline SVG markup (dark modules only, so it prints cleanly). Empty if the QR library is missing."""
    try:
        import segno
    except ImportError:          # the passport still works, just without codes
        return ""
    return segno.make(url, error="m").svg_inline(scale=3, border=2, dark="#1B2230")


def names_in_scripts(name: str) -> dict:
    """The monument's name in Devanagari and Gujarati, when we have it (see search_rank.ALIASES)."""
    out = {}
    for alias in search_rank.ALIASES.get(name, []):
        if "hi" not in out and any("ऀ" <= ch <= "ॿ" for ch in alias):
            out["hi"] = alias
        if "gu" not in out and any("઀" <= ch <= "૿" for ch in alias):
            out["gu"] = alias
    return out


@router.get("/{ref}")
async def passport(ref: str, db: AsyncSession = Depends(get_db)) -> dict:
    try:
        site_id = uuid.UUID(ref)
    except ValueError:
        sites = (await db.execute(select(Site))).scalars().all()
        match = next((s for s in sites if site_slug(s.name) == site_slug(ref)), None)
        if match is None:
            raise HTTPException(404, "No monument with that name.")
        site_id = match.id
    site = await site_service.get_site_detail(db, site_id)
    slug = site_slug(site.name)
    base = settings.PUBLIC_SITE_URL.rstrip("/")
    state_slug = "-".join((site.state or "").lower().split())

    photo = None
    try:
        photo = await site_images.get_site_image(site.name)
    except Exception:          # no photo is fine: the passport still prints
        photo = None

    rows = await db.execute(claims.public_claims().where(ArchiveClaim.site_id == site_id).order_by(ArchiveClaim.id).limit(12))
    facts = []
    for row in rows:
        c = claims.public_output(row)
        facts.append({"statement": c.statement, "classification": c.classification, "unit_kind": c.unit_kind,
                      "unit_number": c.unit_number, "source": c.source, "url": f"/claim.html?id={c.id}"})

    items = [{"text": site.description, "key": "description", "source": "description"}]
    items += [{"text": f["statement"], "key": f["url"], "source": "claim"} for f in facts]
    timeline = dates.merge_same_dates(dates.timeline(items))

    try:
        views = json.loads(VIEWS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        views = {}
    links = [{"key": "map", "label": "On the map", "url": f"{base}/index.html#state={state_slug}&site={slug}"}]
    if (views.get(site.name) or {}).get("has_360"):
        links.append({"key": "360", "label": "360° view", "url": f"{base}/heritage.html?site={slug}#360"})
    reconstruction = reconstruction_for(site.name)
    if reconstruction:
        links.append({"key": "3d", "label": f"3D from {reconstruction['photos_used']} photos", "url": f"{base}{reconstruction['view_url']}"})
    links.append({"key": "earth", "label": "Google Earth", "url": f"https://earth.google.com/web/@{site.lat},{site.lng},30a,450d,35y,0h,65t,0r"})
    for link in links:
        link["qr"] = qr_svg(link["url"])

    return {
        "name": site.name, "names": names_in_scripts(site.name), "slug": slug,
        "site_type": site.site_type, "era": site.era, "century": site.century, "district": site.district, "state": site.state,
        "unesco": site.unesco, "lat": site.lat, "lng": site.lng,
        "description": search_rank.clean_text(site.description),
        "description_source": site.description_source or ("Wikidata (CC0), not yet reviewed by a researcher"
                                                          if "Imported from Wikidata" in (site.description or "") else None),
        "photo": photo, "facts": facts, "timeline": timeline, "links": links,
        "made_on": date.today().isoformat(), "site_url": base,
    }
