"""Give the best-known Gujarat sites a real description instead of the one-line Wikidata import.

    python scripts/seed_site_descriptions.py            # fill descriptions that are empty or only a Wikidata import
    python scripts/seed_site_descriptions.py --force    # also replace descriptions that were written by hand

Reads scripts/data/site_descriptions.json. Each description is a short summary written for this archive from public
sources (named in the "source" field, which is shown under the text in the site panel). They are UNREVIEWED: the
list to fact-check is descriptions_to_verify.md. A description that was given a different source note (someone
replaced it deliberately) is left alone unless --force is given. To change the text, edit the data file and re-run. Safe to re-run.
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.db.init_db import init_db  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.models.site import Site  # noqa: E402

DATA = Path(__file__).resolve().parent / "data" / "site_descriptions.json"
# Wikipedia introductions for the other monuments (scripts/import_wikipedia_descriptions.py). Our own written
# descriptions above always win; these fill in where a monument has only a one-line import or an unsourced line.
WIKIPEDIA = Path(__file__).resolve().parent / "data" / "wikipedia_descriptions.json"


def is_placeholder(text: str | None) -> bool:
    text = (text or "").strip()
    return not text or "Imported from Wikidata" in text or len(text) < 60


async def main(force: bool) -> None:
    await init_db()
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    updated, kept, missing = 0, 0, []
    async with AsyncSessionLocal() as db:
        for row in rows:
            site = (await db.execute(select(Site).where(Site.name == row["name"]))).scalars().first()
            if site is None:
                missing.append(row["name"])
            elif is_placeholder(site.description) or force or site.description_source in (None, row["source"]):
                if site.description != row["description"] or site.description_source != row["source"]:
                    site.description, site.description_source = row["description"], row["source"]
                    updated += 1
            else:
                kept += 1
        written = {row["name"] for row in rows}
        wiki_rows = json.loads(WIKIPEDIA.read_text(encoding="utf-8")) if WIKIPEDIA.exists() else []
        wiki_updated = 0
        for row in wiki_rows:
            if row["name"] in written:
                continue
            site = (await db.execute(select(Site).where(Site.name == row["name"]))).scalars().first()
            if site is None:
                continue
            ours_before = site.description_source and not site.description_source.startswith("Wikipedia")
            if ours_before and not force:
                continue                    # someone gave it a different, sourced description: keep that
            if site.description != row["description"] or site.description_source != row["source"]:
                site.description, site.description_source = row["description"], row["source"]
                wiki_updated += 1
        await db.commit()
    await engine.dispose()
    print(f"Wikipedia introductions: {wiki_updated} updated ({len(wiki_rows)} in the file)")
    print(f"Site descriptions: {updated} updated, {kept} kept (a different source was recorded)"
          + (f", not found: {', '.join(missing)}" if missing else ""))


if __name__ == "__main__":
    asyncio.run(main("--force" in sys.argv))
