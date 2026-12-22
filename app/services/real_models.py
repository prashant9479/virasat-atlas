"""Find a real, publicly embeddable 3D scan of a monument on Sketchfab, matched by name.

Nothing is downloaded: the page embeds Sketchfab's own viewer, which shows the author's credit.
Backend only, cached 10 minutes (one minute on failure). Returns None when nothing credible matches
so the viewer falls back to its own models. Search needs no key; a token only raises limits.
"""
import re
import time

import httpx

from app.core.config import settings
from app.services.footprints import name_score, tokens

ENDPOINT = "https://api.sketchfab.com/v3/search"
USER_AGENT = "VirasatAtlas/1.0 (heritage archive; backend lookups cached 10 minutes)"
SUCCESS_TTL, FAILURE_TTL = 600, 60
MIN_FACES = 3000
# Titles that are about a part of, or a stylised stand-in for, the building rather than the building.
EXCLUDE = re.compile(r"statue|sculpture|detail|carving|idol|lowpoly|low[\s-]?poly|cartoon|minecraft|voxel|game|"
                     r"pillar only|relief|fragment|miniature kit|papercraft|lego|icon|logo|mihrab|mehrab|niche|"
                     r"canopy|ceiling|capital|doorway", re.I)
# Tags that mean a stylised, fictional or sculptural model, not a scan or faithful model of the building.
BAD_TAGS = {"starwars", "star-wars", "voxel", "voxelart", "magicavoxel", "minecraft", "game", "game-asset", "lowpoly",
            "low-poly", "cartoon", "scifi", "fantasy", "anime", "sculpture", "statue", "statues", "god", "figurine"}
# Words that put a model in another country or civilisation. A name can match by accident
# ("Mecca Masjid" in Hyderabad vs the Kaaba), so these veto a match outright.
FOREIGN = re.compile(r"kaaba|hajj|saudi|greek|greece|egypt|roman\b|rome\b|ottoman|istanbul|chinese|china\b|japan|"
                     r"angkor|cambodia|thailand|persian|iranian|mesopotamia|maya\b|aztec", re.I)
GOOD_CATEGORIES = {"architecture", "cultural-heritage-history"}
_cache: dict[str, tuple[float, dict | None]] = {}


def choose(site_name: str, rows: list[dict]) -> dict | None:
    best = None
    for row in rows:
        title, uid = str(row.get("name", "")), str(row.get("uid", ""))
        if not re.fullmatch(r"[a-f0-9]{32}", uid) or EXCLUDE.search(title) or row.get("isAgeRestricted"):
            continue
        if (row.get("faceCount") or 0) < MIN_FACES or not tokens(site_name):
            continue
        tag_names = {str(t.get("slug") or t.get("name") or "").lower() for t in row.get("tags") or []}
        categories = {str(c.get("slug") or c.get("name") or "").lower() for c in row.get("categories") or []}
        if tag_names & BAD_TAGS or (categories and not categories & GOOD_CATEGORIES):
            continue
        if FOREIGN.search(" ".join([title, " ".join(tag_names), str(row.get("description") or "")[:600]])):
            continue
        if name_score(site_name, title) < 1.0:     # every distinctive word of the site's name must appear
            continue
        rank = (row.get("likeCount") or 0, row.get("viewCount") or 0)
        if best is None or rank > best[0]:
            user = row.get("user") or {}
            best = (rank, {
                "uid": uid, "title": title[:200], "author": str(user.get("displayName", "Unknown"))[:120],
                "author_url": str(user.get("profileUrl", ""))[:300] if str(user.get("profileUrl", "")).startswith("https://sketchfab.com/") else "",
                "license": str((row.get("license") or {}).get("label", "See the model page"))[:120],
                "url": f"https://sketchfab.com/3d-models/{uid}",
                "embed_url": f"https://sketchfab.com/models/{uid}/embed?ui_theme=dark&dnt=1",
                "likes": row.get("likeCount") or 0, "views": row.get("viewCount") or 0,
                "faces": row.get("faceCount") or 0})
    return best[1] if best else None


async def fetch_rows(query: str) -> list[dict]:
    headers = {"User-Agent": USER_AGENT}
    if token := settings.SKETCHFAB_API_TOKEN.get_secret_value():
        headers["Authorization"] = f"Token {token}"
    async with httpx.AsyncClient(timeout=15, headers=headers, follow_redirects=False) as client:
        response = await client.get(ENDPOINT, params={"type": "models", "q": query, "count": 24,
                                                      "sort_by": "-likeCount"})
    response.raise_for_status()
    if len(response.content) > 3_000_000:
        raise ValueError("oversized response")
    return response.json()["results"]


async def real_model_for(key: str, site_name: str) -> dict | None:
    cached = _cache.get(key)
    if cached and cached[0] > time.monotonic():
        return cached[1]
    try:
        result = choose(site_name, await fetch_rows(site_name))
        _cache[key] = (time.monotonic() + SUCCESS_TTL, result)
        return result
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        _cache[key] = (time.monotonic() + FAILURE_TTL, None)
        return None
