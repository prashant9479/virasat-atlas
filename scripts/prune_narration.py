"""Remove recorded narration that no story uses any more (its words changed), so only live audio is deployed.

    python scripts/prune_narration.py          # dry run: what would be removed
    python scripts/prune_narration.py --apply  # remove those files and their manifest entries
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.db.init_db import init_db  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.models.site import Site  # noqa: E402
from app.routes.sites import site_slug  # noqa: E402
from app.routes.story import NARRATION, story_for  # noqa: E402


async def main(apply: bool) -> None:
    await init_db()
    used: dict[str, set[str]] = {}
    async with AsyncSessionLocal() as db:
        for site in (await db.execute(select(Site))).scalars().all():
            story = await story_for(db, site_slug(site.name))
            used[story["site"]["slug"]] = {s["key"] for s in story["scenes"]}
    await engine.dispose()
    manifest_path = NARRATION / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    removed = 0
    for slug, entry in list(manifest.items()):
        keep = []
        for scene in entry["scenes"]:
            if scene["key"] in used.get(slug, set()):
                keep.append(scene)
                continue
            removed += 1
            print(f"  {'remove' if apply else 'would remove'} {slug}/{scene['file']}: {scene.get('words', '')[:60]}")
            if apply:
                (NARRATION / slug / scene["file"]).unlink(missing_ok=True)
        entry["scenes"] = keep
        if not keep and apply:
            del manifest[slug]
    if apply:
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{removed} recordings {'removed' if apply else 'no longer used'}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    asyncio.run(main(parser.parse_args().apply))
