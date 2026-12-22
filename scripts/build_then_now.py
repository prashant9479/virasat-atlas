"""Resolve the curated then-and-now pairs against Wikimedia Commons and write frontend/assets/then_now.json.

    python scripts/build_then_now.py

Each pair in scripts/data/then_now.json names a site, an old photograph and a modern photograph (by start of the
Commons file title). For both, this fetches a web-sized image URL, the credit, the date and the licence. A pair is kept only if
the old photo is public domain or CC0 and the modern one has a free licence; anything else is reported and skipped.
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "VirasatAtlas/1.0 (heritage archive prototype; then-and-now pairs)"}
OLD_OK = re.compile(r"^(public domain|pd[ -]|cc0)", re.I)
NEW_OK = re.compile(r"^(cc[ -]|public domain|pd[ -]|cc0)", re.I)


def get(params: dict) -> dict:
    for attempt in range(4):
        try:
            req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers=HEADERS)
            return json.load(urllib.request.urlopen(req, timeout=40))
        except Exception:
            time.sleep(6 * (attempt + 1))
    return {}


def clean(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", value or "")).strip()


def find(title_start: str, allowed: re.Pattern) -> dict | None:
    wanted = re.sub(r"\W+", "", title_start.lower())
    data = get({"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                "gsrsearch": title_start, "gsrlimit": 15, "prop": "imageinfo",
                "iiprop": "url|mime|size|extmetadata", "iiurlwidth": 1100})
    for page in sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        title = page["title"].removeprefix("File:")
        if not re.sub(r"\W+", "", title.lower()).startswith(wanted[:40]):
            continue
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        licence = clean((meta.get("LicenseShortName") or {}).get("value"))
        if info.get("mime") != "image/jpeg" or not allowed.match(licence) or not info.get("thumburl"):
            continue
        date = clean((meta.get("DateTimeOriginal") or meta.get("DateTime") or {}).get("value"))
        date = re.sub(r"date QS:.*$", "", date).strip()
        year_in_title = re.search(r"\b(1[89]\d\d)\b", title)
        if year_in_title and not re.search(r"\b1[89]\d\d\b", date):
            date = year_in_title.group(1)   # the metadata date is the upload date; the file title names the photo's year
        return {"image_url": info["thumburl"], "width": info.get("thumbwidth"), "height": info.get("thumbheight"),
                "page_url": "https://commons.wikimedia.org/wiki/" + page["title"].replace(" ", "_"),
                "title": re.sub(r"\.jpe?g$", "", title, flags=re.I),
                "credit": clean((meta.get("Artist") or {}).get("value")) or "Unknown author",
                "date": date, "license": licence}
    return None


def main() -> int:
    pairs = json.loads((ROOT / "scripts" / "data" / "then_now.json").read_text(encoding="utf-8"))
    out, skipped = {}, []
    for pair in pairs:
        old, new = find(pair["old"], OLD_OK), find(pair["new"], NEW_OK)
        if old and new:
            out[pair["site"]] = {"old": old, "new": new}
            print(f"ok   {pair['site']}: {old['title'][:45]} ({old['date'][:20]}) | {new['title'][:35]}")
        else:
            skipped.append(pair["site"])
            print(f"SKIP {pair['site']}: old={'found' if old else 'missing'} new={'found' if new else 'missing'}")
        time.sleep(1.5)
    target = ROOT / "frontend" / "assets" / "then_now.json"
    target.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(out)} pairs to {target}" + (f"; skipped {skipped}" if skipped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
