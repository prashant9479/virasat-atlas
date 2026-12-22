"""Fetch the longer text that fills each monument's narrated story to 1 to 1.5 minutes.

    python scripts/fetch_story_texts.py                 # dry run: which article each monument gets
    python scripts/fetch_story_texts.py --save          # write scripts/data/story_texts.json
    python scripts/fetch_story_texts.py --state Gujarat --save   # only one state (merged into the existing file)

The article is chosen with the same checks as the description import (scripts/import_wikipedia_descriptions.py):
within 5 km of the monument and a close title, never a town or district article. From that article, the body text
before "See also", "References" and similar sections is split into sentences; headings, very short or very long
sentences and pronunciation brackets are removed. Each entry names the article, its address and its licence
(CC BY-SA 4.0), and the story player shows that credit under every sentence it uses.
The app reads this file only; it never calls Wikipedia while running.
"""
import argparse
import asyncio
import json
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
from scripts.import_wikipedia_descriptions import API, find, strip_pronunciation  # noqa: E402
from app.routes.story import sentences  # noqa: E402

# Chosen by hand: for Uparkot the search ranks the mosque inside the fort first, and these forts' own articles have
# openings that the description matcher skips.
ARTICLES = {"Uparkot Fort": "Uparkot Fort", "Chittorgarh Fort": "Chittor Fort"}

OUT = Path(__file__).resolve().parent / "data" / "story_texts.json"
MAX_SENTENCES = 16
STOP_SECTIONS = re.compile(r"^=+\s*(See also|References|Notes|Further reading|External links|Gallery|Bibliography|Sources|Citations|Footnotes)\s*=+\s*$", re.I | re.M)


def story_sentences(extract: str) -> list[str]:
    """Readable sentences from the article body, in order, without headings or lists."""
    stop = STOP_SECTIONS.search(extract or "")
    body = (extract or "")[: stop.start()] if stop else (extract or "")
    out = []
    for paragraph in body.split("\n"):
        paragraph = paragraph.strip()
        if not paragraph or paragraph.startswith("=") or len(paragraph.split()) < 8:
            continue                                    # headings, list items, captions
        paragraph = re.sub(r"\s+", " ", strip_pronunciation(paragraph))
        for sentence in sentences(paragraph):      # the story's own splitter: never inside "4.3 mi" or after "c."
            words = len(sentence.split())
            if 6 <= words <= 45 and sentence.endswith((".", "!", "?")) and not re.search(r"citation needed|\bISBN\b|https?://|^\d{3,4}\s*[-–]", sentence):
                out.append(sentence)
        if len(out) >= MAX_SENTENCES:
            break
    return out[:MAX_SENTENCES]


async def article_text(client: httpx.AsyncClient, title: str) -> str:
    response = await client.get(API, params={"action": "query", "format": "json", "formatversion": 2, "prop": "extracts",
                                             "explaintext": 1, "redirects": 1, "titles": title})
    response.raise_for_status()
    pages = response.json().get("query", {}).get("pages", [])
    return pages[0].get("extract", "") if pages else ""


async def main(save: bool, state: str | None) -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        sites = [s for s in (await db.execute(select(Site))).scalars().all() if not state or (s.state or "").lower() == state.lower()]
    await engine.dispose()
    found: dict[str, dict] = {}
    async with httpx.AsyncClient(timeout=30, headers={"User-Agent": USER_AGENT}) as client:
        for site in sorted(sites, key=lambda s: (s.state or "", s.name)):
            try:
                if site.name in ARTICLES:
                    title = ARTICLES[site.name]
                    hit = {"title": title, "url": f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"}
                else:
                    hit = await find(client, site)
                sentences = story_sentences(await article_text(client, hit["title"])) if hit else []
            except httpx.HTTPError as error:
                print(f"  ! {site.name}: {type(error).__name__}")
                continue
            await asyncio.sleep(0.3)                 # be gentle with Wikipedia
            if hit and sentences:
                found[site.name] = {"title": hit["title"], "url": hit["url"], "sentences": sentences,
                                    "source": f"Wikipedia, \"{hit['title']}\", CC BY-SA 4.0"}
                print(f"  + {site.name:<40} -> {hit['title']:<36} {len(sentences):2} sentences, {sum(len(s.split()) for s in sentences)} words")
            else:
                print(f"  - {site.name:<40} no article close enough")
    print(f"\nFound text for {len(found)} of {len(sites)} monuments.")
    if save:
        existing = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
        for site in sites:                           # monuments looked up this time: replace, or drop if no article now
            existing.pop(site.name, None)
        existing.update(found)
        OUT.write_text(json.dumps(dict(sorted(existing.items())), ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Saved {OUT.name} ({len(existing)} monuments).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--state")
    args = parser.parse_args()
    asyncio.run(main(args.save, args.state))
