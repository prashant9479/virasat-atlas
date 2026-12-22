"""Find Mapillary 360° photos taken at monuments and add them to the Heritage Explorer registry.

    python scripts/find_mapillary.py --state Gujarat                 (look only, prints what it would add)
    python scripts/find_mapillary.py --state Gujarat --apply         (writes frontend/assets/heritage_views.json)
    python scripts/find_mapillary.py --all --radius 200 --max 3 --apply

Needs a free Mapillary client token in .env as MAPILLARY_TOKEN (never printed or committed) and the local server on port 8002
(site coordinates come from the archive). For each monument it asks Mapillary's official API for 360° photos (is_pano) within
--radius metres, keeps up to --max of them that are at least --gap metres apart (nearest first), and records each by photo id,
the position it was taken, and its author. Mapillary photos are CC BY-SA 4.0. Existing Google embeds are kept; Mapillary
viewpoints already stored for a monument are replaced. Every entry still passes scripts/check_heritage_views.py.
"""
import argparse
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_heritage_views as check  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GRAPH = "https://graph.mapillary.com/images"
SITES = "http://127.0.0.1:8002/api/v1/sites?limit=300"


def token() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        found = re.match(r"^MAPILLARY_TOKEN=(\S+)", line)
        if found:
            return found.group(1)
    raise SystemExit("Add MAPILLARY_TOKEN=... to the .env file first.")


def pick(images: list[dict], centre: tuple[float, float], radius: float, limit: int, gap: float) -> list[dict]:
    """Nearest 360° photos within the radius, at least `gap` metres apart. Pure, so it can be tested."""
    near = []
    for image in images:
        coords = (image.get("geometry") or {}).get("coordinates")
        if not coords or not image.get("is_pano") or not re.match(r"^\d{8,20}$", str(image.get("id", ""))):
            continue
        lng, lat = coords
        distance = check.metres((lat, lng), centre)
        if distance <= radius:
            near.append((distance, lat, lng, image))
    near.sort(key=lambda item: item[0])
    chosen = []
    for distance, lat, lng, image in near:
        if all(check.metres((lat, lng), (c[1], c[2])) >= gap for c in chosen):
            chosen.append((distance, lat, lng, image))
        if len(chosen) >= limit:
            break
    return [{"distance": round(d), "lat": lat, "lng": lng, "id": str(img["id"]),
             "creator": ((img.get("creator") or {}).get("username") or "a Mapillary contributor"),
             "captured_at": img.get("captured_at")} for d, lat, lng, img in chosen]


def fetch(centre: tuple[float, float], radius: float, access: str) -> list[dict]:
    dlat = radius / 111_320 * 1.2
    dlng = radius / (111_320 * math.cos(math.radians(centre[0]))) * 1.2
    query = urllib.parse.urlencode({"fields": "id,geometry,is_pano,captured_at,creator", "is_pano": "true", "limit": 200,
                                    "bbox": f"{centre[1] - dlng},{centre[0] - dlat},{centre[1] + dlng},{centre[0] + dlat}"})
    request = urllib.request.Request(f"{GRAPH}?{query}", headers={"Authorization": f"OAuth {access}"})
    for attempt in range(3):
        try:
            return json.load(urllib.request.urlopen(request, timeout=40)).get("data", [])
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                raise SystemExit("Mapillary refused the token (check MAPILLARY_TOKEN).") from None
            time.sleep(4 * (attempt + 1))
        except Exception:
            time.sleep(4 * (attempt + 1))
    return []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--state")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--radius", type=float, default=250, help="metres from the monument (default 250)")
    ap.add_argument("--max", type=int, default=3, help="viewpoints per monument (default 3)")
    ap.add_argument("--gap", type=float, default=40, help="minimum metres between viewpoints (default 40)")
    ap.add_argument("--prune", action="store_true", help="also remove stored Mapillary viewpoints for monuments with nothing within --radius")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if not args.state and not args.all:
        raise SystemExit("Give --state NAME or --all.")

    access = token()
    sites = json.load(urllib.request.urlopen(SITES, timeout=30))["items"]
    if args.state:
        sites = [s for s in sites if s["state"] == args.state]
    path = ROOT / "frontend" / "assets" / "heritage_views.json"
    registry = json.loads(path.read_text(encoding="utf-8"))
    found = 0
    for site in sites:
        centre = (site["lat"], site["lng"])
        chosen = pick(fetch(centre, args.radius, access), centre, args.radius, args.max, args.gap)
        if not chosen:
            print(f"{site['name']:40} no 360° photo within {args.radius:.0f} m")
            if args.apply and args.prune and site["name"] in registry:
                entry = registry[site["name"]]
                left = [p for p in (entry.get("street_views") or []) if p.get("provider") != "mapillary"]
                if len(left) != len(entry.get("street_views") or []):
                    print("   removed its stored Mapillary viewpoints (too far from the monument)")
                    if left or entry.get("street_view_embed"):
                        entry["street_views"] = left
                    elif entry.get("map_embed"):
                        entry.update({"street_views": [], "has_360": False})
                    else:
                        del registry[site["name"]]
            time.sleep(0.3)
            continue
        found += 1
        print(f"{site['name']:40} {len(chosen)} viewpoint(s), nearest {chosen[0]['distance']} m")
        if not args.apply:
            continue
        entry = registry.get(site["name"]) or {"lat": site["lat"], "lng": site["lng"], "map_embed": None, "street_view_embed": None,
                                                 "has_360": False, "has_walk": None, "attribution": "Street-level photos via Mapillary, CC BY-SA 4.0"}
        keep = [p for p in (entry.get("street_views") or ([{"label": "Viewpoint 1", "embed": entry["street_view_embed"], "has_walk": entry.get("has_walk")}]
                                                          if entry.get("street_view_embed") else [])) if p.get("provider") != "mapillary"]
        for number, item in enumerate(chosen, 1):
            keep.append({"label": "At the site" if item["distance"] <= 60 else f"Nearby {number}", "provider": "mapillary",
                         "image_key": item["id"], "lat": item["lat"], "lng": item["lng"], "has_walk": None,
                         "attribution": f"360° photo by {item['creator']} via Mapillary, CC BY-SA 4.0. Taken about {item['distance']} m from the monument."})
        entry.update({"lat": site["lat"], "lng": site["lng"], "street_views": keep, "has_360": True,
                      "verified": time.strftime("%Y-%m-%d"), "verified_by": "Found with Mapillary's API; positions checked against the site record"})
        if not entry.get("street_view_embed") and keep[0].get("embed"):
            entry["street_view_embed"] = keep[0]["embed"]
        issues = check.problems({site["name"]: entry})
        if issues:
            print("   not added:", "; ".join(issues)[:200])
            continue
        registry[site["name"]] = entry
        time.sleep(0.3)
    if args.apply:
        path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n{found} of {len(sites)} monuments have a 360° photo within {args.radius:.0f} m" + ("; registry updated." if args.apply else " (nothing written; add --apply)."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
