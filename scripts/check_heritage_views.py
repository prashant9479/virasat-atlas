"""Check the Google Maps / Street View embed registry before it is used.

    python scripts/check_heritage_views.py

Every embed must be an official share-generated Google Maps embed URL (https://www.google.com/maps/embed?pb=...),
and the coordinates inside it must lie close to the monument's own coordinates. This catches one monument's
panorama pasted under another monument. The pb value is never edited; it is only read.
Exit code 1 if anything fails, so it can run in tests and CI.
"""
import json
import math
import re
import sys
from pathlib import Path

REGISTRY = Path(__file__).resolve().parent.parent / "frontend" / "assets" / "heritage_views.json"
PREFIX = "https://www.google.com/maps/embed?pb="
MAX_METRES = 1000
ALLOWED_KEYS = {"lat", "lng", "map_embed", "street_view_embed", "street_views", "has_360", "has_walk", "verified", "verified_by", "attribution"}
VIEWPOINT_KEYS = {"label", "embed", "has_walk", "provider", "image_key", "lat", "lng", "attribution"}
MAPILLARY_KEY = re.compile(r"^\d{8,20}$")


def embed_point(url: str) -> tuple[float, float] | None:
    """Latitude and longitude written in an embed's pb value, or None if it has none."""
    street = re.search(r"!2m2!1d(-?\d+(?:\.\d+)?)!2d(-?\d+(?:\.\d+)?)", url)       # Street View: !1d<lat>!2d<lng>
    if street:
        return float(street.group(1)), float(street.group(2))
    place = re.search(r"!2d(-?\d+(?:\.\d+)?)!3d(-?\d+(?:\.\d+)?)", url)           # map: !2d<lng>!3d<lat>
    if place:
        return float(place.group(2)), float(place.group(1))
    return None


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 111_320, (a[1] - b[1]) * 111_320 * math.cos(lat))


def problems(registry: dict) -> list[str]:
    found = []
    for name, entry in registry.items():
        extra = set(entry) - ALLOWED_KEYS
        if extra:
            found.append(f"{name}: unknown fields {sorted(extra)}")
        if not isinstance(entry.get("lat"), (int, float)) or not isinstance(entry.get("lng"), (int, float)):
            found.append(f"{name}: needs the monument's lat and lng")
            continue
        for field in ("map_embed", "street_view_embed"):
            url = entry.get(field)
            if url is None:
                continue
            if not isinstance(url, str) or not url.startswith(PREFIX) or any(c in url for c in ' "<>\''):
                found.append(f"{name}: {field} is not an official Google Maps embed URL")
                continue
            point = embed_point(url)
            if point is None:
                found.append(f"{name}: {field} has no readable coordinates")
            elif metres(point, (entry["lat"], entry["lng"])) > MAX_METRES:
                found.append(f"{name}: {field} is {metres(point, (entry['lat'], entry['lng'])):.0f} m from the monument")
        for number, point in enumerate(entry.get("street_views") or [], 1):
            label = f"{name} viewpoint {number}"
            if set(point) - VIEWPOINT_KEYS or not point.get("label"):
                found.append(f"{label}: unknown or missing fields")
                continue
            if point.get("provider") == "mapillary":
                # A Mapillary photo: its numeric id plus the position it was taken at, which must be near the monument.
                if not isinstance(point.get("image_key"), str) or not MAPILLARY_KEY.match(point["image_key"]) or point.get("embed"):
                    found.append(f"{label}: a Mapillary viewpoint needs a numeric image_key and no embed")
                elif not isinstance(point.get("lat"), (int, float)) or not isinstance(point.get("lng"), (int, float)):
                    found.append(f"{label}: a Mapillary viewpoint needs the photo's lat and lng")
                elif metres((point["lat"], point["lng"]), (entry["lat"], entry["lng"])) > MAX_METRES:
                    found.append(f"{label}: the photo is {metres((point['lat'], point['lng']), (entry['lat'], entry['lng'])):.0f} m from the monument")
                if point.get("has_walk") not in (True, False, None):
                    found.append(f"{label}: has_walk must be true, false or null")
                continue
            if not isinstance(point.get("embed"), str):
                found.append(f"{label}: needs an embed")
                continue
            url = point["embed"]
            if not url.startswith(PREFIX) or any(c in url for c in ' "<>\''):
                found.append(f"{label}: embed is not an official Google Maps embed URL")
                continue
            there = embed_point(url)
            if there is None:
                found.append(f"{label}: embed has no readable coordinates")
            elif metres(there, (entry["lat"], entry["lng"])) > MAX_METRES:
                found.append(f"{label}: embed is {metres(there, (entry['lat'], entry['lng'])):.0f} m from the monument")
            if point.get("has_walk") not in (True, False, None):
                found.append(f"{label}: has_walk must be true, false or null")
        has_street = bool(entry.get("street_view_embed")) or bool(entry.get("street_views"))
        if entry.get("has_360") and not has_street:
            found.append(f"{name}: has_360 is true but there is no Street View embed")
        if entry.get("has_walk") and not has_street:
            found.append(f"{name}: has_walk is true but there is no Street View embed")
        if entry.get("has_walk") not in (True, False, None):
            found.append(f"{name}: has_walk must be true, false or null (not checked yet)")
    return found


def main() -> int:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    issues = problems(registry)
    for issue in issues:
        print("FAIL", issue)
    print(f"{len(registry)} monuments checked, {len(issues)} problems")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
