"""Give every monument a real description: the opening of its Wikipedia article, credited and marked unreviewed.

    python scripts/import_wikipedia_descriptions.py            # dry run: what would be found
    python scripts/import_wikipedia_descriptions.py --save     # write scripts/data/wikipedia_descriptions.json

Only monuments whose description is still a one-line Wikidata import (or has no source note) are looked up. For each,
Wikipedia's search is asked for the monument's name and the best few articles are checked:
  * an article with coordinates must lie within 5 km of the monument, so "Jama Masjid" in one city is never used for
    another city's mosque;
  * an article without coordinates must have a title that closely matches the monument's name.
The first three sentences of the article's introduction become the description, and the source note names the article,
its address and its licence (CC BY-SA 4.0). They are UNREVIEWED: the panel says where the text comes from.

The file is applied by scripts/seed_site_descriptions.py on every start, so the live site gets the same text without
calling Wikipedia. Run this again to refresh it.
"""
import argparse
import asyncio
import difflib
import json
import math
import re
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.db.init_db import init_db  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.models.site import Site  # noqa: E402
from app.services.site_images import USER_AGENT  # noqa: E402

API = "https://en.wikipedia.org/w/api.php"
OUT = Path(__file__).resolve().parent / "data" / "wikipedia_descriptions.json"
MAX_KM = 5.0
MAX_CHARS = 520
GENERIC = {"temple", "mosque", "masjid", "fort", "palace", "stepwell", "vav", "the", "of", "and", "complex", "tomb"}


def km(lat1, lng1, lat2, lng2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def similar(a: str, b: str) -> float:
    clean = lambda s: " ".join(w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in GENERIC)
    return difflib.SequenceMatcher(None, clean(a), clean(b)).ratio()


_SOUND = re.compile(r"[ːəɑˈɛɪʊʃʒθðŋ̪͡ɦɔæ]|pronounced|IPA|Hindustani:|Hindi:|Urdu:|Persian:|Sanskrit:|Gujarati:|Marathi:|lit\.|transl\.|romanized")


def strip_pronunciation(text: str) -> str:
    """Remove bracketed pronunciations and native spellings, even nested ones, e.g. "( TAHJ mə-HAHL; Hindustani: [t̪ɑːd͡ʒ ˈmɛɦ(ɛ)l])"."""
    while True:
        changed = False
        for match in reversed(list(re.finditer(r"\(([^()]*)\)", text))):
            if _SOUND.search(match.group(1)):
                text = text[:match.start()] + text[match.end():]
                changed = True
        if not changed:
            return re.sub(r"\s+([,.;])", r"\1", text)


def trim(extract: str) -> str:
    """The first sentences of the introduction, without pronunciation brackets, at most MAX_CHARS."""
    text = strip_pronunciation(extract or "")
    text = re.sub(r"\s+", " ", text).strip()
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", text)
    out = ""
    for sentence in sentences:
        if len(out) + len(sentence) + 1 > MAX_CHARS and out:
            break
        out = f"{out} {sentence}".strip()
    return out


SETTLEMENT = re.compile(r"\b(city|town|village|district|municipality|neighbourhood|neighborhood|capital|census town|tehsil|taluka|state of india|legend)\b", re.I)


TOWN_ARTICLE = re.compile(r"\bis (?:a|an) (?:[a-z-]+ ){0,3}(?:city|town|village|municipality|census town|suburb)\b", re.I)
# The same word spelled the way Wikipedia titles spell it, so "Jama Masjid, Mumbai" matches "Jama Mosque, Mumbai".
SPELLINGS = {"masjid": "mosque", "masjids": "mosques", "jami": "jama", "juma": "jama", "jumma": "jama", "jamia": "jama",
             "mecca": "makkah", "bawdi": "baori", "baoli": "baori"}
# Monuments that have no article of their own on English Wikipedia; a near miss would describe something else.
SKIP = {"Patan Patola Weaving", "Vav, Modhera", "Hayat Bakshi Mosque"}
# Monuments whose article has a different title than our name; only that article is considered for them.
TITLES = {"Chittorgarh Fort": "Chittor Fort"}


def spelling(text: str) -> str:
    return " ".join(SPELLINGS.get(w, w) for w in re.findall(r"[a-z0-9']+", text.lower()))


async def candidates(client: httpx.AsyncClient, site: Site) -> list[dict]:
    """Articles to consider: the one titled with the monument's own name, plus the top search results."""
    common = {"action": "query", "format": "json", "formatversion": 2, "prop": "extracts|coordinates|info|description",
              "exintro": 1, "explaintext": 1, "exsentences": 4, "inprop": "url", "redirects": 1}
    pages = []
    queries = [{"titles": TITLES[site.name]}] if site.name in TITLES else [
        {"titles": site.name}, {"generator": "search", "gsrlimit": 6, "gsrsearch": f"{site.name} {site.state or ''}".strip()}]
    for extra in queries:
        response = await client.get(API, params={**common, **extra})
        response.raise_for_status()
        pages += [p for p in response.json().get("query", {}).get("pages", []) if not p.get("missing")]
        await asyncio.sleep(0.2)
    seen, out = set(), []
    for page in pages:
        if page["title"] not in seen:
            seen.add(page["title"])
            out.append(page)
    return out


async def find(client: httpx.AsyncClient, site: Site) -> dict | None:
    """The article that is about this monument, or None. Never a city, town or district article, never one far away."""
    if site.name in SKIP:
        return None
    best = None
    for page in await candidates(client, site):
        extract = trim(page.get("extract", ""))
        if len(extract) < 80 or "may refer to" in extract:
            continue
        name_match = difflib.SequenceMatcher(None, spelling(site.name), spelling(page["title"])).ratio()
        # an article about the town around the monument, not the monument (unless its title is the monument's own name)
        if name_match < 0.9 and (TOWN_ARTICLE.search(extract[:200]) or SETTLEMENT.search(page.get("description") or "")):
            continue
        if site.name in TITLES:
            name_match = 1.0                   # chosen by hand
        coords = (page.get("coordinates") or [{}])[0]
        if coords.get("lat") is not None:
            distance = km(site.lat, site.lng, coords["lat"], coords["lon"])
            # within 5 km and a similar title, or practically at the monument (a different name for the same place)
            if site.name not in TITLES and (distance > MAX_KM or (name_match < 0.45 and distance > 0.2)):
                continue
            why = f"{distance:.1f} km from the monument, title match {name_match:.2f}"
        elif similar(site.name, page["title"]) >= 0.8:
            distance, why = MAX_KM, f"title match {name_match:.2f} (article has no coordinates)"
        else:
            continue
        rank = (name_match, -distance)
        if best is None or rank > best[0]:
            best = (rank, {"name": site.name, "title": page["title"], "url": page.get("fullurl"), "description": extract,
                           "matched_because": why,
                           "source": f"Wikipedia, \"{page['title']}\" ({page.get('fullurl')}), CC BY-SA 4.0. Opening of the article; not yet reviewed by a researcher."[:300]})
    return best[1] if best else None


def needs_text(site: Site) -> bool:
    text = site.description or ""
    from_wikipedia = (site.description_source or "").startswith("Wikipedia")     # refreshed on every run
    return from_wikipedia or "Imported from Wikidata" in text or (not site.description_source and len(text) < 260)


async def main(save: bool) -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        sites = [s for s in (await db.execute(select(Site))).scalars().all() if needs_text(s)]
    await engine.dispose()
    print(f"{len(sites)} monuments need a description.")
    found, missed = [], []
    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": USER_AGENT}) as client:
        for site in sorted(sites, key=lambda s: (s.state or "", s.name)):
            try:
                hit = await find(client, site)
            except httpx.HTTPError as error:
                hit = None
                print(f"  ! {site.name}: {type(error).__name__}")
            await asyncio.sleep(0.3)          # be gentle with Wikipedia
            if hit:
                found.append(hit)
                print(f"  + {site.name:<42} -> {hit['title']}  ({hit['matched_because']})")
            else:
                missed.append(site.name)
                print(f"  - {site.name:<42} no article close enough")
    print(f"\nFound {len(found)}, none for {len(missed)}.")
    if save and not found:
        print("Nothing found, so the existing file was left as it is.")
    elif save:
        OUT.write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Saved {OUT.relative_to(Path(__file__).resolve().parent.parent)}. Apply it with: python scripts/seed_site_descriptions.py")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true", help="write the results file")
    asyncio.run(main(parser.parse_args().save))
