"""Representative photos for sites, looked up from Wikipedia / Wikimedia Commons.

Called from the backend only. Results are cached for 10 minutes (failures for 1 minute)
and a failed lookup returns None so the UI simply shows no photo.
"""
import re
import time
import unicodedata
from collections import OrderedDict

import httpx

from app.utils.logger import get_logger

logger = get_logger(__name__)

WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia requires a descriptive User-Agent that says where to reach the project.
USER_AGENT = "VirasatAtlas/1.0 (https://github.com/visheshpandey/virasat-atlas; heritage map prototype)"

# Sites whose own name finds the wrong article: (source, search text).
OVERRIDES: dict[str, tuple[str, str]] = {
    "Patan Patola Weaving": ("commons", "Patan patola"),
    "Rajwada Palace": ("wikipedia", "Rajwada"),
    "Lal Bagh Palace": ("wikipedia", "Lalbagh Palace"),
    "Krishnapura Chhatris": ("wikipedia", "Krishnapura Chhatri"),
    "Ralamandal Hunting Lodge": ("wikipedia", "Ralamandal Wildlife Sanctuary"),
}

# Verified freely-licensed Wikimedia Commons files for monuments whose names are ambiguous in search.
VERIFIED_FILES: dict[str, list[str]] = {
    "Rajwada Palace": [
        "File:Indore Rajwada01.jpg",
        "File:Rajwada Palace, Indore.jpg",
    ],
    "Lal Bagh Palace": [
        "File:Lalbagh palace, Indore.jpg",
        "File:Lalbagh Palace, Indore.jpg",
        "File:Grand Ballroom of Lal Bagh Palace of Indore.jpg",
        "File:Lalbagh Front facade.jpg",
    ],
    "Krishnapura Chhatris": [
        "File:Indore Krishnapura Chhatri.JPG",
        "File:Krishnapura Chhatri on Khan Riverbank.JPG",
        "File:Carved Pillars of Krishnapura Chhatri.JPG",
        "File:Intricate Sculptures on Krishnapura Chhatri.JPG",
    ],
    "Chhatri Bagh": [
        "File:Hari Rao Holkar Chhatri, Indore Madhya Pradesh.jpg",
        "File:People at Ramdwara Chhatribagh, Indore.jpg",
    ],
    "Kanch Mandir": [
        "File:Kanch Mandir, Indore.jpg",
        "File:Kach Mandir (Glass Temple).jpg",
    ],
    "Gandhi Hall, Indore": [
        "File:Gandhi hall indore.jpg",
        "File:Gandhi Hall.jpg",
    ],
    "Bada Ganpati Temple": [
        "File:BadaGanpatiMandir Indore.jpg",
    ],
    "Khajrana Ganesh Temple": [
        "File:Khajrana Ganesh Temple.jpg",
    ],
    "Sukhniwas Palace": [
        "File:Sukhniwas Palace, Indore 01.jpg",
        "File:SukhnivasPalace.JPG",
    ],
    "Deoguradia Shiva Temple": [
        "File:Gutkeshwar Mahadev Temple, Devguradia, Indore, Madhya Pradesh.jpg",
    ],
    "Ralamandal Hunting Lodge": [
        "File:Entrance to Ralamandal sanctuary, near Indore.JPG",
        "File:Ralamandal M.P.jpg",
    ],
}

# Official Wikimedia Commons categories for multi-photo galleries.
COMMONS_CATEGORIES: dict[str, str] = {
    "Rajwada Palace": "Rajwada Palace",
    "Lal Bagh Palace": "Lalbagh Palace",
    "Krishnapura Chhatris": "Krishnapura Chhatri",
    "Chhatri Bagh": "Hari Rao Holkar Chhatri, Indore",
    "Kanch Mandir": "Kanch Mandir, Indore",
}

_CACHE_TTL_OK = 21600.0      # a photo address for a monument does not change: keep it six hours
_CACHE_TTL_FAIL = 60.0
_CACHE_MAX = 256
_cache: "OrderedDict[str, tuple[float, dict | None]]" = OrderedDict()
_REJECT_GALLERY_TERMS = ("city bus", "metro", "indore.png")


def _title_matches(query: str, candidate: str) -> bool:
    """True when the Wikipedia/Commons title actually shares core tokens with the requested monument."""
    core = _core_name(query) or query
    tokens = _tokens(core) or _tokens(query)
    if not tokens:
        return True
    cand = _plain(candidate)
    needed = max(1, round(len(tokens) * 0.6))
    return sum(1 for t in tokens if t in cand) >= needed


async def _from_verified_files(client: httpx.AsyncClient, titles: list[str]) -> list[dict]:
    """Look up verified Commons File:... pages directly by title, keeping only freely licensed photos."""
    if not titles:
        return []
    resp = await client.get(COMMONS_API, params={
        "action": "query", "format": "json", "titles": "|".join(titles[:12]),
        "prop": "imageinfo", "iiprop": "url|mime|extmetadata", "iiurlwidth": 800,
    })
    resp.raise_for_status()
    pages_by_title = {
        (p.get("title") or "").replace(" ", "_"): p
        for p in resp.json().get("query", {}).get("pages", {}).values()
    }
    photos: list[dict] = []
    for raw_title in titles:
        page = pages_by_title.get(raw_title.replace(" ", "_"))
        if not page:
            continue
        info = (page.get("imageinfo") or [{}])[0]
        if info.get("mime") not in ("image/jpeg", "image/png") or not info.get("thumburl"):
            continue
        meta = info.get("extmetadata") or {}
        licence = _strip_html((meta.get("LicenseShortName") or {}).get("value", ""))
        if not _FREE_LICENCE.match(licence):
            continue
        title = page.get("title", "").removeprefix("File:")
        photos.append({
            "image_url": info["thumburl"],
            "page_url": f"https://commons.wikimedia.org/wiki/File:{title.replace(' ', '_')}",
            "title": re.sub(r"\.(jpe?g|png)$", "", title, flags=re.I).replace("_", " "),
            "credit": _strip_html((meta.get("Artist") or {}).get("value", "")) or "Wikimedia Commons contributor",
            "license": licence,
        })
    return photos


async def _from_wikipedia(client: httpx.AsyncClient, query: str) -> dict | None:
    resp = await client.get(WIKIPEDIA_API, params={
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query, "gsrlimit": 5,
        "prop": "pageimages|info", "piprop": "thumbnail", "pithumbsize": 800,
        "inprop": "url", "redirects": 1,
    })
    resp.raise_for_status()
    pages = resp.json().get("query", {}).get("pages", {}).values()
    for page in sorted(pages, key=lambda p: p.get("index", 99)):
        thumb = page.get("thumbnail")
        if not thumb or not _title_matches(query, page.get("title", "")):
            continue
        return {
            "image_url": thumb["source"],
            "page_url": page.get("fullurl"),
            "title": page["title"],
            "source": "Wikipedia",
        }
    return None


async def _from_commons(client: httpx.AsyncClient, query: str) -> dict | None:
    resp = await client.get(COMMONS_API, params={
        "action": "query", "format": "json", "generator": "search",
        "gsrnamespace": 6, "gsrsearch": query, "gsrlimit": 8,
        "prop": "imageinfo", "iiprop": "url|mime|extmetadata", "iiurlwidth": 800,
    })
    resp.raise_for_status()
    pages = resp.json().get("query", {}).get("pages", {}).values()
    for page in sorted(pages, key=lambda p: p.get("index", 99)):
        info = (page.get("imageinfo") or [{}])[0]
        title = page.get("title", "").removeprefix("File:")
        if info.get("mime") not in ("image/jpeg", "image/png") or not info.get("thumburl"):
            continue
        if not _title_matches(query, title):
            continue
        meta = info.get("extmetadata") or {}
        licence = _strip_html((meta.get("LicenseShortName") or {}).get("value", ""))
        if not _FREE_LICENCE.match(licence):
            continue
        return {
            "image_url": info["thumburl"],
            "page_url": f"https://commons.wikimedia.org/wiki/File:{title.replace(' ', '_')}",
            "title": re.sub(r"\.(jpe?g|png)$", "", title, flags=re.I).replace("_", " "),
            "source": "Wikimedia Commons",
        }
    return None


async def _lookup(name: str) -> dict | None:
    async with httpx.AsyncClient(timeout=8.0, headers={"User-Agent": USER_AGENT}) as client:
        if name in VERIFIED_FILES:
            verified = await _from_verified_files(client, VERIFIED_FILES[name][:1])
            if verified:
                first = verified[0]
                return {
                    "image_url": first["image_url"],
                    "page_url": first["page_url"],
                    "title": first["title"],
                    "source": "Wikimedia Commons",
                }
        source, query = OVERRIDES.get(name, ("wikipedia", name))
        if source == "wikipedia":
            found = await _from_wikipedia(client, query)
            if found:
                return found
        return await _from_commons(client, query)


async def get_site_image(name: str) -> dict | None:
    """Return {image_url, page_url, title, source} for a site, or None if nothing was found."""
    now = time.monotonic()
    cached = _cache.get(name)
    if cached and cached[0] > now:
        _cache.move_to_end(name)
        return cached[1]

    try:
        result = await _lookup(name)
        ttl = _CACHE_TTL_OK
    except Exception as exc:  # network error, rate limit, bad JSON: show no photo
        logger.warning(f"site_image_lookup_failed site={name!r} error={type(exc).__name__}")
        result, ttl = None, _CACHE_TTL_FAIL

    _cache[name] = (now + ttl, result)
    _cache.move_to_end(name)
    while len(_cache) > _CACHE_MAX:
        _cache.popitem(last=False)
    return result


# ---- photo gallery: several free-licensed photos of one place, with credit and licence ----
GALLERY_MAX = 8
CRAFT_GALLERY_MAX = 16  # crafts have no 3D view, so their photos carry the page
_gallery_cache: "OrderedDict[str, tuple[float, list]]" = OrderedDict()
_FREE_LICENCE = re.compile(r"^(cc[ -]|public domain|pd[ -]|cc0)", re.I)


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def _tokens(name: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", _plain(name)) if len(t) >= 3]


def _strip_html(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", value or "")).strip()


# Extra Commons search phrases for places whose photos are filed under another name.
ALIASES: dict[str, list[str]] = {
    "Nirona Rogan Art": ["Rogan painting", "Rogan art", "Rogan Kutch"],
    "Patan Patola Weaving": ["Patola", "Patan patola"],
    "Sukhniwas Palace": ["Sukhniwas Palace", "SukhnivasPalace"],
    "Deoguradia Shiva Temple": ["Devguradia", "Gutkeshwar Mahadev"],
    "Gandhi Hall, Indore": ["Gandhi hall indore"],
    "Ralamandal Hunting Lodge": ["Ralamandal Indore"],
}
_GENERIC = {"art", "arts", "weaving", "craft", "crafts", "work", "works", "the", "and", "site"}


def _core_name(name: str) -> str:
    """The name without generic words ("Nirona Rogan Art" becomes "Nirona Rogan"), for a second search."""
    words = [w for w in re.findall(r"[^\W_]+", name) if _plain(w) not in _GENERIC]
    return " ".join(words)


async def _from_category(client: httpx.AsyncClient, category: str, limit: int) -> list[dict]:
    """Fetch freely licensed JPEG photos from an exact Wikimedia Commons category."""
    resp = await client.get(COMMONS_API, params={
        "action": "query", "format": "json", "generator": "categorymembers",
        "gcmtitle": f"Category:{category}", "gcmtype": "file", "gcmlimit": 40,
        "prop": "imageinfo", "iiprop": "url|mime|extmetadata", "iiurlwidth": 640,
    })
    resp.raise_for_status()
    photos: list[dict] = []
    for page in sorted(resp.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("title", "")):
        info = (page.get("imageinfo") or [{}])[0]
        title = page.get("title", "").removeprefix("File:")
        if info.get("mime") != "image/jpeg" or not info.get("thumburl"):
            continue
        lower = title.lower()
        if any(bad in lower for bad in _REJECT_GALLERY_TERMS):
            continue
        meta = info.get("extmetadata") or {}
        licence = _strip_html((meta.get("LicenseShortName") or {}).get("value", ""))
        if not _FREE_LICENCE.match(licence):
            continue
        photos.append({
            "image_url": info["thumburl"],
            "page_url": f"https://commons.wikimedia.org/wiki/File:{title.replace(' ', '_')}",
            "title": re.sub(r"\.jpe?g$", "", title, flags=re.I).replace("_", " "),
            "credit": _strip_html((meta.get("Artist") or {}).get("value", "")) or "Wikimedia Commons contributor",
            "license": licence,
        })
        if len(photos) >= limit:
            break
    return photos


async def _gallery_lookup(name: str, limit: int = GALLERY_MAX) -> list[dict]:
    core = _core_name(name)
    tokens = _tokens(core) or _tokens(name)
    if not tokens:
        return []
    needed = max(1, round(len(tokens) * 0.7))
    extra = ALIASES.get(name, [])
    queries = [name] + ([core] if core and core != name else []) + extra
    if extra:  # a photo of "Rogan painting" is good enough for Nirona Rogan Art
        tokens, needed = sorted({t for q in extra for t in _tokens(q)}), 1
    photos: list[dict] = []
    seen_urls: set[str] = set()
    async with httpx.AsyncClient(timeout=8.0, headers={"User-Agent": USER_AGENT}) as client:
        if name in VERIFIED_FILES:
            for item in await _from_verified_files(client, VERIFIED_FILES[name]):
                if item["page_url"] not in seen_urls:
                    seen_urls.add(item["page_url"])
                    photos.append(item)
        if name in COMMONS_CATEGORIES and len(photos) < limit:
            for item in await _from_category(client, COMMONS_CATEGORIES[name], limit):
                if item["page_url"] not in seen_urls:
                    seen_urls.add(item["page_url"])
                    photos.append(item)
        if len(photos) >= limit or name in VERIFIED_FILES:
            return photos[:limit]
        found: dict[str, dict] = {}
        for query in queries:
            resp = await client.get(COMMONS_API, params={
                "action": "query", "format": "json", "generator": "search",
                "gsrnamespace": 6, "gsrsearch": query, "gsrlimit": 50,
                "prop": "imageinfo", "iiprop": "url|mime|extmetadata", "iiurlwidth": 640,
            })
            resp.raise_for_status()
            for page in resp.json().get("query", {}).get("pages", {}).values():
                found.setdefault(page.get("title", ""), page)
    pages = found.values()
    for page in sorted(pages, key=lambda p: p.get("index", 99)):
        info = (page.get("imageinfo") or [{}])[0]
        title = page.get("title", "").removeprefix("File:")
        if info.get("mime") != "image/jpeg" or not info.get("thumburl"):
            continue
        if sum(1 for t in tokens if t in _plain(title)) < needed:
            continue  # the file name must really mention the place
        meta = info.get("extmetadata") or {}
        licence = _strip_html((meta.get("LicenseShortName") or {}).get("value", ""))
        if not _FREE_LICENCE.match(licence):
            continue  # only freely licensed photos are shown
        page_url = f"https://commons.wikimedia.org/wiki/File:{title.replace(' ', '_')}"
        if page_url in seen_urls:
            continue
        seen_urls.add(page_url)
        photos.append({
            "image_url": info["thumburl"],
            "page_url": page_url,
            "title": re.sub(r"\.jpe?g$", "", title, flags=re.I).replace("_", " "),
            "credit": _strip_html((meta.get("Artist") or {}).get("value", "")) or "Wikimedia Commons contributor",
            "license": licence,
        })
        if len(photos) >= limit:
            break
    return photos


async def get_site_gallery(name: str, limit: int = GALLERY_MAX) -> list[dict]:
    """Up to `limit` (default eight) freely licensed Commons photos of the place. Empty list if none or on failure."""
    now = time.monotonic()
    cache_key = f"{name}|{limit}"
    cached = _gallery_cache.get(cache_key)
    if cached and cached[0] > now:
        _gallery_cache.move_to_end(cache_key)
        return cached[1]
    try:
        result, ttl = await _gallery_lookup(name, limit), _CACHE_TTL_OK
    except Exception as exc:
        logger.warning(f"site_gallery_lookup_failed site={name!r} error={type(exc).__name__}")
        result, ttl = [], _CACHE_TTL_FAIL
    _gallery_cache[cache_key] = (now + ttl, result)
    _gallery_cache.move_to_end(cache_key)
    while len(_gallery_cache) > _CACHE_MAX:
        _gallery_cache.popitem(last=False)
    return result
