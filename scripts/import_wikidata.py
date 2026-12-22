"""Import notable Indian heritage buildings from Wikidata as map sites.

Wikidata data is CC0 and needs no key. Only sites with an English Wikipedia article are
taken, most-linked first, so the result is the well-documented buildings, not every shrine.

    python scripts/import_wikidata.py                      # dry run: counts and a sample
    python scripts/import_wikidata.py --apply              # add sites to the configured DB
    python scripts/import_wikidata.py --apply --per-type 400

Safe to re-run: a site whose name and state already exist, or that sits within 150 m of an
existing site of the same name, is skipped. Results are cached for 10 minutes on disk, and a
stale cache is used if Wikidata is unreachable.
"""
import argparse
import asyncio
import json
import math
import re
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ENDPOINT = "https://query.wikidata.org/sparql"
CACHE_DIR = Path(__file__).resolve().parent.parent / ".runtime"
CACHE_SECONDS = 600
# Most specific first: a building takes the first type it matches. Types are the app's SiteType values.
TYPES = [
    ("stepwell", "Q1473950"), ("fort", "Q57831"), ("palace", "Q16560"), ("mosque", "Q32815"),
    ("mausoleum", "Q173387"), ("mausoleum", "Q381885"), ("memorial", "Q5003624"), ("temple", "Q44539"),
]
USER_AGENT = "VirasatAtlas/1.0 (heritage archive importer)"


def query(qid: str, limit: int) -> str:
    return f"""
SELECT ?s ?sLabel ?sDescription ?lat ?lon ?stateLabel ?year ?links WHERE {{
  {{ SELECT ?s ?links WHERE {{
      ?s wdt:P17 wd:Q668; wdt:P31/wdt:P279* wd:{qid}; wikibase:sitelinks ?links.
      ?article schema:about ?s; schema:isPartOf <https://en.wikipedia.org/>.
  }} ORDER BY DESC(?links) LIMIT {limit} }}
  ?s p:P625/psv:P625 [wikibase:geoLatitude ?lat; wikibase:geoLongitude ?lon].
  ?s wdt:P131+ ?state. ?state wdt:P31 wd:Q12443800.
  OPTIONAL {{ ?s wdt:P571 ?inception. BIND(YEAR(?inception) AS ?year) }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}"""


def fetch(qid: str, limit: int) -> list[dict]:
    CACHE_DIR.mkdir(exist_ok=True)
    cache = CACHE_DIR / f"wikidata-{qid}-{limit}.json"
    if cache.exists() and time.time() - cache.stat().st_mtime < CACHE_SECONDS:
        return json.loads(cache.read_text(encoding="utf-8"))
    try:
        for attempt in range(4):
            response = httpx.get(ENDPOINT, params={"query": query(qid, limit)}, timeout=120,
                                 headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"})
            if response.status_code not in (429, 503) or attempt == 3:
                break
            # Be polite: wait as long as Wikidata asks (bounded), then try again.
            header = response.headers.get("Retry-After", "30")
            wait = int(header) if header.isdigit() else 30
            print(f"  Wikidata asked us to wait {wait}s")
            if wait > 120:  # a long penalty: stop now, re-run later (cached types are kept)
                break
            time.sleep(wait)
        response.raise_for_status()
        rows = response.json()["results"]["bindings"]
        cache.write_text(json.dumps(rows), encoding="utf-8")
        time.sleep(3)  # space requests so the public endpoint is never hammered
        return rows
    except (httpx.HTTPError, ValueError, KeyError):
        if cache.exists():  # fallback: a stale copy beats nothing
            print(f"  Wikidata unavailable for {qid}; using the cached copy")
            return json.loads(cache.read_text(encoding="utf-8"))
        print(f"  Wikidata unavailable for {qid} and nothing is cached; skipping")
        return []


def century(year: str | None) -> int | None:
    if not year or not re.fullmatch(r"-?\d{1,4}", year):
        return None
    value = int(year)
    return None if value == 0 else (value - 1) // 100 + 1 if value > 0 else -((-value - 1) // 100 + 1)


def collect(per_type: int) -> list[dict]:
    found: dict[str, dict] = {}
    for site_type, qid in TYPES:
        rows = fetch(qid, per_type)
        print(f"{site_type:10} {qid:11} {len(rows)} rows")
        for row in rows:
            qid_site = row["s"]["value"].rsplit("/", 1)[-1]
            name = row["sLabel"]["value"].strip()
            if qid_site in found or not name or re.fullmatch(r"Q\d+", name):
                continue
            description = row.get("sDescription", {}).get("value", "").strip()
            found[qid_site] = dict(
                name=name[:200], site_type=site_type, state=row["stateLabel"]["value"][:60],
                lat=round(float(row["lat"]["value"]), 6), lng=round(float(row["lon"]["value"]), 6),
                century=century(row.get("year", {}).get("value")),
                description=(f"{description[0].upper()}{description[1:]}. " if description else "")
                + "Imported from Wikidata (CC0); not yet reviewed by a researcher.",
                themes=[], unesco=False, wikidata=qid_site)
    return list(found.values())


def metres(a_lat, a_lng, b_lat, b_lng) -> float:
    dx = (b_lng - a_lng) * 111320 * math.cos(math.radians(a_lat))
    return math.hypot(dx, (b_lat - a_lat) * 111320)


async def apply(sites: list[dict]) -> tuple[int, int]:
    from sqlalchemy import select

    from app.db.init_db import init_db
    from app.db.session import AsyncSessionLocal, engine
    from app.models.site import Site

    await init_db()
    added = skipped = 0
    async with AsyncSessionLocal() as db:
        existing = [(s.name.lower(), s.state, s.lat, s.lng) for s in (await db.scalars(select(Site))).all()]
        for data in sites:
            # The same building under another name sits at (almost) the same point: 60 m catches those.
            if any((name == data["name"].lower() and (state == data["state"] or metres(lat, lng, data["lat"], data["lng"]) < 150))
                   or metres(lat, lng, data["lat"], data["lng"]) < 60 for name, state, lat, lng in existing):
                skipped += 1
                continue
            db.add(Site(**{k: v for k, v in data.items() if k != "wikidata"}))
            existing.append((data["name"].lower(), data["state"], data["lat"], data["lng"]))
            added += 1
        await db.commit()
    await engine.dispose()
    return added, skipped


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--per-type", type=int, default=150, help="most-linked sites to take per building type")
    parser.add_argument("--apply", action="store_true", help="write to the configured database")
    args = parser.parse_args()
    sites = collect(max(1, min(args.per_type, 1000)))
    states = sorted({s["state"] for s in sites})
    print(f"\n{len(sites)} unique buildings across {len(states)} states/UTs")
    for sample in sites[:: max(1, len(sites) // 8)][:8]:
        print(f"  {sample['name']} | {sample['site_type']} | {sample['state']} | {sample['lat']},{sample['lng']}")
    if not args.apply:
        print("\nDry run only. Re-run with --apply to add them to the database.")
        return
    added, skipped = asyncio.run(apply(sites))
    print(f"\nAdded {added} sites, skipped {skipped} already present.")


if __name__ == "__main__":
    main()
