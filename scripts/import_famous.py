"""Add well-known Indian monuments by name, with coordinates and state taken from Wikidata's ordinary API.

This is separate from scripts/import_wikidata.py, which uses the rate-limited SPARQL query service. Here a
fixed list of names and building types lives in the script, and everything factual (position, state, a
one-line description, a founding year when recorded) comes from Wikidata, which is CC0.

    python scripts/import_famous.py                # dry run: what would be added
    python scripts/import_famous.py --apply        # add them to the configured database
    python scripts/import_famous.py --export       # also append them to scripts/data/wikidata_sites.json

A monument is skipped if no Wikidata item matches, if it is not in India, if it has no coordinates, or if a
site already exists within 60 m. Requests are paced and a stale or refused answer simply skips that name.
"""
import argparse
import asyncio
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

API = "https://www.wikidata.org/w/api.php"
USER_AGENT = "VirasatAtlas/1.0 (heritage archive; paced requests)"
DATA = Path(__file__).resolve().parent / "data" / "wikidata_sites.json"
INDIA = "Q668"
STATES = {"Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh", "Chhattisgarh",
          "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir",
          "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
          "Mizoram", "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
          "Uttar Pradesh", "Uttarakhand", "West Bengal", "National Capital Territory of Delhi"}
# (search name, app site type). Types are the app's own; the facts come from Wikidata.
FAMOUS = [
    ("Taj Mahal", "mausoleum"), ("Humayun's Tomb", "mausoleum"), ("Safdarjung's Tomb", "mausoleum"), ("Gol Gumbaz", "mausoleum"),
    ("Itmad-ud-Daulah's Tomb", "mausoleum"), ("Bibi Ka Maqbara", "mausoleum"), ("Akbar's Tomb", "mausoleum"),
    ("Red Fort", "fort"), ("Agra Fort", "fort"), ("Amer Fort", "fort"), ("Mehrangarh", "fort"), ("Jaisalmer Fort", "fort"),
    ("Chittorgarh Fort", "fort"), ("Kumbhalgarh", "fort"), ("Golconda Fort", "fort"), ("Gwalior Fort", "fort"),
    ("Kangra Fort", "fort"), ("Daulatabad Fort", "fort"), ("Raigad Fort", "fort"), ("Purana Qila", "fort"),
    ("Hawa Mahal", "palace"), ("City Palace, Jaipur", "palace"), ("Mysore Palace", "palace"), ("Umaid Bhawan Palace", "palace"),
    ("Lake Palace", "palace"), ("Jag Mandir", "palace"), ("Padmanabhapuram Palace", "palace"),
    ("Konark Sun Temple", "temple"), ("Kandariya Mahadeva Temple", "temple"), ("Meenakshi Temple", "temple"),
    ("Brihadisvara Temple, Thanjavur", "temple"), ("Virupaksha Temple", "temple"), ("Golden Temple", "temple"),
    ("Lotus Temple", "temple"), ("Akshardham (Delhi)", "temple"), ("Jagannath Temple, Puri", "temple"),
    ("Kailasa temple, Ellora", "temple"), ("Ramanathaswamy Temple", "temple"), ("Kashi Vishwanath Temple", "temple"),
    ("Lingaraja Temple", "temple"), ("Shore Temple", "temple"), ("Dilwara Temples", "temple"), ("Vaishno Devi", "temple"),
    ("Qutb Minar", "memorial"), ("India Gate", "memorial"), ("Gateway of India", "memorial"), ("Victoria Memorial, Kolkata", "memorial"),
    ("Sanchi", "memorial"), ("Jantar Mantar, Jaipur", "memorial"), ("Jallianwala Bagh", "memorial"), ("Raj Ghat", "memorial"),
    ("Buland Darwaza", "mosque"), ("Jama Masjid, Delhi", "mosque"), ("Fatehpur Sikri", "mosque"), ("Haji Ali Dargah", "mosque"),
]


def call(**params) -> dict:
    query = urllib.parse.urlencode({"format": "json", **params})
    request = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            data = json.load(urllib.request.urlopen(request, timeout=40))
            time.sleep(0.4)
            return data
        except Exception:
            time.sleep(3 * (attempt + 1))
    return {}


def entity(qid: str) -> dict:
    return (call(action="wbgetentities", ids=qid, props="labels|descriptions|claims", languages="en").get("entities") or {}).get(qid, {})


def claim_ids(item: dict, prop: str) -> list[str]:
    out = []
    for claim in item.get("claims", {}).get(prop, []):
        value = (claim.get("mainsnak", {}).get("datavalue") or {}).get("value")
        if isinstance(value, dict) and "id" in value:
            out.append(value["id"])
    return out


def state_of(item: dict) -> str | None:
    """Follow 'located in' (P131) upwards until a state or union territory is reached."""
    current, seen = item, set()
    for _ in range(6):
        for parent in claim_ids(current, "P131"):
            if parent in seen:
                continue
            seen.add(parent)
            node = entity(parent)
            label = node.get("labels", {}).get("en", {}).get("value", "")
            if label in STATES:
                return "Delhi" if label == "National Capital Territory of Delhi" else label
            current = node
            break
        else:
            return None
    return None


INDIAN = re.compile(r"india|indian|" + "|".join(re.escape(state) for state in sorted(STATES, key=len, reverse=True)), re.I)


def candidates(name: str) -> list[dict]:
    """Wikidata items matching the name, those whose one-line description mentions India first."""
    found: dict[str, dict] = {}
    for query in dict.fromkeys([name, name.replace(",", ""), f"{name} India"]):
        for hit in call(action="wbsearchentities", search=query, language="en", type="item", limit=10).get("search") or []:
            found.setdefault(hit["id"], hit)
        if any(INDIAN.search(h.get("description", "")) for h in found.values()):
            break
    return sorted(found.values(), key=lambda h: 0 if INDIAN.search(h.get("description", "")) else 1)[:5]


def lookup(name: str) -> dict | None:
    for hit in candidates(name):
        item = entity(hit["id"])
        coords = [c.get("mainsnak", {}).get("datavalue", {}).get("value") for c in item.get("claims", {}).get("P625", [])]
        if not coords or not coords[0] or INDIA not in claim_ids(item, "P17"):
            continue
        state = state_of(item)
        if not state:
            continue
        year = None
        for claim in item.get("claims", {}).get("P571", []):
            match = re.match(r"[+-](\d{4})", (claim.get("mainsnak", {}).get("datavalue") or {}).get("value", {}).get("time", ""))
            year = int(match[1]) if match else year
        return {"qid": hit["id"], "label": item.get("labels", {}).get("en", {}).get("value", name), "lat": round(coords[0]["latitude"], 6),
                "lng": round(coords[0]["longitude"], 6), "state": state, "year": year,
                "description": item.get("descriptions", {}).get("en", {}).get("value", "")}
    return None


def metres(a_lat, a_lng, b_lat, b_lng) -> float:
    return math.hypot((b_lng - a_lng) * 111320 * math.cos(math.radians(a_lat)), (b_lat - a_lat) * 111320)


def century(year: int | None) -> int | None:
    return None if not year else (year - 1) // 100 + 1


async def apply(rows: list[dict]) -> tuple[int, int]:
    from sqlalchemy import select

    from app.db.init_db import init_db
    from app.db.session import AsyncSessionLocal, engine
    from app.models.site import Site

    await init_db()
    added = skipped = 0
    async with AsyncSessionLocal() as db:
        existing = [(s.lat, s.lng) for s in (await db.scalars(select(Site))).all()]
        for row in rows:
            if any(metres(lat, lng, row["lat"], row["lng"]) < 60 for lat, lng in existing):
                skipped += 1
                continue
            db.add(Site(**{k: row[k] for k in ("name", "site_type", "state", "lat", "lng", "century", "description", "themes", "unesco")}))
            existing.append((row["lat"], row["lng"]))
            added += 1
        await db.commit()
    await engine.dispose()
    return added, skipped


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="write to the configured database")
    parser.add_argument("--export", action="store_true", help="append the results to scripts/data/wikidata_sites.json")
    parser.add_argument("--only", help="names separated by | to look up (default: all)")
    args = parser.parse_args()
    wanted = {n.strip().lower() for n in args.only.split("|")} if args.only else None
    rows, missing = [], []
    for name, site_type in FAMOUS:
        if wanted is not None and name.lower() not in wanted:
            continue
        found = lookup(name)
        if not found:
            missing.append(name)
            print(f"  no match: {name}")
            continue
        description = found["description"][:1].upper() + found["description"][1:] + ". " if found["description"] else ""
        rows.append(dict(name=found["label"][:200], site_type=site_type, state=found["state"], lat=found["lat"], lng=found["lng"],
                         century=century(found["year"]), themes=[], unesco=False,
                         description=description + "Imported from Wikidata (CC0); not yet reviewed by a researcher."))
        print(f"  {found['label'][:34]:34} {site_type:10} {found['state']:16} {found['lat']},{found['lng']}")
    print(f"\n{len(rows)} found, {len(missing)} without a usable Wikidata match")
    if args.export and rows:
        existing = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else []
        have = {(r["name"].lower(), r["state"]) for r in existing}
        existing += [r for r in rows if (r["name"].lower(), r["state"]) not in have]
        DATA.write_text(json.dumps(existing, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"bundled file now holds {len(existing)} sites")
    if args.apply:
        added, skipped = asyncio.run(apply(rows))
        print(f"Added {added} sites, skipped {skipped} already present.")


if __name__ == "__main__":
    main()
