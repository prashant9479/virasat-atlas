"""Write docs/HERITAGE_VIEWS.md: which monuments have which view, plus a starting link for each one that has none.

    python scripts/heritage_coverage.py        (needs the local server on port 8002)

The links use Google's documented Maps URL format (https://www.google.com/maps/search/?api=1&query=lat,lng), which needs
no key. They only open Google Maps in your browser so you can look for Street View by hand; nothing is fetched or scraped.
"""
import json
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "http://127.0.0.1:8002/api/v1/sites?limit=300"
OUT = ROOT / "docs" / "HERITAGE_VIEWS.md"

INTRO = """# Heritage Explorer coverage

The Heritage Explorer (`/heritage.html?site=<id>`) offers **Map**, **360° View** and **Street Walk** for a monument from official
Google share-generated embeds. Google gives no free way to list or find these automatically, and scraping is not allowed, so
each embed is added by hand and checked by script. Monuments without one still show a map (OpenStreetMap), and the
explorer button on the monument panel only appears where a verified 360° view exists.

Besides Google embeds, a viewpoint can be a street-level photo from **Mapillary** (volunteer-made, CC BY-SA, with an official
embed viewer). Those are recorded by photo id and the position the photo was taken, and must be within 1 km of the monument.
Jama Masjid, Ahmedabad is the first example.

Status words: **360 + walk** (arrows confirmed by hand), **360** (panorama verified, walking not checked or not available),
**map only** (nothing verified yet).

## Adding one (about two minutes each)

1. Open the monument's "Find on Google Maps" link below. If Street View is available at the monument, enter it (people icon or
   the blue lines), move to a good viewpoint, and click a few arrows to see whether you can walk.
2. Press **Share**, choose **Embed a map**, and copy the `<iframe ...>` text.
3. Many at once: paste each block into `heritage_inbox.txt` (format in `scripts/import_heritage_batch.py`) and run
   `python scripts/import_heritage_batch.py heritage_inbox.txt`. One at a time: run `python scripts/add_heritage_view.py "<exact site name>" --street-view '<paste>' --walk yes` (use `--walk no` if there were no arrows, and leave it out if you did not try).
   Several viewpoints (entrance, steps, inside) can sit side by side: add `--label "Entrance"` to each run, and visitors get buttons to switch.
4. For a Google map embed instead of the default OpenStreetMap, use `--map '<paste>'` from the normal map's Share > Embed.
5. Run `python scripts/check_heritage_views.py`, open `/heritage.html?site=<id>` and look at it. Commit `frontend/assets/heritage_views.json`.

The checker refuses anything that is not an official `https://www.google.com/maps/embed?pb=...` URL or whose coordinates are
more than 1 km from the monument, so one monument's panorama cannot sit under another. Never edit the `pb` value by hand.

Limits to know: the embed is cross-origin, so the app cannot tell whether Google's arrows exist or whether the frame loaded
correctly (it can only notice a very slow load). Panoramas can be retired or replaced; recheck occasionally. Embeds include
Google's own "View larger map" links and attribution, which the app does not remove, so those links leave the app.

"""


def main() -> int:
    sites = json.load(urllib.request.urlopen(API, timeout=30))["items"]
    registry = json.loads((ROOT / "frontend" / "assets" / "heritage_views.json").read_text(encoding="utf-8"))
    rows = defaultdict(list)
    counts = {"360 + walk": 0, "360": 0, "map only": 0}
    for site in sorted(sites, key=lambda s: (s["state"] or "", s["name"])):
        entry = registry.get(site["name"])
        if entry and entry.get("has_360"):
            status = "360 + walk" if entry.get("has_walk") else "360"
        else:
            status = "map only"
        counts[status] += 1
        link = f"https://www.google.com/maps/search/?api=1&query={site['lat']},{site['lng']}"
        street = f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={site['lat']},{site['lng']}"
        verified = entry.get("verified", "") if entry else ""
        rows[site["state"] or "Unknown"].append(
            f"| {site['name']} | {site['site_type']} | {status} | {verified} | [Open Street View]({street}) · [Map]({link}) |")
    body = [INTRO, f"## Summary\n\n{len(sites)} monuments: {counts['360 + walk']} with 360 + walk, {counts['360']} with 360 only, {counts['map only']} map only.\n"]
    for state in sorted(rows, key=lambda s: (s != "Gujarat", s)):     # Gujarat first
        body.append(f"## {state}\n\n| Monument | Type | View | Verified | Links |\n|---|---|---|---|---|")
        body.extend(rows[state])
        body.append("")
    OUT.write_text("\n".join(body), encoding="utf-8")
    print(f"Wrote {OUT}: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
