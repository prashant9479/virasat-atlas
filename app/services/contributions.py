"""Visitor photo contributions: validation, metadata removal and light abuse limits."""
import hashlib
import io
import time
from collections import defaultdict, deque
from datetime import date

from PIL import Image, ImageOps

from app.core.config import settings

GOAL = 80                    # photos that make a usable reconstruction
MAX_UPLOAD_MB = 8
MAX_PIXELS = 60_000_000      # refuses decompression bombs before decoding
MAX_SIDE = 2400
ALLOWED = {"JPEG", "PNG", "WEBP"}


class ContributionError(ValueError):
    """A problem with the photo that the visitor can fix."""


def clean_photo(data: bytes) -> tuple[bytes, int, int, str]:
    """Check the bytes are a real photo, apply its rotation, drop all metadata (GPS, camera, name) and re-encode as JPEG."""
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt, size = probe.format, probe.size
    except Exception:
        raise ContributionError("That file is not a photo. Use a JPEG, PNG or WebP image.") from None
    if fmt not in ALLOWED:
        raise ContributionError("Use a JPEG, PNG or WebP photo.")
    if size[0] * size[1] > MAX_PIXELS:
        raise ContributionError("That photo is too large. Use one under 60 megapixels.")
    if min(size) < 600:
        raise ContributionError("That photo is too small to help. Use one at least 600 pixels on the short side.")
    with Image.open(io.BytesIO(data)) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        out = io.BytesIO()
        image.save(out, format="JPEG", quality=90)    # no exif argument: nothing from the original is kept
        width, height = image.size
    jpeg = out.getvalue()
    return jpeg, width, height, hashlib.sha256(jpeg).hexdigest()


class UploadLimiter:
    """Per-visitor hourly cap plus a per-server daily cap. In memory, so it resets when the server restarts."""

    def __init__(self) -> None:
        self._visits: dict[str, deque] = defaultdict(deque)
        self._day, self._used = "", 0

    def check(self, visitor: str) -> None:
        now, today = time.monotonic(), date.today().isoformat()
        if self._day != today:
            self._day, self._used = today, 0
        if self._used >= settings.CONTRIBUTIONS_DAILY:
            raise ContributionError("Today's photo uploads are full. Please try again tomorrow.")
        recent = self._visits[visitor]
        while recent and now - recent[0] > 3600:
            recent.popleft()
        if len(recent) >= settings.CONTRIBUTIONS_PER_HOUR:
            raise ContributionError("You have sent many photos in the last hour. Please wait a little and continue.")
        recent.append(now)
        self._used += 1

    def reset(self) -> None:
        self._visits.clear()
        self._day, self._used = "", 0


limiter = UploadLimiter()
