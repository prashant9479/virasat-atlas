"""Add the bundled Indian heritage sites to the database. Safe to run on every start.

scripts/data/wikidata_sites.json holds buildings imported once from Wikidata (CC0), so a fresh deployment
does not have to query Wikidata's rate-limited public endpoint at startup. A site whose name and state
already exist, or that sits within 150 m of an existing site of the same name, is skipped.
"""
import asyncio
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

DATA = Path(__file__).resolve().parent / "data" / "wikidata_sites.json"
FIELDS = ("name", "site_type", "state", "district", "era", "lat", "lng", "century", "description", "folklore", "themes", "unesco")


def metres(a_lat: float, a_lng: float, b_lat: float, b_lng: float) -> float:
    dx = (b_lng - a_lng) * 111320 * math.cos(math.radians(a_lat))
    return math.hypot(dx, (b_lat - a_lat) * 111320)


async def load(db) -> tuple[int, int]:
    """Insert the bundled sites that are not already present. Returns (added, skipped)."""
    from app.models.site import Site

    existing = [(s.name.lower(), s.state, s.lat, s.lng) for s in (await db.scalars(select(Site))).all()]
    added = skipped = 0
    for row in json.loads(DATA.read_text(encoding="utf-8")):
        # Same name nearby, or anything within 60 m: the same building listed under another name.
        if any((name == row["name"].lower() and (state == row["state"] or metres(lat, lng, row["lat"], row["lng"]) < 150))
               or metres(lat, lng, row["lat"], row["lng"]) < 60 for name, state, lat, lng in existing):
            skipped += 1
            continue
        db.add(Site(**{key: row[key] for key in FIELDS if key in row}))
        existing.append((row["name"].lower(), row["state"], row["lat"], row["lng"]))
        added += 1
    await db.commit()
    return added, skipped


async def main() -> None:
    from app.db.init_db import init_db
    from app.db.session import AsyncSessionLocal, engine

    await init_db()
    async with AsyncSessionLocal() as db:
        added, skipped = await load(db)
    await engine.dispose()
    print(f"Bundled sites: added {added}, already present {skipped}.")


if __name__ == "__main__":
    asyncio.run(main())
