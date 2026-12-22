"""Add one verified Google embed to the Heritage Explorer registry.

How to get the embed (by hand, on google.com/maps):
  Street View / 360: open Google Maps, drop into Street View at the monument, press Share, choose "Embed a map".
  Map: search the monument, press Share, choose "Embed a map" (a normal map embed).
Copy the whole <iframe ...> text, then run:

    python scripts/add_heritage_view.py "Adalaj Stepwell" --street-view '<iframe src="https://www.google.com/maps/embed?pb=..." ...></iframe>' --walk yes
    python scripts/add_heritage_view.py "Rani ki Vav" --label "Entrance" --street-view '<iframe ...>' --walk yes     (adds another viewpoint)
    python scripts/add_heritage_view.py "Adalaj Stepwell" --map '<iframe src="https://www.google.com/maps/embed?pb=..."></iframe>'

--walk yes   you tried it and Google's arrows move you to other panoramas
--walk no    you tried it and there are no arrows (a single photo sphere)
(left out)   not checked yet: the Street Walk tab stays off

The script only reads the src, checks it is an official Google embed of the right place (within 1 km of the monument),
and writes the entry. It never builds or edits a pb value. Use the site's exact name from the archive.
"""
import argparse
import datetime
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_heritage_views as check  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
API = "http://127.0.0.1:8002/api/v1/sites?limit=300"


def src_of(text: str) -> str:
    found = re.search(r'src\s*=\s*["\']([^"\']+)["\']', text)
    return html.unescape(found.group(1)) if found else text.strip()


def site_point(name: str) -> tuple[float, float]:
    import urllib.request
    items = json.load(urllib.request.urlopen(API, timeout=20))["items"]
    match = [s for s in items if s["name"] == name]
    if not match:
        raise SystemExit(f"No site called {name!r} in the archive. Use its exact name (is the local server running on port 8002?).")
    return match[0]["lat"], match[0]["lng"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--street-view", help="the <iframe> text (or just its src) from Share > Embed in Street View")
    ap.add_argument("--map", help="the <iframe> text (or just its src) from Share > Embed for the place")
    ap.add_argument("--walk", choices=["yes", "no"], help="did Google's arrows let you walk to other panoramas?")
    ap.add_argument("--label", help="name of this viewpoint (for example 'Entrance'); adds it next to the others instead of replacing")
    ap.add_argument("--by", default="added by hand from Google Maps Share > Embed", help="who verified it, for the record")
    args = ap.parse_args()
    if not args.street_view and not args.map:
        raise SystemExit("Give --street-view and/or --map.")

    lat, lng = site_point(args.name)
    path = ROOT / "frontend" / "assets" / "heritage_views.json"
    registry = json.loads(path.read_text(encoding="utf-8"))
    entry = registry.get(args.name, {"lat": lat, "lng": lng, "map_embed": None, "street_view_embed": None, "has_360": False,
                                      "has_walk": None, "attribution": "Street View imagery and map data © Google"})
    entry["lat"], entry["lng"] = lat, lng
    if args.street_view and args.label:
        points = entry.get("street_views") or ([{"label": "Viewpoint 1", "embed": entry["street_view_embed"], "has_walk": entry.get("has_walk")}]
                                               if entry.get("street_view_embed") else [])
        points = [p for p in points if p["label"] != args.label]     # re-adding a label replaces it
        points.append({"label": args.label, "embed": src_of(args.street_view), "has_walk": {"yes": True, "no": False}.get(args.walk)})
        points.sort(key=lambda p: p.get("provider") == "mapillary")        # Google views first, Mapillary photos after
        entry["street_views"], entry["has_360"] = points, True
        entry["street_view_embed"] = next((p["embed"] for p in points if p.get("embed")), None)
        entry["has_walk"] = True if any(p["has_walk"] is True for p in points) else (False if all(p["has_walk"] is False for p in points) else None)
    elif args.street_view:
        entry["street_view_embed"], entry["has_360"] = src_of(args.street_view), True
        entry["has_walk"] = {"yes": True, "no": False}.get(args.walk, entry.get("has_walk"))
        entry.pop("street_views", None)
    if args.map:
        entry["map_embed"] = src_of(args.map)
    entry["verified"], entry["verified_by"] = datetime.date.today().isoformat(), args.by
    issues = check.problems({args.name: entry})
    if issues:
        print("Not added:")
        for issue in issues:
            print("  -", issue)
        return 1
    registry[args.name] = entry
    path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Added {args.name}: 360={entry['has_360']} walk={entry['has_walk']} map_embed={'yes' if entry['map_embed'] else 'no'}")
    print("Open /heritage.html in the app and look at it by eye before you commit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
