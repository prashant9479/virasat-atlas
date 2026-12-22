"""Browser security headers for every response.

Content-Security-Policy lists exactly what the pages load from elsewhere:
  * scripts and styles from the three CDNs the pages use (jsdelivr, unpkg, cdnjs) and Sketchfab's viewer script;
  * inline scripts only by their SHA-256 fingerprint, read from the HTML files at start-up (the three.js import maps
    and a few small page scripts), so an injected script never runs;
  * 360° views and 3D models in frames from Google Maps, Mapillary and Sketchfab only;
  * map styles and tiles from OpenFreeMap and OpenStreetMap (satellite tiles come through our own /tiles proxy);
  * photos from any https address (Wikimedia, Mapillary), plus data: and blob: for previews of the visitor's own files.
Inline style attributes stay allowed: the pages set colours and sizes through them, and styles cannot run code.
The interactive API docs (/docs, /redoc) use FastAPI's own inline scripts and get no CSP.
Strict-Transport-Security is sent only in production, where the site is always served over HTTPS.
"""
import base64
import hashlib
import re
from pathlib import Path

_INLINE_SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S | re.I)
CDNS = "https://cdn.jsdelivr.net https://unpkg.com https://cdnjs.cloudflare.com"


def inline_script_hashes(frontend: Path) -> list[str]:
    hashes = set()
    for page in sorted(frontend.glob("*.html")):
        for body in _INLINE_SCRIPT.findall(page.read_text(encoding="utf-8")):
            hashes.add("'sha256-" + base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode() + "'")
    return sorted(hashes)


def content_security_policy(frontend: Path) -> str:
    hashes = " ".join(inline_script_hashes(frontend)) if frontend.is_dir() else ""
    return "; ".join([
        "default-src 'self'",
        f"script-src 'self' {CDNS} https://static.sketchfab.com https://cdn.babylonjs.com 'wasm-unsafe-eval' {hashes}".strip(),
        f"style-src 'self' 'unsafe-inline' https://fonts.googleapis.com {CDNS}",
        "font-src 'self' data: https://fonts.gstatic.com",
        "img-src 'self' data: blob: https:",
        "media-src 'self' data: blob:",
        f"connect-src 'self' https://tiles.openfreemap.org https://tile.openstreetmap.org https://cdn.babylonjs.com {CDNS}",
        "frame-src https://www.google.com https://www.mapillary.com https://sketchfab.com",
        "worker-src 'self' blob:",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'self'",
    ])


def security_headers(frontend: Path, production: bool) -> dict[str, str]:
    headers = {
        "Content-Security-Policy": content_security_policy(frontend),
        "X-Frame-Options": "SAMEORIGIN",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "X-Content-Type-Options": "nosniff",
        "Permissions-Policy": "camera=(self), microphone=(), geolocation=(self)",
    }
    if production:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return headers
