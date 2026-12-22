"""Download satellite tiles around the monuments ahead of time, so the Aerial 3D view runs from the cache.

    python scripts/prewarm_tiles.py                 # zoom 14 to 17, about 600 m around every monument with a 360° view
    python scripts/prewarm_tiles.py --all           # every monument in the database
    python scripts/prewarm_tiles.py --radius 800 --zooms 14-17

Uses the MAPTILER_KEY from .env and writes to cache/tiles/{z}/{x}/{y}.jpg (git-ignored). Tiles already on disk are
skipped, so it is safe to run again. It does not count against the server's own daily cap, but it does use your
MapTiler allowance (a few thousand requests for the whole Gujarat set).
"""
import argparse
import asyncio
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.db.init_db import init_db  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.models.site import Site  # noqa: E402
from app.routes import tiles  # noqa: E402

VIEWS = Path(__file__).resolve().parent.parent / "frontend" / "assets" / "heritage_views.json"


def tile_xy(lat: float, lng: float, z: int) -> tuple[int, int]:
    n = 2 ** z
    x = int((lng + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return x, y


def tiles_around(lat: float, lng: float, radius_m: float, z: int) -> set[tuple[int, int, int]]:
    dlat = radius_m / 111320
    dlng = radius_m / (111320 * math.cos(math.radians(lat)))
    x0, y1 = tile_xy(lat - dlat, lng - dlng, z)
    x1, y0 = tile_xy(lat + dlat, lng + dlng, z)
    n = 2 ** z
    return {(z, x, y) for x in range(max(0, x0), min(n - 1, x1) + 1) for y in range(max(0, y0), min(n - 1, y1) + 1)}


async def main(args) -> None:
    if not tiles.configured():
        raise SystemExit("MAPTILER_KEY is not set in .env, so there is nothing to download from.")
    lo, hi = (int(v) for v in args.zooms.split("-"))
    await init_db()
    wanted = None if args.all else {name for name, entry in json.loads(VIEWS.read_text(encoding="utf-8")).items() if entry.get("has_360")}
    async with AsyncSessionLocal() as db:
        sites = [s for s in (await db.execute(select(Site))).scalars().all() if wanted is None or s.name in wanted]
    await engine.dispose()
    todo: set[tuple[int, int, int]] = set()
    for s in sites:
        for z in range(lo, hi + 1):
            todo |= tiles_around(s.lat, s.lng, args.radius, z)
    todo = {t for t in todo if not tiles._path(*t).exists()}
    print(f"{len(sites)} monuments, {len(todo)} tiles to download (zoom {lo}-{hi}, radius {args.radius:.0f} m).")
    gate, done, failed = asyncio.Semaphore(8), 0, 0

    async def one(z: int, x: int, y: int) -> None:
        nonlocal done, failed
        async with gate:
            data = await tiles.get_tile(z, x, y, count=False)
        if data:
            done += 1
        else:
            failed += 1
        if (done + failed) % 100 == 0:
            print(f"  {done + failed}/{len(todo)}")

    await asyncio.gather(*(one(*t) for t in sorted(todo)))
    await tiles.close()
    print(f"Done: {done} downloaded, {failed} failed. Cache folder: {tiles.CACHE_DIR}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true", help="every monument, not only those with a 360° view")
    parser.add_argument("--radius", type=float, default=600, help="metres around each monument")
    parser.add_argument("--zooms", default="14-17", help="zoom range, for example 14-17")
    asyncio.run(main(parser.parse_args()))
