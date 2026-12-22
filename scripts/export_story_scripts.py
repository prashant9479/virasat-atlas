"""Export the story scripts (the exact words of every scene) for recording narration elsewhere, e.g. on Kaggle's GPU.

    python scripts/export_story_scripts.py                    # the featured monuments
    python scripts/export_story_scripts.py --site taj-mahal   # chosen ones
    python scripts/export_story_scripts.py --state Gujarat    # every monument in a state, featured ones first
    python scripts/export_story_scripts.py --all              # every monument: Gujarat first, then the other states

Writes kaggle_narration/stories.json: for each monument, its scenes with the words to say and the key that identifies
those exact words. Scenes already recorded with the same words (frontend/assets/narration/manifest.json) are left out,
so only what is missing gets recorded. kaggle_narration/narrate.py records them; scripts/import_narration.py brings the
MP3 files back into the app.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.init_db import init_db  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.models.site import Site  # noqa: E402
from app.routes.sites import site_slug  # noqa: E402
from app.routes.story import NARRATION, story_for  # noqa: E402
from sqlalchemy import select  # noqa: E402
FEATURED = ["rani-ki-vav", "adalaj-stepwell", "modhera-sun-temple", "sidi-saiyyed-mosque", "jama-masjid-ahmedabad",
            "champaner-pavagadh-archaeological-park", "dholavira", "somnath-temple", "taj-mahal", "qutb-minar"]

OUT = Path(__file__).resolve().parent.parent / "kaggle_narration" / "stories.json"


async def state_slugs(state: str | None) -> list[str]:
    """One state's monuments, or (None) all of them with Gujarat first; featured monuments lead their state."""
    async with AsyncSessionLocal() as db:
        sites = [s for s in (await db.execute(select(Site))).scalars().all() if state is None or (s.state or "").lower() == state.lower()]
    rank = {slug: i for i, slug in enumerate(FEATURED)}
    sites.sort(key=lambda s: ((s.state or "") != "Gujarat", s.state or "", rank.get(site_slug(s.name), len(rank)), s.name))
    return [site_slug(s.name) for s in sites]


async def main(slugs: list[str] | None, state: str | None, everything: bool = False) -> None:
    await init_db()
    slugs = slugs or (await state_slugs(None if everything else state) if (state or everything) else FEATURED)
    manifest = json.loads((NARRATION / "manifest.json").read_text(encoding="utf-8")) if (NARRATION / "manifest.json").exists() else {}
    stories = []
    async with AsyncSessionLocal() as db:
        for slug in slugs:
            story = await story_for(db, slug)
            done = {item["key"] for item in (manifest.get(slug) or {}).get("scenes", [])
                    if (NARRATION / slug / item["file"]).exists()}
            todo = [{"index": i, "key": s["key"], "say": s["say"], "kind": s["kind"]} for i, s in enumerate(story["scenes"]) if s["key"] not in done]
            stories.append({"slug": slug, "name": story["site"]["name"], "scenes": todo})
            print(f"{story['site']['name']}: {len(todo)} of {len(story['scenes'])} scenes to record")
    await engine.dispose()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(stories, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(OUT.parent.parent)} ({sum(len(s['scenes']) for s in stories)} scenes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", action="append")
    parser.add_argument("--state")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.site, args.state, args.all))
