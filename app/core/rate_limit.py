"""Per-visitor limits for sign-in and the expensive endpoints (OCR, AI, uploads).

    @router.post("/login", dependencies=[Depends(rate_limit("login", 5, 60))])

Each visitor (by IP address) may call a bucket at most `times` within `seconds`; one more gets 429 with a
Retry-After header and a plain message. Counts live in memory, per server process: with several workers a visitor
can get a few more tries in total, which is enough to stop password guessing and runaway AI calls without a database.
Off while the test suite runs (APP_ENV=test), except in the tests that switch it on.
"""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app.core.config import settings

ENABLED = settings.APP_ENV != "test"
_hits: dict[tuple[str, str], deque] = defaultdict(deque)
_MAX_KEYS = 50_000          # forget everyone if the table grows this large, so memory stays bounded


def client_ip(request: Request) -> str:
    """The visitor's address. Render's edge (Cloudflare) sets CF-Connecting-IP / True-Client-IP itself, overwriting
    anything the visitor sent. Without those, the last address a proxy added to X-Forwarded-For is used: earlier
    entries can be written by the visitor, so they are not trusted."""
    for header in ("cf-connecting-ip", "true-client-ip"):
        if request.headers.get(header):
            return request.headers[header].strip()
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def reset() -> None:
    _hits.clear()


def hit(bucket: str, key: str, times: int, seconds: int) -> None:
    """Count one call for `key` in `bucket`; 429 when it is over the limit."""
    if not ENABLED:
        return
    if len(_hits) > _MAX_KEYS:
        _hits.clear()
    now = time.monotonic()
    hits = _hits[(bucket, key)]
    while hits and now - hits[0] >= seconds:
        hits.popleft()
    if len(hits) >= times:
        wait = max(1, int(seconds - (now - hits[0])) + 1)
        raise HTTPException(status_code=429, detail=f"Too many attempts. Try again in {wait} seconds.",
                            headers={"Retry-After": str(wait)})
    hits.append(now)


def rate_limit(bucket: str, times: int, seconds: int):
    """A route dependency: at most `times` calls per visitor address within `seconds`."""
    async def check(request: Request) -> None:
        hit(bucket, client_ip(request), times, seconds)
    return check
