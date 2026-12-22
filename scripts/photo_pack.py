"""Download a pack of freely licensed Wikimedia Commons photos of one monument for 3D reconstruction.

Usage:
    python scripts/photo_pack.py "Rani ki vav" --max 120
    python scripts/photo_pack.py "Adalaj Stepwell" --max 150 --out photo_packs

Writes photo_packs/<name>/photos/*.jpg and CREDITS.csv (title, author, licence, source page).
Only photos with a free licence (CC BY, CC BY-SA, CC0, public domain) are kept, and the credits
file must travel with the pack and with any model made from it (CC BY-SA models must be shared alike).
Photos are fetched politely (one at a time, with a pause) and Commons asks for a descriptive agent.
"""
import argparse
import csv
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
AGENT = "VirasatAtlas/1.0 (heritage archive prototype; photo packs for 3D reconstruction)"
FREE = re.compile(r"^(cc[ -]|public domain|pd[ -]|cc0)", re.I)
MIN_WIDTH = 1000
# Never useful for reconstruction, even for interiors.
SKIP_ALWAYS = re.compile(r"panorama|map|plan|drawing|sketch|painting|postcard|stamp|coin|logo|night|poster|illustration|model|replica|miniature|selfie|crowd|people|tourist", re.I)
SKIP = re.compile(r"panorama|map|plan|drawing|sketch|painting|postcard|stamp|coin|logo|night|interior|inside|inlay|detail|calligraphy|mosaic|pietra|ceiling|jali|jaali|carving|relief|cenotaph|close|miniature|model|replica|poster|crowd|people|tourist|selfie|painting|illustration|aerial photo of the whole city", re.I)


def get(url: str, retries: int = 4) -> bytes:
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as error:
            if error.code in (429, 503) and attempt < retries - 1:
                time.sleep(8 * (attempt + 1))
                continue
            raise
    raise RuntimeError("unreachable")


def members(category: str, limit: int, keep_interior: bool = False) -> list[dict]:
    """Photos in a Commons category (and one level of its subcategories), with licence data."""
    import json
    seen, out, queue = set(), [], [category]
    while queue and len(out) < limit * 3:
        cat = queue.pop(0)
        cont = {}
        while True:
            params = {"action": "query", "format": "json", "generator": "categorymembers", "gcmtitle": "Category:" + cat,
                      "gcmtype": "file", "gcmlimit": 50, "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata",
                      "iiurlwidth": 1600, **cont}
            data = json.loads(get(API + "?" + urllib.parse.urlencode(params)))
            for page in data.get("query", {}).get("pages", {}).values():
                if page["title"] in seen:
                    continue
                seen.add(page["title"])
                info = (page.get("imageinfo") or [{}])[0]
                meta = info.get("extmetadata") or {}
                licence = re.sub(r"<[^>]+>", "", (meta.get("LicenseShortName") or {}).get("value", "")).strip()
                if info.get("mime") != "image/jpeg" or (info.get("width") or 0) < MIN_WIDTH or not FREE.match(licence):
                    continue
                if SKIP.search(page["title"]) and not (keep_interior and not SKIP_ALWAYS.search(page["title"])):
                    continue
                out.append({"title": page["title"].removeprefix("File:"), "url": info.get("thumburl") or info["url"],
                            "author": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", ""))).strip(),
                            "license": licence, "page": "https://commons.wikimedia.org/wiki/" + page["title"].replace(" ", "_")})
            if "continue" in data:
                cont = data["continue"]
            else:
                break
            if len(out) >= limit * 3:
                break
        if len(queue) < 8:  # one level of sub-categories (interior, details, views)
            sub = json.loads(get(API + "?" + urllib.parse.urlencode({
                "action": "query", "format": "json", "list": "categorymembers", "cmtitle": "Category:" + cat,
                "cmtype": "subcat", "cmlimit": 20})))
            queue += [m["title"].removeprefix("Category:") for m in sub.get("query", {}).get("categorymembers", [])]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("category", help='Commons category name, e.g. "Rani ki vav"')
    ap.add_argument("--max", type=int, default=120)
    ap.add_argument("--out", default="photo_packs")
    ap.add_argument("--keep-interior", action="store_true", help="keep interior and detail shots (for stepwells, caves and halls)")
    ap.add_argument("--zip", action="store_true", help="also write a .zip for upload to a scanning service")
    args = ap.parse_args()

    chosen = members(args.category, args.max, args.keep_interior)
    if not chosen:
        print("No free-licensed photos found. Check the exact Commons category name.")
        return 1
    # Spread the choice across the whole category so views from many sides are included.
    step = max(1, len(chosen) / args.max)
    chosen = [chosen[int(i * step)] for i in range(min(args.max, len(chosen)))]

    slug = re.sub(r"[^a-z0-9]+", "-", args.category.lower()).strip("-")
    root = Path(args.out) / slug
    (root / "photos").mkdir(parents=True, exist_ok=True)
    rows = []
    for i, item in enumerate(chosen, 1):
        name = f"{i:03d}.jpg"
        target = root / "photos" / name
        if not target.exists():
            try:
                target.write_bytes(get(item["url"]))
            except Exception as error:  # skip a bad file, keep going
                print(f"  skipped {item['title']}: {type(error).__name__}")
                continue
            time.sleep(1.2)
        rows.append({"file": name, **{k: item[k] for k in ("title", "author", "license", "page")}})
        if i % 10 == 0:
            print(f"  {i}/{len(chosen)} downloaded")
    with open(root / "CREDITS.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["file", "title", "author", "license", "page"])
        writer.writeheader()
        writer.writerows(rows)
    if args.zip:
        with zipfile.ZipFile(root.with_suffix(".zip"), "w", zipfile.ZIP_STORED) as z:
            for f in sorted((root / "photos").glob("*.jpg")):
                z.write(f, f"photos/{f.name}")
            z.write(root / "CREDITS.csv", "CREDITS.csv")
    print(f"Done: {len(rows)} photos in {root}  (credits: {root / 'CREDITS.csv'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
