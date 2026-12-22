"""Real building outlines from OpenStreetMap (Overpass), matched to a site by name.

Called from the backend only. A successful lookup is cached for 10 minutes and a failure for one
minute, so a flaky public endpoint never slows the page: the viewer falls back to its generic
model whenever this returns None. Data: (c) OpenStreetMap contributors, ODbL.
"""
import difflib
import math
import re
import time
import unicodedata

import httpx

ENDPOINT = "https://overpass-api.de/api/interpreter"
USER_AGENT = "VirasatAtlas/1.0 (heritage archive; backend lookups cached 10 minutes)"
SEARCH_RADIUS_M = 150
MAX_AREA_M2 = 5000       # larger outlines are usually a whole complex or plinth, not one building
MIN_POINTS, MAX_POINTS = 4, 160
SUCCESS_TTL, FAILURE_TTL = 600, 60
# Words that say what a place is, not which place it is, so they cannot make a match alone.
GENERIC = {"masjid", "mosque", "temple", "mandir", "fort", "palace", "the", "of", "ni", "ka", "ki", "ke", "vav",
           "vaav", "stepwell", "tomb", "maqbara", "maqbarah", "jama", "jami", "complex", "dargah", "and"}
_cache: dict[str, tuple[float, dict | None]] = {}


def tokens(name: str) -> list[str]:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return [t for t in re.findall(r"[a-z0-9]+", ascii_name) if t not in GENERIC and len(t) > 1]


def name_score(site_name: str, osm_name: str) -> float:
    """Share of the site's distinctive words found (allowing spelling variants) in the OSM name."""
    wanted, found = tokens(site_name), tokens(osm_name)
    if not wanted or not found:
        return 0.0
    hits = sum(any(difflib.SequenceMatcher(None, w, f).ratio() >= 0.82 for f in found) for w in wanted)
    return hits / len(wanted)


def _points(element: dict) -> list[dict]:
    points = element.get("geometry") or []
    if not points and element.get("members"):
        points = max((m.get("geometry") or [] for m in element["members"] if m.get("role") != "inner"),
                     key=len, default=[])
    return points


def _area(xy: list[tuple[float, float]]) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(xy, xy[1:] + xy[:1]))) / 2


def _number(value) -> float | None:
    match = re.match(r"\s*(\d+(?:\.\d+)?)", str(value or ""))
    return float(match[1]) if match else None


def choose(site_name: str, lat: float, lng: float, elements: list[dict]) -> dict | None:
    """Pick the named outline that matches this site; None when nothing credible matches."""
    best = None
    for element in elements:
        tags = element.get("tags") or {}
        name = tags.get("name") or tags.get("name:en")
        points = _points(element)
        if not name or len(points) < MIN_POINTS + 1:
            continue
        score = name_score(site_name, name)
        if score < 0.5:
            continue
        kx = 111320 * math.cos(math.radians(lat))
        lat0 = (min(p["lat"] for p in points) + max(p["lat"] for p in points)) / 2
        lon0 = (min(p["lon"] for p in points) + max(p["lon"] for p in points)) / 2
        xy = [((p["lon"] - lon0) * kx, (p["lat"] - lat0) * 111320) for p in points]
        if xy[0] == xy[-1]:
            xy = xy[:-1]
        area = _area(xy)
        if not MIN_POINTS <= len(xy) <= MAX_POINTS or not 20 <= area <= MAX_AREA_M2:
            continue
        rank = (score, -abs(area - 800))
        if best is None or rank > best[0]:
            height = _number(tags.get("height")) or ((_number(tags.get("building:levels")) or 0) * 3.4 or None)
            best = (rank, {
                "name": name, "points": [[round(x, 2), round(z, 2)] for x, z in xy], "area_m2": round(area),
                "height_m": round(height, 1) if height else None,
                "osm_url": f"https://www.openstreetmap.org/{element.get('type', 'way')}/{element.get('id', '')}",
                "attribution": "Outline: © OpenStreetMap contributors (ODbL)"})
    return best[1] if best else None


async def fetch_elements(lat: float, lng: float) -> list[dict]:
    around = f"(around:{SEARCH_RADIUS_M},{lat},{lng})"
    query = (f"[out:json][timeout:25];(way{around}[building];relation{around}[building];"
             f"way{around}[historic];way{around}[amenity=place_of_worship];);out geom tags;")
    async with httpx.AsyncClient(timeout=30, headers={"User-Agent": USER_AGENT}) as client:
        response = await client.post(ENDPOINT, data={"data": query})
    response.raise_for_status()
    return response.json()["elements"]


async def footprint_for(key: str, site_name: str, lat: float, lng: float) -> dict | None:
    cached = _cache.get(key)
    if cached and cached[0] > time.monotonic():
        return cached[1]
    try:
        result = choose(site_name, lat, lng, await fetch_elements(lat, lng))
        _cache[key] = (time.monotonic() + SUCCESS_TTL, result)
        return result
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        _cache[key] = (time.monotonic() + FAILURE_TTL, None)
        return None
