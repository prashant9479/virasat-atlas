"""Satellite map tiles for the Aerial 3D view, fetched from MapTiler through the server.

The MapTiler key stays on the server (never in the browser). Every tile is cached twice: in a small in-memory LRU and on
disk (cache/tiles/{z}/{x}/{y}.jpg), so a warm tile is served without any upstream call and survives a restart. Upstream
calls share one keep-alive HTTP client, run concurrently (no lock), are de-duplicated when several visitors ask for the
same tile at once, and time out after 4 seconds. If MapTiler fails or the daily cap is used up the answer is an empty 204
tile, never a hang. `python scripts/prewarm_tiles.py` downloads the tiles around the monuments ahead of a demo.
"""
import asyncio
from collections import OrderedDict
from datetime import date
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Response

from app.core.config import BASE_DIR, settings
from app.utils.logger import get_logger

router = APIRouter(prefix="/tiles", tags=["tiles"])
logger = get_logger(__name__)

UPSTREAM = "https://api.maptiler.com/tiles/satellite-v2/{z}/{x}/{y}.jpg"
ATTRIBUTION = "Satellite imagery © MapTiler and its imagery providers (maptiler.com/copyright), data © OpenStreetMap contributors"
UPSTREAM_TIMEOUT = 4.0
BROWSER_CACHE = "public, max-age=604800"          # a week: satellite photos barely change
MEMORY_MAX = 1500
CACHE_DIR = Path(settings.TILES_CACHE_DIR) if settings.TILES_CACHE_DIR else BASE_DIR / "cache" / "tiles"

_memory: "OrderedDict[tuple, bytes]" = OrderedDict()
_inflight: "dict[tuple, asyncio.Task]" = {}
_client: "httpx.AsyncClient | None" = None
_day, _used = "", 0


def configured() -> bool:
    return bool(settings.MAPTILER_KEY.get_secret_value())


def _spend() -> bool:
    """Count one upstream request against today's cap. False when the cap is used up."""
    global _day, _used
    today = date.today().isoformat()
    if _day != today:
        _day, _used = today, 0
    if _used >= settings.TILES_DAILY:
        return False
    _used += 1
    return True


def shared_client() -> httpx.AsyncClient:
    """One client for every request: connections stay open, so a tile costs one round trip instead of a new handshake."""
    global _client
    if _client is None or _client.is_closed:
        try:
            import h2  # noqa: F401
            http2 = True
        except ImportError:
            http2 = False
        _client = httpx.AsyncClient(timeout=httpx.Timeout(UPSTREAM_TIMEOUT, connect=3.0), http2=http2,
                                    limits=httpx.Limits(max_connections=32, max_keepalive_connections=16))
    return _client


async def close() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


def reset() -> None:
    """Forget everything held in memory (the disk cache is left alone). Used by tests."""
    global _day, _used, _client
    _memory.clear()
    _inflight.clear()
    _client = None
    _day, _used = "", 0


def _path(z: int, x: int, y: int) -> Path:
    return CACHE_DIR / str(z) / str(x) / f"{y}.jpg"


def _read(path: Path) -> bytes | None:
    try:
        return path.read_bytes() or None
    except OSError:
        return None


def _write(path: Path, data: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".part")
        temp.write_bytes(data)
        temp.replace(path)
    except OSError as error:      # a full or read-only disk must never break serving
        logger.warning(f"tile_cache_write_failed error={type(error).__name__}")


def _remember(key: tuple, data: bytes) -> None:
    _memory[key] = data
    _memory.move_to_end(key)
    while len(_memory) > MEMORY_MAX:
        _memory.popitem(last=False)


async def _download(z: int, x: int, y: int, count: bool) -> bytes | None:
    if count and not _spend():
        return None
    try:
        upstream = await shared_client().get(UPSTREAM.format(z=z, x=x, y=y), params={"key": settings.MAPTILER_KEY.get_secret_value()})
    except Exception as error:      # timeout or network trouble: an empty tile, not a crash
        logger.warning(f"tile_fetch_failed error={type(error).__name__}")
        return None
    if upstream.status_code != 200 or not upstream.content:
        logger.warning(f"tile_upstream_status status={upstream.status_code}")
        return None
    await asyncio.to_thread(_write, _path(z, x, y), upstream.content)
    return upstream.content


async def get_tile(z: int, x: int, y: int, count: bool = True) -> bytes | None:
    """The tile's JPEG bytes from memory, disk or MapTiler; None when it cannot be had (never raises, never hangs)."""
    key = (z, x, y)
    if key in _memory:
        _memory.move_to_end(key)
        return _memory[key]
    data = await asyncio.to_thread(_read, _path(z, x, y))
    if data is None:
        task = _inflight.get(key)
        if task is None:
            task = asyncio.ensure_future(_download(z, x, y, count))
            _inflight[key] = task
            task.add_done_callback(lambda _t, k=key: _inflight.pop(k, None))
        data = await asyncio.shield(task)
    if data:
        _remember(key, data)
    return data


@router.get("/status")
async def status(response: Response) -> dict:
    """Whether satellite tiles are available (so the page only offers the button when it can work)."""
    response.headers["Cache-Control"] = "no-store"
    return {"satellite": configured() and _used < settings.TILES_DAILY, "attribution": ATTRIBUTION}


@router.get("/satellite/{z}/{x}/{y}")
async def satellite_tile(z: int, x: int, y: int) -> Response:
    if not 0 <= z <= 20 or not (0 <= x < 2 ** z) or not (0 <= y < 2 ** z):
        raise HTTPException(404, "No such tile.")
    if not configured():
        # a tile already on disk is still served without a key (a demo can run fully from the cache)
        cached = _memory.get((z, x, y)) or await asyncio.to_thread(_read, _path(z, x, y))
        if cached:
            return Response(cached, media_type="image/jpeg", headers={"Cache-Control": BROWSER_CACHE})
        raise HTTPException(404, "Satellite tiles are not set up.")
    data = await get_tile(z, x, y)
    if data is None:
        return Response(status_code=204, headers={"Cache-Control": "public, max-age=30"})
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": BROWSER_CACHE})
